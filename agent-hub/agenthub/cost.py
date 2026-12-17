"""成本看板（design/05）：用量计数、按月汇总、阈值告警。

职责（任务 2026-12-16-workbuddy-cost-dashboard）：
1. 用量计数：每次 API 适配器调用记一笔（adapter / model / tokens / 费用估算 / 时间），
   落盘 agent-hub/data/cost.jsonl（data/ 已被 .gitignore 排除，绝不进 git）。
   - mode="api"（真实调用）：记次数 + token + 费用估算；
   - mode="offline"（离线降级）：按 design/05 §5，本地/无密钥执行不计费，只记次数、费用恒 0；
   - WorkBuddy 本体执行不走适配器代码路径（hub 直接留给本体认领），本模块无法自动记账；
     其次数可从审计日志 task_claimed(adapter="workbuddy", mode="local") 统计（见 status_lines）。
2. 按月汇总：按自然月（本地时区）聚合用量与费用，跨月自动分开算。
3. 阈值告警：告警线按 design/05 §3 修正后的保守临界点 2786 设定（可用
   COST_MONTHLY_LIMIT 覆盖）。口径说明：临界点的量纲是"任务/月"，本模块按
   "API 调用次数/月"计（每任务执行+评审约 2 次调用），2786 次调用 ≈ 1393 任务/月，
   落在口径 A（2438 任务）与口径 B（2786 任务）的安全内侧，属偏严取值——提前告警
   不会漏报，只会略早。该口径选择已在结果文件中写明，供 Muse 确认。
   - 用量 >= 80% 告警线：打印警告 + 写审计日志 cost_alert（逼近线）；
   - 用量 >= 100% 告警线：默认只告警不阻断（COST_LIMIT_ACTION=warn，design/05
     未规定阻断，取保守默认）；设 COST_LIMIT_ACTION=block 后，超额时新 API 调用
     直接被拒（适配器返回失败，不发起网络请求），同样写审计日志 cost_alert。
4. 单价配置：费用单价（元/千 token）走环境变量（可放 .env），不写死在代码里：
   - COST_PRICE_PER_1K：默认单价，覆盖所有适配器；
   - COST_PRICE_<适配器大写>_PER_1K：按适配器覆盖（如 COST_PRICE_DEEPSEEK_PER_1K）。
   未配置时回落到 design/05 的估算默认 0.002（DeepSeek chat 量级），仅作占位估算，
   申请 key 后应按真实定价/账单校准（design/05 §7【待确认】）。

审计（design/06 §4）：06 号事件枚举里没有成本事件，按任务约定扩枚举 cost_alert。
审计记录只写摘要 detail（含月份/用量/告警线），不写 prompt/密钥。

本模块线程安全：追加写、block 模式额度判定与预占共用一把锁。block 模式通过
reserve_api / commit_api 在网络调用前预占名额，成功或失败记账后释放预占，关闭
check 与 record 之间的并发超限窗口；warn 模式仍只告警、不预占，保持原语义。
"""

from __future__ import annotations

import json
import os
import threading
from datetime import datetime
from pathlib import Path

from .audit import AuditLogger, default_audit_path

# design/05 §3 修正后的保守口径临界点（任务约定按 2786 设告警线）
DEFAULT_MONTHLY_LIMIT = 2786

# design/05 §3 估算默认单价（元/千 token）。占位值，可通过环境变量校准。
DEFAULT_PRICE_PER_1K = 0.002

# 超额动作枚举
ACTION_WARN = "warn"   # 只告警：写日志 + --status 显示，不阻断
ACTION_BLOCK = "block"  # 告警并阻断新的 API 调用（返回失败，不发网络请求）

# 逼近告警比例（用量达到告警线的该比例时提前预警）
WARN_RATIO = 0.8

# 状态输出里统计 WorkBuddy 本体执行次数用的审计事件字段
WORKBUDDY_LOCAL_ADAPTER = "workbuddy"


def month_key(ts: datetime) -> str:
    """自然月键（本地时区），如 2026-12。跨月自动分开算的基础。"""
    return ts.strftime("%Y-%m")


class _Reservation:
    """一次 API 调用的进程内额度预占；只能由所属线程提交或释放一次。"""

    __slots__ = ("month", "active")

    def __init__(self, month: str):
        self.month = month
        self.active = True


class CostTracker:
    """API 调用用量记账与月度汇总（JSONL 追加写，线程安全）。"""

    def __init__(self, path: Path, prices: dict[str, float] | None = None,
                 monthly_limit: int = DEFAULT_MONTHLY_LIMIT,
                 action: str = ACTION_WARN, audit: AuditLogger | None = None):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # 单价表：键为适配器名，值为元/千 token。来自配置，不写死在调用点。
        self.prices: dict[str, float] = dict(prices or {})
        self.monthly_limit = max(1, int(monthly_limit))
        self.action = action if action in {ACTION_WARN, ACTION_BLOCK} else ACTION_WARN
        self._audit = audit
        self._lock = threading.Lock()
        # block 模式下已放行但尚未完成记账的 API 调用。预占数与账本成功数
        # 一起参与阈值判定，防止并发线程同时越过 check/record 窗口。
        self._reserved_by_month: dict[str, int] = {}

    # ---- 配置构造 ----

    @classmethod
    def from_env(cls, path: Path, audit: AuditLogger | None = None) -> "CostTracker":
        """从环境变量构建（单价/告警线/动作均走配置，代码里只有兜底默认值）。"""
        prices: dict[str, float] = {}
        generic = os.environ.get("COST_PRICE_PER_1K", "").strip()
        if generic:
            prices["*"] = _to_float(generic, DEFAULT_PRICE_PER_1K)
        else:
            prices["*"] = DEFAULT_PRICE_PER_1K
        for adapter in ("deepseek", "doubao", "codex"):
            raw = os.environ.get(f"COST_PRICE_{adapter.upper()}_PER_1K", "").strip()
            if raw:
                prices[adapter] = _to_float(raw, prices["*"])
        limit_raw = os.environ.get("COST_MONTHLY_LIMIT", "").strip()
        limit = int(float(limit_raw)) if limit_raw else DEFAULT_MONTHLY_LIMIT
        action = os.environ.get("COST_LIMIT_ACTION", ACTION_WARN).strip().lower()
        return cls(path, prices=prices, monthly_limit=limit, action=action, audit=audit)

    def price_for(self, adapter: str) -> float:
        """某适配器的单价（元/千 token）：按名覆盖优先，否则通用默认。"""
        if adapter in self.prices:
            return self.prices[adapter]
        return self.prices.get("*", DEFAULT_PRICE_PER_1K)

    # ---- 记账 ----

    def record(self, adapter: str, model: str, mode: str,
               tokens_in: int = 0, tokens_out: int = 0,
               ts: datetime | None = None, ok: bool = True) -> dict:
        """记一笔调用。返回实际写入的记录（测试断言用）。

        - mode="api" 且 ok：记次数 + token + 费用估算（单价 × 千 token）；
        - 其余（offline / 调用失败）：只记次数，token/费用记 0。
        """
        rec = self._build_record(adapter, model, mode, tokens_in=tokens_in,
                                 tokens_out=tokens_out, ts=ts, ok=ok)
        with self._lock:
            self._append_record_locked(rec)
        return rec

    def _build_record(self, adapter: str, model: str, mode: str,
                      tokens_in: int = 0, tokens_out: int = 0,
                      ts: datetime | None = None, ok: bool = True) -> dict:
        """构造记录但不取锁；供普通记账与同锁提交预占共用。"""
        ts = ts or datetime.now()
        billed = mode == "api" and ok
        tokens = (tokens_in + tokens_out) if billed else 0
        cost = round(tokens / 1000 * self.price_for(adapter), 6) if billed else 0.0
        return {
            "ts": ts.isoformat(timespec="seconds"),
            "month": month_key(ts),
            "adapter": adapter,
            "model": model,
            "mode": mode,
            "ok": bool(ok),
            "tokens_in": int(tokens_in) if billed else 0,
            "tokens_out": int(tokens_out) if billed else 0,
            "tokens": tokens,
            "cost_yuan": cost,
        }

    def _append_record_locked(self, rec: dict) -> None:
        """调用方必须已持有 _lock；内部绝不重复取锁。"""
        line = json.dumps(rec, ensure_ascii=False, sort_keys=True)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")

    # ---- block 模式额度预占 / 提交 ----

    def reserve_api(self, month: str | None = None) -> tuple[_Reservation | None, str]:
        """为一次 API 调用原子判定并预占额度；返回 (预占句柄, 阈值消息)。

        返回句柄为 None 表示 block 达线、调用必须拒绝且不得发起网络请求。
        非 None 时调用方必须在本线程用 commit_api 提交成功/失败记录；若不再
        调用 commit_api，则用 release_api 释放。判定、已入账数量和预占数在
        同一把锁内读取/更新；审计在锁外写入，避免与 CostTracker 锁重入。
        """
        month = month or month_key(datetime.now())
        reservation: _Reservation | None = None
        with self._lock:
            summary = self.month_summary(month)
            reserved = self._reserved_by_month.get(month, 0)
            used = summary["api_calls"] + reserved
            over_limit = used >= self.monthly_limit
            warn_zone = used >= self.monthly_limit * WARN_RATIO
            blocked = bool(over_limit and self.action == ACTION_BLOCK)
            msg = ""
            if over_limit or warn_zone:
                remaining = max(0, self.monthly_limit - used)
                msg = (
                    f"成本阈值：本月 API 调用 {used}/{self.monthly_limit}"
                    f"（剩余 {remaining}）"
                    + ("已超额" if over_limit else "已进入告警区(>=80%)")
                )
                if blocked:
                    msg += "，COST_LIMIT_ACTION=block，已阻断新调用"
            if not blocked:
                reservation = _Reservation(month)
                self._reserved_by_month[month] = reserved + 1
        try:
            if msg:
                print(f"[cost] {msg}")
                if self._audit is not None:
                    self._audit.log("cost_alert", detail=msg)
        except Exception:
            if reservation is not None:
                self.release_api(reservation)
            raise
        return reservation, msg

    def commit_api(self, reservation: _Reservation, adapter: str, model: str,
                   tokens_in: int = 0, tokens_out: int = 0,
                   ts: datetime | None = None, ok: bool = True) -> dict:
        """在同一锁内提交 API 成功/失败记录并释放预占。

        内部调用 _append_record_locked 而非 record，避免非可重入锁死锁；
        记录与预占同时结算，不会出现同一调用被账本和预占重复计数。
        """
        rec = self._build_record(adapter, model, "api", tokens_in=tokens_in,
                                 tokens_out=tokens_out, ts=ts, ok=ok)
        with self._lock:
            if not reservation.active:
                raise RuntimeError("成本额度预占已释放，不能重复提交或释放")
            try:
                self._append_record_locked(rec)
            finally:
                self._release_api_locked(reservation)
        return rec

    def release_api(self, reservation: _Reservation) -> None:
        """释放未提交的预占；重复释放/提交会 fail-loud，避免掩盖用量错误。"""
        with self._lock:
            self._release_api_locked(reservation)

    def _release_api_locked(self, reservation: _Reservation) -> None:
        """调用方必须已持有 _lock。"""
        if not reservation.active:
            raise RuntimeError("成本额度预占已释放，不能重复提交或释放")
        reservation.active = False
        remaining = self._reserved_by_month.get(reservation.month, 0) - 1
        if remaining > 0:
            self._reserved_by_month[reservation.month] = remaining
        else:
            self._reserved_by_month.pop(reservation.month, None)

    # ---- 汇总 ----

    def read_all(self) -> list[dict]:
        if not self.path.exists():
            return []
        rows: list[dict] = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue  # 损坏半行跳过（与队列同一容错约定）
            try:
                parsed = json.loads(line)
            except json.JSONDecodeError:
                continue
            # 合法 JSON 但非对象（如 []、"x"、5、null）同样按坏行跳过，
            # 否则 month_summary 的 r.get 会崩（返工修正：豆包交叉评审返工点 3）
            if isinstance(parsed, dict):
                rows.append(parsed)
        return rows

    def month_summary(self, month: str | None = None,
                      ts: datetime | None = None) -> dict:
        """按自然月汇总：api_calls / offline_calls / failed_calls / tokens / cost_yuan。

        month 缺省取当前月；跨月数据天然分开（每条记录自带 month 键）。
        """
        month = month or month_key(ts or datetime.now())
        api_calls = offline_calls = failed_calls = 0
        tokens = 0
        cost = 0.0
        for r in self.read_all():
            if r.get("month") != month:
                continue
            if r.get("mode") == "api":
                if r.get("ok"):
                    api_calls += 1
                    tokens += int(r.get("tokens", 0))
                    cost += float(r.get("cost_yuan", 0.0))
                else:
                    failed_calls += 1
            elif r.get("mode") == "offline":
                offline_calls += 1
        return {
            "month": month,
            "api_calls": api_calls,
            "offline_calls": offline_calls,
            "failed_calls": failed_calls,
            "tokens": tokens,
            "cost_yuan": round(cost, 4),
        }

    def _workbuddy_local_count(self, month: str) -> int:
        """从审计日志统计本月 WorkBuddy 本体认领次数（不计费，只记数）。"""
        if self._audit is None:
            return 0
        count = 0
        for r in self._audit.read_all():
            if (r.get("event") == "task_claimed"
                    and str(r.get("adapter", "")).lower() == WORKBUDDY_LOCAL_ADAPTER
                    and str(r.get("ts", "")).startswith(month)):
                count += 1
        return count

    # ---- 阈值 ----

    def threshold_state(self, month: str | None = None) -> dict:
        """当前月阈值状态：用量 / 告警线 / 是否逼近 / 是否超额。"""
        summary = self.month_summary(month)
        used = summary["api_calls"]
        return {
            "month": summary["month"],
            "api_calls": used,
            "limit": self.monthly_limit,
            "ratio": used / self.monthly_limit,
            "warn_zone": used >= self.monthly_limit * WARN_RATIO,
            "over_limit": used >= self.monthly_limit,
            "remaining": max(0, self.monthly_limit - used),
            "summary": summary,
        }

    def check_limit(self, month: str | None = None) -> tuple[bool, str]:
        """API 调用前的阈值判定。返回 (blocked, message)。

        - warn 区（>=80%）：打印警告 + 审计 cost_alert，放行；
        - 超额（>=100%）：warn 模式打印警告 + 审计后放行；block 模式审计后拦截。
        审计事件 cost_alert 为本任务对 design/06 §4 枚举的扩充。
        """
        state = self.threshold_state(month)
        if not state["over_limit"] and not state["warn_zone"]:
            return False, ""
        msg = (
            f"成本阈值：本月 API 调用 {state['api_calls']}/{state['limit']}"
            f"（剩余 {state['remaining']}）"
            + ("已超额" if state["over_limit"] else "已进入告警区(>=80%)")
        )
        blocked = bool(state["over_limit"] and self.action == ACTION_BLOCK)
        if blocked:
            msg += "，COST_LIMIT_ACTION=block，已阻断新调用"
        print(f"[cost] {msg}")
        if self._audit is not None:
            self._audit.log("cost_alert", detail=msg)
        return blocked, msg

    # ---- 展示 ----

    def status_lines(self, month: str | None = None) -> list[str]:
        """--status 成本段输出行（含本体执行次数与告警状态）。"""
        state = self.threshold_state(month)
        s = state["summary"]
        lines = [
            "=== 成本看板（design/05）===",
            f"  月份：{s['month']}（按自然月汇总，跨月分开算）",
            f"  API 调用：{s['api_calls']} 次（失败 {s['failed_calls']} 次，离线降级 {s['offline_calls']} 次不计费）",
            f"  本月 token：{s['tokens']}，费用估算：¥{s['cost_yuan']:.4f}",
            f"  WorkBuddy 本体执行：{self._workbuddy_local_count(s['month'])} 次（会话积分，不走 API 成本线，design/05 §5）",
            f"  告警线：{state['limit']} 次/月（design/05 §3 保守临界点，COST_MONTHLY_LIMIT 可覆盖）",
            f"  剩余额度：{state['remaining']} 次（已用 {state['ratio'] * 100:.1f}%）",
            f"  超额动作：{self.action}（COST_LIMIT_ACTION：warn=只告警，block=阻断新调用）",
        ]
        if state["over_limit"]:
            lines.append("  ⚠️ 本月用量已超告警线！" + (
                "新 API 调用已被阻断。" if self.action == ACTION_BLOCK
                else "（当前为只告警模式，继续放行）"))
        elif state["warn_zone"]:
            lines.append("  ⚠️ 本月用量已进入告警区（>=80%），请关注。")
        prices = []
        for name in sorted(k for k in self.prices if k != "*"):
            prices.append(f"{name}=¥{self.prices[name]}/千tok")
        prices.append(f"默认=¥{self.prices.get('*', DEFAULT_PRICE_PER_1K)}/千tok")
        lines.append(f"  单价（COST_PRICE_*_PER_1K，估算占位，待真实账单校准）：{'; '.join(prices)}")
        return lines


def default_cost_path() -> Path:
    """默认落盘路径：agent-hub/data/cost.jsonl（不进 git）。"""
    return Path(__file__).resolve().parent.parent / "data" / "cost.jsonl"


_tracker: CostTracker | None = None
_tracker_lock = threading.Lock()


def get_tracker() -> CostTracker:
    """进程级单例（适配器统一记账点使用）。首访时从环境变量构建。"""
    global _tracker
    with _tracker_lock:
        if _tracker is None:
            _tracker = CostTracker.from_env(
                default_cost_path(), audit=AuditLogger(default_audit_path()))
        return _tracker


def reset_tracker() -> None:
    """重置单例（测试用）。"""
    global _tracker
    with _tracker_lock:
        _tracker = None


def _to_float(raw: str, fallback: float) -> float:
    try:
        return float(raw)
    except (TypeError, ValueError):
        return fallback
