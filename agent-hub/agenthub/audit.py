"""结构化审计日志（design/06 §4）。

记录"谁在什么时候动了什么"，绝不记录密钥/token/prompt 全文——
schema 采用**白名单制**：只有 ALLOWED_FIELDS 里的键才会写进日志，
任何不在白名单里的键（含 §4 明确禁止的 api_key/token/password/
authorization/prompt/result 全文）一律丢弃并在该行的 `redacted`
字段里记下被丢弃的键名（只记键名，不记值）。

事件类型枚举（design/06 §4，超出枚举的事件直接拒写）：
    task_claimed / task_done / task_failed / task_skipped / review_done /
    webhook_received / webhook_sig_invalid / push_result / secret_rotation
扩展（成本看板任务 2026-12-16-workbuddy-cost-dashboard，按任务约定扩枚举）：
    cost_alert —— 用量进入告警区（>=80% 告警线）或超额时的阈值告警（design/05）
扩展（常驻运行器任务 2026-12-16-workbuddy-resident-runner，同一先例）：
    runner_error —— 常驻主循环单轮异常（已捕获、退避重试，进程不死）
扩展（解析失败留档任务 2026-12-17-doubao-e2e-failure-archive）：
    parse_failure_archive —— 坏任务原文按内容哈希首次留档成功（幂等，不重复登记）

落盘位置：agent-hub/data/audit.log.jsonl（data/ 已被 .gitignore 排除，
与幂等库同一目录，绝不进 git）。
"""

from __future__ import annotations

import json
import threading
from datetime import datetime
from pathlib import Path

from .security import redact_secrets

# 事件类型枚举（design/06 §4）
EVENTS = frozenset({
    "task_claimed",
    "task_done",
    "task_failed",
    "task_skipped",
    "review_done",
    "webhook_received",
    "webhook_sig_invalid",
    "push_result",
    "secret_rotation",
    "cost_alert",  # 成本阈值告警（design/05；任务约定对 §4 枚举的扩充）
    "runner_error",  # 常驻运行器单轮异常（已捕获退避，进程不死）
    "parse_failure_archive",  # 解析失败原文首次按内容哈希留档成功
})

# 禁止字段（design/06 §4 明确清单 + 常见别名）：命中即丢弃，绝不进日志
FORBIDDEN_FIELDS = frozenset({
    "api_key",
    "apikey",
    "authorization",
    "auth",
    "key",
    "password",
    "passwd",
    "prompt",
    "result",
    "result_text",
    "secret",
    "token",
    "content",
    "text",
})

# 白名单：schema 允许出现的字段（design/06 §4 示例 schema + detail/redacted）
ALLOWED_FIELDS = frozenset({
    "ts",
    "event",
    "task_id",
    "assignee",
    "adapter",
    "mode",
    "verdict",
    "total",
    "duration_ms",
    "delivery_id",
    "attempt",
    "detail",
    "redacted",
})

# detail 只允许放摘要（错误消息、状态说明等），长度硬截断，防止
# prompt/产出全文经 detail 侧门漏进日志
MAX_DETAIL_CHARS = 200


def _now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


class AuditLogger:
    """JSONL 审计日志：线程安全追加写，白名单字段过滤。"""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def log(self, event: str, **fields) -> dict | None:
        """写一条审计日志。事件不在枚举内返回 None（拒写）。

        返回实际写入的记录（便于测试断言）；字段过滤规则见模块 docstring。
        """
        if event not in EVENTS:
            return None
        record: dict = {"ts": _now_iso(), "event": event}
        dropped: list[str] = []
        for key, value in fields.items():
            if value is None:
                continue
            # 白名单 + 禁止字段双重过滤：不在白名单 = 丢弃；禁止字段 = 丢弃
            if key in FORBIDDEN_FIELDS or key not in ALLOWED_FIELDS:
                dropped.append(key)
                continue
            if key == "detail":
                # 防侧门：detail 先做密钥特征脱敏，再硬截断
                value = redact_secrets(str(value))[:MAX_DETAIL_CHARS]
            record[key] = value
        if dropped:
            record["redacted"] = dropped
        line = json.dumps(record, ensure_ascii=False, sort_keys=True)
        with self._lock:
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(line + "\n")
        return record

    def read_all(self) -> list[dict]:
        """读回全部日志行（测试与排查用）。"""
        if not self.path.exists():
            return []
        rows: list[dict] = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
        return rows


def default_audit_path() -> Path:
    """默认落盘路径：agent-hub/data/audit.log.jsonl（不进 git）。"""
    return Path(__file__).resolve().parent.parent / "data" / "audit.log.jsonl"
