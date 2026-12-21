"""一键美国环境 v0.1/v0.3 —— Tkinter 图形界面（只用标准库）。

设计依据：us-env/DESIGN_V01.md §3.1（模块接口契约）。

原则：
1. 本模块只负责界面 + 用户交互，通过 Backend 适配层调用引擎
   （nodes.py / health.py / apply.py）。接口以 §3.1 为准，本模块不私自改接口。
2. 引擎尚未落地时，Backend 自动切到演示模式（DEMO），用明显标注的假数据
   跑通全部按钮流程；引擎落地且接口齐全后自动切真数据，界面代码不用改。
3. 涉及系统改动（apply/restore）前必须让用户确认管理员权限；失败在界面
   明确报错，绝不假装成功。
4. 开发机上不强行改系统：默认可用 USENV_GUI_MODE=dry-run 让 apply/restore
   只做只读探测并如实提示"未执行"，不碰时区/TUN/防火墙。

用法：
    python -m us_env.gui              # 启动界面
    python us_env/gui.py --selftest   # 无显示器也可跑后端流程自检
"""

from __future__ import annotations

import contextlib
import importlib
import io
import json
import math
import os
import queue
import sys
import tempfile
import threading
import time
import types
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

# tkinter 是标准库，但部分精简版 Python 未内置。缺它时仍允许导入本模块
# （selftest / Backend 逻辑照常可跑），只在真正启动界面时给出明确提示。
try:
    import tkinter as tk
    from tkinter import messagebox, ttk
except ImportError:  # pragma: no cover - 取决于运行环境
    tk = None
    messagebox = None
    ttk = None

# ---------------------------------------------------------------------------
# 接口契约的本地镜像（§3.1）。仅用于演示模式；真引擎的类型我们靠 duck typing 读。
# ---------------------------------------------------------------------------


@dataclass
class _DemoNode:
    name: str
    server: str
    port: int
    protocol: str
    region: str
    timezone: str
    raw: dict = field(default_factory=dict)


@dataclass
class _DemoProbe:
    node: Any
    latency_ms: float | None
    speed_mbps: float | None
    ok: bool


@dataclass
class _DemoReport:
    node: Any
    ip: str
    geo: str
    timezone: str
    dns_leak: bool
    tun: bool
    note: str = ""


# 演示节点：全部是明显假值（.invalid 域名、DEMO 占位），绝无真实节点/凭据。
_DEMO_NODES = [
    _DemoNode("[演示] 美西 CA", "demo-west.invalid", 443, "https",
              "US-CA", "America/Los_Angeles"),
    _DemoNode("[演示] 美东 VA", "demo-east.invalid", 443, "https",
              "US-VA", "America/New_York"),
    _DemoNode("[演示] 美西北 OR", "demo-pnw.invalid", 443, "https",
              "US-OR", "America/Los_Angeles"),
]
_DEMO_LATENCY = {"[演示] 美西 CA": 18.0, "[演示] 美东 VA": 62.0, "[演示] 美西北 OR": 31.0}
_DEMO_SPEED = {"[演示] 美西 CA": 94.0, "[演示] 美东 VA": 71.0, "[演示] 美西北 OR": 88.0}


def _stamp() -> str:
    return datetime.now().astimezone().strftime("%H:%M:%S")


_MISSING = object()  # 字段缺失哨兵：区分"字段不存在"与"字段值为 None"


def _attr(obj: Any, name: str, default: Any = None) -> Any:
    """同时兼容 dataclass 属性和 dict 键，读不到给 default。"""
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


# ---------------------------------------------------------------------------
# Backend：适配层。探测引擎 -> 真数据；探测不到 -> DEMO；dry-run -> 只读演练。
# ---------------------------------------------------------------------------


class Backend:
    """界面与引擎之间的唯一通道。模式由环境变量或自动探测决定。"""

    def __init__(self, mode: str | None = None, log: Callable[[str], None] | None = None) -> None:
        self._log = log or (lambda *_: None)
        self.forced_mode = (mode or os.environ.get("USENV_GUI_MODE", "auto")).strip().lower()
        self.nodes_mod = None
        self.health_mod = None
        self.apply_mod = None
        self.refresh_timeout = self._timeout_setting("USENV_GUI_REFRESH_TIMEOUT", 40.0, 45.0)
        self.probe_timeout = self._timeout_setting("USENV_GUI_PROBE_TIMEOUT", 4.0, 5.0)
        self.refresh_max_workers = 6
        self.last_refresh_note = ""
        self.last_refresh_timed_out = False
        self._detect()

    # -- 模式探测 ----------------------------------------------------------
    def _detect(self) -> None:
        if self.forced_mode in ("demo", "dry-run", "dryrun"):
            self.mode = self.forced_mode if self.forced_mode != "dryrun" else "dry-run"
            self._log(f"[{_stamp()}] 界面模式：{self.mode}（环境变量指定，不加载真引擎）")
            return

        try:
            self.nodes_mod = importlib.import_module("us_env.nodes")
            self.health_mod = importlib.import_module("us_env.health")
            self.apply_mod = importlib.import_module("us_env.apply")
            need = {
                self.nodes_mod: ["discover_configs", "load_nodes"],
                self.health_mod: ["probe", "rank", "best"],
                self.apply_mod: ["apply", "restore", "status"],
            }
            missing = [
                f"{m.__name__}.{fn}"
                for m, fns in need.items()
                for fn in fns
                if not callable(getattr(m, fn, None))
            ]
            if missing:
                raise ImportError("接口缺失：" + ", ".join(missing))
            self.mode = "real" if self.forced_mode != "dry-run" else "dry-run"
            self._log(f"[{_stamp()}] 界面模式：{self.mode}（已接入引擎）")
        except Exception as exc:  # 引擎尚未落地或接口不齐，一律安全降级
            self.nodes_mod = self.health_mod = self.apply_mod = None
            self.mode = "demo"
            self._log(f"[{_stamp()}] 界面模式：DEMO（引擎不可用：{exc}）；以下为演示数据")

    @property
    def is_demo(self) -> bool:
        return self.mode == "demo"

    # -- 节点与检测 --------------------------------------------------------
    @staticmethod
    def _timeout_setting(name: str, default: float, maximum: float) -> float:
        try:
            value = float(os.environ.get(name, str(default)))
        except ValueError:
            value = default
        if not math.isfinite(value) or value <= 0:
            value = default
        return min(maximum, max(0.05, value))

    @staticmethod
    def _refresh_row(index: int, node: Any, result: Any, note: str = "") -> dict:
        return {
            "index": index,
            "name": _attr(node, "name", "?"),
            "region": _attr(node, "region", "US"),
            "latency": _attr(result, "latency_ms"),
            "speed": _attr(result, "speed_mbps"),
            "best": False,
            "ok": bool(_attr(result, "ok", False)),
            "note": note,
        }

    def _ordered_refresh_rows(self, entries: list[tuple[int, Any, Any, str]]) -> list[dict]:
        """复用 health 的 60/40 评分口径；绝不为了选最优再次探测。"""
        scorer = getattr(self.health_mod, "score_breakdown", None)
        available = [result for _, _, result, _ in entries if result is not None]

        def score(entry: tuple[int, Any, Any, str]) -> float:
            result = entry[2]
            if result is None or not bool(_attr(result, "ok", False)):
                return -1.0
            if callable(scorer):
                try:
                    return float(scorer(result, available).get("total", -1.0))
                except Exception:
                    pass
            latency = _attr(result, "latency_ms")
            return -float(latency) if isinstance(latency, (int, float)) else -1.0

        ordered = sorted(entries, key=lambda entry: (-score(entry), entry[0]))
        best_index = next((index for index, _, result, _ in ordered
                           if result is not None and bool(_attr(result, "ok", False))), None)
        rows = [self._refresh_row(index, node, result, note)
                for index, node, result, note in ordered]
        for row in rows:
            row["best"] = row["index"] == best_index
        return rows

    def refresh(self, progress: Callable[[list[dict]], None] | None = None) -> list[dict]:
        """每节点只测一次，逐条回流；总超时返回已完成部分，不抛超时异常。"""
        self.last_refresh_timed_out = False
        self.last_refresh_note = ""
        if self.mode in ("real", "dry-run") and self.nodes_mod and self.health_mod:
            deadline = time.monotonic() + self.refresh_timeout
            try:
                discovery_queue: queue.Queue[tuple[str, Any]] = queue.Queue()

                def discover() -> None:
                    try:
                        sources = self.nodes_mod.discover_configs()
                        loaded: list[Any] = []
                        seen_names: set[str] = set()
                        for src in sources:
                            for n in (self.nodes_mod.load_nodes(src) or []):
                                nname = str(_attr(n, "name", "") or "")
                                if nname and nname in seen_names:
                                    continue
                                if nname:
                                    seen_names.add(nname)
                                loaded.append(n)
                    except Exception as exc:
                        discovery_queue.put(("error", exc))
                    else:
                        discovery_queue.put(("ok", loaded))

                threading.Thread(target=discover, name="usenv-discover", daemon=True).start()
                try:
                    discovery_state, discovery_value = discovery_queue.get(
                        timeout=max(0.001, deadline - time.monotonic()))
                except queue.Empty:
                    self.last_refresh_timed_out = True
                    self.last_refresh_note = (
                        f"部分节点未测完：配置发现/加载超过总上限 {self.refresh_timeout:g} 秒；"
                        "本轮没有已完成节点结果"
                    )
                    self._log(f"[{_stamp()}] {self.last_refresh_note}")
                    return []
                if discovery_state == "error":
                    raise discovery_value
                nodes: list[Any] = discovery_value

                # health 的 socket/urlopen 超时只降不升；外层硬上限还能覆盖 DNS/假后端卡死。
                try:
                    current = float(getattr(self.health_mod, "CONNECT_TIMEOUT", self.probe_timeout))
                    if not math.isfinite(current) or current <= 0 or current > self.probe_timeout:
                        self.health_mod.CONNECT_TIMEOUT = self.probe_timeout
                except (TypeError, ValueError):
                    self.health_mod.CONNECT_TIMEOUT = self.probe_timeout

                entries: list[tuple[int, Any, Any, str]] = []
                result_queue: queue.Queue[tuple[int, Any, Any, str]] = queue.Queue()
                active: dict[int, float] = {}
                next_index = 0

                def publish() -> None:
                    if progress is not None:
                        progress([dict(row) for row in self._ordered_refresh_rows(entries)])

                def probe_one(index: int, node: Any) -> None:
                    try:
                        result = self.health_mod.probe(node)
                    except Exception as exc:
                        result_queue.put((index, node, None, f"探测异常：{type(exc).__name__}"))
                    else:
                        result_queue.put((index, node, result, ""))

                while next_index < len(nodes) or active:
                    now = time.monotonic()
                    if now >= deadline:
                        break
                    while (next_index < len(nodes) and len(active) < self.refresh_max_workers
                           and time.monotonic() < deadline):
                        node = nodes[next_index]
                        active[next_index] = time.monotonic()
                        threading.Thread(target=probe_one, args=(next_index, node),
                                         name=f"usenv-probe-{next_index}", daemon=True).start()
                        next_index += 1

                    now = time.monotonic()
                    for index, started_at in list(active.items()):
                        if now - started_at >= self.probe_timeout:
                            active.pop(index, None)
                            entries.append((index, nodes[index], None, "单节点探测超时"))
                            publish()

                    if not active and next_index >= len(nodes):
                        break
                    now = time.monotonic()
                    remaining = deadline - now
                    if remaining <= 0:
                        break
                    if active:
                        remaining = min(remaining, max(
                            0.001, min(started_at + self.probe_timeout for started_at in active.values()) - now))
                    try:
                        index, node, result, note = result_queue.get(timeout=remaining)
                    except queue.Empty:
                        continue
                    if active.pop(index, None) is None:
                        continue  # 单节点/整批超时后的迟到结果，不回填、不冒充本轮完成。
                    entries.append((index, node, result, note))
                    publish()

                rows = self._ordered_refresh_rows(entries)
                completed = len(rows)
                total = len(nodes)
                untested = total - completed
                failed = sum(1 for row in rows if not row["ok"])
                self.last_refresh_timed_out = untested > 0
                if untested:
                    self.last_refresh_note = (
                        f"部分节点未测完：已返回 {completed}/{total} 个已完成结果，"
                        f"{untested} 个未测或未完成；总上限 {self.refresh_timeout:g} 秒"
                    )
                else:
                    self.last_refresh_note = (
                        f"节点检测完成：{completed}/{total} 个，可用 {completed - failed} 个，"
                        f"失败/超时 {failed} 个"
                    )
                self._log(f"[{_stamp()}] {self.last_refresh_note}")
                return rows
            except Exception as exc:
                self._log(f"[{_stamp()}] 真实检测失败：{exc}；本次不显示编造数据")
                raise RuntimeError(f"检测失败：{exc}") from exc

        # DEMO：假数据，字段值一眼可辨
        rows = []
        for index, n in enumerate(_DEMO_NODES):
            result = _DemoProbe(n, _DEMO_LATENCY[n.name], _DEMO_SPEED[n.name], True)
            rows.append(self._refresh_row(index, n, result))
        rows[0]["best"] = True
        self.last_refresh_note = f"重新检测完成：{len(rows)} 个演示节点（DEMO，非真实节点）"
        if progress is not None:
            progress([dict(row) for row in rows])
        self._log(f"[{_stamp()}] {self.last_refresh_note}")
        return rows

    def best_node(self, *, prefer_pure: bool = True, selected_name: str = "") -> Any:
        if self.mode in ("real", "dry-run") and self.nodes_mod and self.health_mod:
            sources = self.nodes_mod.discover_configs()
            nodes: list[Any] = []
            for src in sources:
                nodes.extend(self.nodes_mod.load_nodes(src) or [])
            if selected_name:
                for n in nodes:
                    if _attr(n, "name", "") == selected_name:
                        return n
            try:
                node = self.health_mod.best(nodes, prefer_pure=prefer_pure)
            except TypeError:
                node = self.health_mod.best(nodes)
            if node is None:
                raise RuntimeError("没有可用节点，请检查本机 VPN 配置或指认配置文件")
            return node
        if selected_name:
            for n in _DEMO_NODES:
                if _attr(n, "name", "") == selected_name:
                    return n
        return _DEMO_NODES[0]

    # -- 应用 / 恢复 / 状态 ------------------------------------------------
    def apply(self, *, prefer_pure: bool = True, isolate_browser: bool = True,
              browser: str = "chrome", selected_name: str = "") -> _DemoReport:
        node = self.best_node(prefer_pure=prefer_pure, selected_name=selected_name)
        name = _attr(node, "name", "?")
        if self.mode == "demo":
            note = "演示模式：未修改系统（时区/TUN/DNS/防火墙均未动）"
            self._log(f"[{_stamp()}] [演示] 一键纯净隔离 -> {name}；{note}")
            return _DemoReport(node, "DEMO（未检测）", "DEMO", "DEMO", False, False, note)
        if self.mode == "dry-run":
            note = "演练模式：仅探测，未执行任何系统改动"
            self._log(f"[{_stamp()}] [演练] 一键纯净隔离 -> {name}；{note}")
            return _DemoReport(node, "—（未执行）", "—", "—", False, False, note)
        try:
            apply_fn = getattr(self.apply_mod, "apply_clean", self.apply_mod.apply)
            report = apply_fn(node)
            self._log(f"[{_stamp()}] 一键纯净隔离已执行 -> {name}（时区已跟随真实出口位置）")
            if isolate_browser:
                try:
                    prof_rep = self.profile_apply(browser)
                    if not prof_rep.get("ok"):
                        self._log(f"[{_stamp()}] 提示：独立浏览器档案未完全就绪：{prof_rep.get('errors')}")
                except Exception as pexc:
                    self._log(f"[{_stamp()}] 提示：独立浏览器档案准备失败：{pexc}")
            return report
        except Exception as exc:
            self._log(f"[{_stamp()}] 一键纯净隔离失败：{exc}")
            raise RuntimeError(f"一键纯净隔离失败：{exc}") from exc

    def switch_node(self, selected_name: str) -> dict:
        selected_name = str(selected_name or "").strip()
        if not selected_name:
            raise RuntimeError("请先选择一个节点")
        node = self.best_node(selected_name=selected_name)
        name = _attr(node, "name", selected_name)
        if self.mode == "demo":
            note = f"演示模式：已切换至 {name}（未改动系统）"
            self._log(f"[{_stamp()}] [演示] 切换节点 -> {name}（未修改系统）")
            return {"ok": True, "dry_run": True, "node": name, "note": note}
        if self.mode == "dry-run":
            note = f"演练模式：已切换至 {name}（未改动系统）"
            self._log(f"[{_stamp()}] [演练] 切换节点 -> {name}（未修改系统）")
            return {"ok": True, "dry_run": True, "node": name, "note": note}
        if not self.apply_mod:
            raise RuntimeError("当前引擎未加载，无法切换节点")
        fn = getattr(self.apply_mod, "switch_node_only", None)
        if not callable(fn):
            raise RuntimeError("当前引擎不支持单独切换节点")
        res = fn(node)
        self._log(f"[{_stamp()}] {res.get('note', f'已切换节点 -> {name}')}")
        return res

    def measure_speed(self, node_name: str = "") -> dict:
        target = str(node_name or "").strip()
        if self.mode == "demo":
            spd = _DEMO_SPEED.get(target, 120.5)
            note = f"演示模式：{spd:.1f} Mbps（未访问网络）"
            self._log(f"[{_stamp()}] [演示] 测当前节点速度 -> {target or '当前节点'}：{spd:.1f} Mbps（未访问网络）")
            return {"ok": True, "dry_run": True, "node": target, "speed_mbps": spd, "note": note}
        if self.mode == "dry-run":
            note = "演练模式：未发起真实测速"
            self._log(f"[{_stamp()}] [演练] 测当前节点速度：未发起真实测速")
            return {"ok": True, "dry_run": True, "node": target, "speed_mbps": None, "note": note}
        if not self.apply_mod:
            raise RuntimeError("当前引擎未加载，无法测速")
        fn = getattr(self.apply_mod, "measure_current_speed", None)
        if not callable(fn):
            raise RuntimeError("当前引擎不支持测速")
        res = dict(fn())
        res["node"] = target
        self._log(f"[{_stamp()}] {res.get('note', '测速完成')}")
        return res

    def scan_purity(
        self,
        progress: Callable[[int, int, dict], None] | None = None,
    ) -> list[dict]:
        if self.mode == "demo":
            scores = [(96, "96分 原生ISP"), (88, "88分 商业网络"), (72, "72分 机房")]
            results: list[dict] = []
            for idx, n in enumerate(_DEMO_NODES):
                sc, lbl = scores[idx % len(scores)]
                item = {
                    "name": n.name, "ok": True, "dry_run": True,
                    "score": sc, "label": f"{lbl}（演示）",
                    "ip": "DEMO", "country_code": "US", "geo": "DEMO US",
                    "isp": "DEMO ISP", "abuser_score": 0.0, "error": "",
                }
                results.append(item)
                if progress is not None:
                    progress(idx + 1, len(_DEMO_NODES), item)
            results.sort(key=lambda r: -int(r.get("score", -1)))
            self._log(f"[{_stamp()}] [演示] 纯净度扫描完成：{len(results)} 个演示节点")
            return results
        if self.mode == "dry-run":
            results = []
            for idx, n in enumerate(_DEMO_NODES):
                item = {
                    "name": n.name, "ok": True, "dry_run": True,
                    "score": 0, "label": "dry-run（未探测）",
                    "ip": "", "country_code": "", "geo": "",
                    "isp": "", "abuser_score": None, "error": "",
                }
                results.append(item)
                if progress is not None:
                    progress(idx + 1, len(_DEMO_NODES), item)
            self._log(f"[{_stamp()}] [演练] 纯净度扫描：未发起真实网络探测")
            return results
        if not self.apply_mod or not self.nodes_mod:
            raise RuntimeError("当前引擎未加载，无法扫描纯净度")
        fn = getattr(self.apply_mod, "scan_nodes_purity", None)
        if not callable(fn):
            raise RuntimeError("当前引擎不支持批量纯净度扫描")
        sources = self.nodes_mod.discover_configs()
        nodes: list[Any] = []
        seen_names: set[str] = set()
        for src in sources:
            for n in (self.nodes_mod.load_nodes(src) or []):
                nname = str(_attr(n, "name", "") or "")
                if nname and nname in seen_names:
                    continue
                if nname:
                    seen_names.add(nname)
                nodes.append(n)
        if not nodes:
            raise RuntimeError("没有可扫描的美国节点")
        results = fn(nodes, progress=progress)
        ok_rows = [r for r in results if r.get("ok") and int(r.get("score", -1)) >= 0]
        if ok_rows:
            top = ok_rows[0]
            self._log(
                f"[{_stamp()}] 纯净度扫描完成：{len(ok_rows)}/{len(results)} 个成功；"
                f"最干净：{top['name']}（{top['label']}）"
            )
        else:
            self._log(f"[{_stamp()}] 纯净度扫描完成：0/{len(results)} 个成功")
        return results

    def sync_timezone(self) -> dict:
        if self.mode != "real" or not self.apply_mod:
            note = f"{self.mode} 模式：未修改系统时区"
            self._log(f"[{_stamp()}] 时区跟随节点真实位置：{note}")
            return {"ok": True, "dry_run": True, "note": note}
        fn = getattr(self.apply_mod, "sync_timezone_to_exit", None)
        if not callable(fn):
            raise RuntimeError("当前引擎不支持动态时区同步")
        res = fn()
        self._log(f"[{_stamp()}] {res.get('note', '时区已同步')}")
        return res

    def profile_launch(self, browser: str) -> dict:
        module = self._v03_module("browser_profile")
        with self._v03_guard():
            report = module.launch(profile_name="UsEnv-US", browser=browser)
        data = asdict(report)
        self._log(f"[{_stamp()}] 启动隔离浏览器（{browser}）：ok={report.ok}；{report.note}")
        return data

    def load_subscription_info(self) -> dict:
        if self.mode == "demo":
            return {}
        try:
            from . import subscription
            return subscription.load_saved_subscription()
        except Exception:
            return {}

    def update_subscription(self, url: str) -> dict:
        if self.mode == "demo":
            return {"ok": True, "node_count": 3, "us_count": 3, "note": "演示模式：未访问网络"}
        from . import subscription
        with self._v03_guard(always_dry=(self.mode != "real")):
            res = subscription.update_subscription(url)
        self._log(f"[{_stamp()}] {res.note}")
        return asdict(res)

    def restore(self) -> _DemoReport:
        if self.mode == "demo":
            note = "演示模式：无需恢复（从未改动系统）"
            self._log(f"[{_stamp()}] [演示] 恢复；{note}")
            return _DemoReport(_DEMO_NODES[0], "DEMO", "DEMO", "DEMO", False, False, note)
        if self.mode == "dry-run":
            note = "演练模式：未执行任何恢复动作"
            self._log(f"[{_stamp()}] [演练] 恢复；{note}")
            return _DemoReport(_DEMO_NODES[0], "—（未执行）", "—", "—", False, False, note)
        try:
            report = self.apply_mod.restore()
            self._log(f"[{_stamp()}] 恢复已执行")
            return report
        except Exception as exc:
            self._log(f"[{_stamp()}] 恢复失败：{exc}")
            raise RuntimeError(f"恢复失败：{exc}") from exc

    def home_status(self) -> dict[str, Any]:
        """v0.4 外层事务只读状态；非 real 模式绝不读取真实状态目录。"""
        try:
            module = self._v03_module("home_isolation")
            with self._v03_guard():
                return module.status()
        except Exception:
            return {"phase": "unknown", "phase_label": "UNKNOWN", "ok": False,
                    "delivered": False, "recovery_required": True,
                    "errors": ["HOME_STATUS_READ_FAILED"]}

    def home_engage(self) -> dict[str, Any]:
        """一键家庭版隔离：读取人工部署记录；无效时仍由预检失败关闭。"""
        node = self.best_node()
        module = self._v03_module("home_isolation")
        deployment = self._v03_module("diagnostics").read_home_deployment_record()
        kwargs = ({"deployment_record": deployment["record"]}
                  if deployment["status"] == "valid" else {})
        with self._v03_guard():
            report = module.engage(node, **kwargs)
        report = dict(report)
        report["deployment_record"] = {
            "status": deployment["status"], "reason": deployment["reason"],
        }
        if deployment["status"] != "valid":
            hint = ("部署记录缺失或无效；请按 REAL_MACHINE_CHECKLIST_HOME.md §1 "
                    "在状态目录填写 home_deployment_record.json，未确认前不会放行")
            report["operator_hint"] = hint
            self._log("家庭版部署记录未放行：%s；%s", deployment["reason"], hint)
        else:
            self._log("家庭版部署记录校验通过并传入 engage；许可内容不进入日志")
        self._log("home_isolation.engage 完成；phase=%s；delivered=%s；dry_run=%s",
                  report.get("phase"), report.get("delivered"), report.get("dry_run"))
        return report

    def home_disengage(self) -> dict[str, Any]:
        """一键恢复：清理本事务沙箱并逆序恢复核心，UNKNOWN 不粉饰。"""
        module = self._v03_module("home_isolation")
        with self._v03_guard():
            report = module.disengage()
        self._log("home_isolation.disengage 完成；phase=%s；recovery_required=%s",
                  report.get("phase"), report.get("recovery_required"))
        return report

    # 界面从 Status duck typing 读取的必需字段（Muse 已拍板的 §3.1 契约）
    _STATUS_FIELDS = ("ip", "geo", "timezone", "tun", "dns_leak")

    def status(self) -> dict:
        if self.mode in ("real", "dry-run") and self.apply_mod:
            try:
                s = self.apply_mod.status()
                # 契约校验：字段缺失要明确报出来，不用 "?" 静默掩盖（避免界面显示假状态）。
                absent = [f for f in self._STATUS_FIELDS if _attr(s, f, _MISSING) is _MISSING]
                if absent:
                    raise RuntimeError(f"Status 缺少界面必需字段：{', '.join(absent)}")
                note = _attr(s, "note", "") or ("真实探测" if not _attr(s, "dry_run", False) else "演练：未查询公网 IP/DNS")
                return {
                    "ip": _attr(s, "ip", "?"),
                    "geo": _attr(s, "geo", "?"),
                    "timezone": _attr(s, "timezone", "?"),
                    "tun": _attr(s, "tun", "?"),
                    "dns_leak": _attr(s, "dns_leak", "?"),
                    "exit_purity": _attr(s, "exit_purity", "—") or "—",
                    "note": note,
                }
            except Exception as exc:
                self._log(f"[{_stamp()}] 状态探测失败：{exc}")
                raise RuntimeError(f"状态探测失败：{exc}") from exc
        return {
            "ip": "DEMO（未检测）", "geo": "DEMO", "timezone": "DEMO",
            "tun": "DEMO", "dns_leak": "DEMO", "exit_purity": "DEMO", "note": "演示数据，非真实状态",
        }

    # -- v0.3：诊断、独立浏览器档案、时间管理 ------------------------------
    @contextlib.contextmanager
    def _v03_guard(self, *, always_dry: bool = False):
        """非真实界面模式和一键自测强制 dry-run，并精确还原调用前环境。"""
        force_dry = always_dry or self.mode != "real"
        previous = os.environ.get("USENV_DRY_RUN")
        if force_dry:
            os.environ["USENV_DRY_RUN"] = "1"
        try:
            yield
        finally:
            if force_dry:
                if previous is None:
                    os.environ.pop("USENV_DRY_RUN", None)
                else:
                    os.environ["USENV_DRY_RUN"] = previous

    @staticmethod
    def _v03_module(name: str) -> Any:
        return importlib.import_module(f"us_env.{name}")

    def doctor(self) -> dict:
        with self._v03_guard():
            report = self._v03_module("diagnostics").doctor()
        self._log(f"[{_stamp()}] 统一诊断采集完成：ok={report.get('ok')}；"
                  f"阻塞 {len(report.get('blockers', []))} 项（不代表真机验收通过）")
        return report

    def profile_apply(self, browser: str) -> dict:
        module = self._v03_module("browser_profile")
        with self._v03_guard():
            report = module.apply(module.BrowserProfile(browser=browser))
        data = {"browser": browser, "profile_name": "UsEnv-US", **asdict(report)}
        self._log(f"[{_stamp()}] 浏览器档案创建/启用：{browser}，ok={report.ok}；"
                  f"errors={report.errors or '无'}")
        return data

    def profile_restore(self, browser: str) -> dict:
        module = self._v03_module("browser_profile")
        with self._v03_guard():
            report = module.restore("UsEnv-US", browser)
        data = {"browser": browser, "profile_name": "UsEnv-US", **asdict(report)}
        self._log(f"[{_stamp()}] 浏览器档案停用：{browser}，ok={report.ok}；"
                  f"errors={report.errors or '无'}")
        return data

    @staticmethod
    def timezones() -> tuple[str, ...]:
        module = Backend._v03_module("time_sync")
        return tuple(module.WINDOWS_TZ)

    def time_apply(self, timezone_name: str, ntp_server: str) -> dict:
        module = self._v03_module("time_sync")
        node_type = self._v03_module("nodes").Node
        node = node_type("TIME-ZONE-ONLY", "", 0, "none", "US", timezone_name)
        with self._v03_guard():
            report = module.apply(node, ntp_server)
        data = asdict(report)
        self._log(f"[{_stamp()}] 时间配置应用：ok={report.ok}；timezone={report.timezone}；"
                  f"errors={report.errors or '无'}")
        return data

    def time_restore(self) -> dict:
        module = self._v03_module("time_sync")
        with self._v03_guard():
            report = module.restore()
        data = asdict(report)
        self._log(f"[{_stamp()}] 时间配置恢复：ok={report.ok}；errors={report.errors or '无'}")
        return data

    def selftest_v03(self) -> dict:
        output = io.StringIO()
        error = ""
        try:
            with self._v03_guard(always_dry=True), contextlib.redirect_stdout(output):
                cli = self._v03_module("main")
                returncode = cli.main(["--selftest-v03"])
        except Exception as exc:
            returncode = 1
            error = f"{type(exc).__name__}: {exc}"
        result = {
            "ok": returncode == 0 and not error,
            "returncode": returncode,
            "errors": [error] if error else [],
            "output": output.getvalue(),
            "note": "强制 dry-run；诊断使用合成输入，档案使用临时目录，时间使用内存后端",
        }
        self._log(f"[{_stamp()}] v0.3 一键自测：ok={result['ok']}，returncode={returncode}")
        return result


# ---------------------------------------------------------------------------
# 无显示器自检：验证按钮背后的完整流程（refresh/apply/restore/status）。
# ---------------------------------------------------------------------------


def selftest() -> int:
    print("== us_env.gui 后端流程自检（DEMO 模式，不启动 Tk、不改系统）==")
    logs: list[str] = []
    b = Backend(mode="demo", log=logs.append)
    assert b.is_demo and b.mode == "demo", b.mode

    rows = b.refresh()
    assert len(rows) == 3, rows
    assert sum(1 for r in rows if r["best"]) == 1, "应且仅应标出一个最优节点"
    assert all("[演示]" in r["name"] for r in rows), "演示节点名必须带演示标识"
    print(f"[1] 节点检测：{len(rows)} 行，最优={[r['name'] for r in rows if r['best']]} -> OK")

    rep = b.apply()
    assert "未修改系统" in rep.note and rep.ip.startswith("DEMO"), rep
    print(f"[2] 一键美国（演示）：{rep.note} -> OK")

    rrep = b.restore()
    assert "无需恢复" in rrep.note, rrep
    print(f"[3] 恢复（演示）：{rrep.note} -> OK")

    st = b.status()
    assert st["note"].startswith("演示数据"), st
    print(f"[4] 状态面板：{st['ip']} / {st['geo']} / {st['timezone']} -> OK")

    dry = Backend(mode="dry-run", log=logs.append)
    d_rep = dry.apply()
    assert "未执行" in d_rep.note, d_rep
    print(f"[5] 演练模式：{d_rep.note} -> OK")

    # 失败路径：dry-run 下引擎未加载，status 走只读占位，不应抛异常
    assert dry.status()["note"] == "演示数据，非真实状态"
    print("[6] 失败安全：DEMO/dry-run 均不触碰系统 -> OK")
    print(f"自检通过：6/6；日志 {len(logs)} 条")
    return 0


def v03_selftest() -> int:
    """GUI 新增接线离线自检；保留上面的 v0.1 6/6 输出契约不变。"""
    print("== us_env.gui v0.3 接线自检（强制 dry-run，不启动 Tk）==")
    logs: list[str] = []
    previous_dry = os.environ.get("USENV_DRY_RUN")
    b = Backend(mode="dry-run", log=logs.append)

    report = b.doctor()
    assert {"ok", "configuration", "blockers", "unknowns", "next_actions"} <= set(report)
    assert "零公网查询、零系统修改" in report["note"]
    print("[1/9] OK 统一诊断结果包含状态、阻塞、未知项和下一步")

    edge = b.profile_apply("edge")
    assert edge["ok"] and edge["dry_run"] and not edge["errors"]
    print("[2/9] OK Edge 独立档案创建/启用使用临时后端")

    edge_restored = b.profile_restore("edge")
    assert edge_restored["ok"] and edge_restored["dry_run"]
    print("[3/9] OK Edge 档案停用返回真实报告，不删除真实浏览数据")

    chrome = b.profile_apply("chrome")
    assert chrome["ok"] and chrome["dry_run"]
    assert b.profile_restore("chrome")["ok"]
    print("[4/9] OK Chrome 选择与创建/停用接线一致")

    applied = b.time_apply("America/New_York", "time.nist.gov")
    assert applied["ok"] and applied["dry_run"] and applied["timezone"] == "America/New_York"
    print("[5/9] OK 美国时区/NTP 应用使用内存后端")

    restored = b.time_restore()
    assert restored["ok"] and restored["dry_run"]
    print("[6/9] OK 时间恢复报告包含原时区和 NTP 状态")

    invalid_browser = b.profile_apply("firefox")
    invalid_time = b.time_apply("Mars/Olympus", "bad host")
    assert not invalid_browser["ok"] and invalid_browser["errors"]
    assert not invalid_time["ok"] and invalid_time["errors"]
    print("[7/9] OK 无效浏览器/时区/NTP 返回失败，不伪装成功")

    real_mode = Backend(mode="real", log=logs.append)
    tested = real_mode.selftest_v03()
    assert tested["ok"] and "26/26" in tested["output"], tested
    print("[8/9] OK 即使界面为 real，一键自测也强制 dry-run 并通过 26/26")

    assert os.environ.get("USENV_DRY_RUN") == previous_dry
    assert any("统一诊断" in line for line in logs)
    print("[9/9] OK 调用后环境变量精确还原，操作摘要进入既有日志通道")
    print("=== GUI v0.3 接线自测通过 9/9（零真实系统/浏览器/NTP 修改）===")
    home_deploy_selftest()
    return 0


def home_deploy_selftest() -> int:
    """v0.4 部署记录接线续项 10–16；仅用临时文件与合成 engage。"""
    print("== us_env.gui 部署记录接线扩展自检（临时目录，不写真实许可）==")
    diagnostics = Backend._v03_module("diagnostics")
    home = Backend._v03_module("home_isolation")
    sandboxie = Backend._v03_module("sandboxie_backend")
    previous_state = os.environ.get("USENV_STATE_DIR")
    previous_dry = os.environ.get("USENV_DRY_RUN")
    original_engage = home.engage
    calls: list[dict[str, Any] | None] = []
    with tempfile.TemporaryDirectory(prefix="usenv-home-deploy-selftest-") as temp_dir:
        try:
            os.environ["USENV_STATE_DIR"] = temp_dir
            os.environ["USENV_DRY_RUN"] = "1"
            backend = Backend(mode="dry-run")
            backend.best_node = lambda: {"name": "DRY-RUN"}  # type: ignore[method-assign]

            def fake_engage(node: Any, **kwargs: Any) -> dict[str, Any]:
                record = kwargs.get("deployment_record")
                calls.append(record)
                ok = record is not None
                return {
                    "ok": ok, "phase": "isolated" if ok else "failed",
                    "delivered": False, "dry_run": True,
                    "recovery_required": False,
                    "errors": [] if ok else ["LICENSE_UNKNOWN"],
                    "unknowns": [],
                }

            home.engage = fake_engage
            path = diagnostics.home_deployment_record_path()
            record = {
                "schema_version": 1,
                "windows_build": "22631",
                "sandboxie_version": "1.15.0",
                "license_tier": "offline-test-only",
                "license_verified": True,
                "evidence_url": "https://sandboxie-plus.com/downloads/",
            }
            path.write_text(json.dumps(record), encoding="utf-8")
            report = backend.home_engage()
            assert calls[-1] == record and report["ok"]
            assert report["deployment_record"]["status"] == "valid"
            assert "record" not in report["deployment_record"] and "operator_hint" not in report
            print("[10/16] OK 有效记录读取后逐值透传 engage，报告不回显许可内容")

            path.unlink()
            report = backend.home_engage()
            assert calls[-1] is None and not report["ok"]
            assert "LICENSE_UNKNOWN" in report["errors"]
            assert report["deployment_record"]["status"] == "missing"
            assert "REAL_MACHINE_CHECKLIST_HOME.md §1" in report["operator_hint"]
            print("[11/16] OK 文件缺失不传记录，保留 LICENSE_UNKNOWN 并提示清单 §1")

            path.write_text('{"schema_version":', encoding="utf-8")
            report = backend.home_engage()
            assert calls[-1] is None and not report["ok"]
            assert report["deployment_record"] == {
                "status": "present", "reason": "DEPLOYMENT_RECORD_INVALID_JSON",
            }
            print("[12/16] OK 损坏 JSON 失败关闭，异常正文与路径不进入报告")

            path.write_text(json.dumps(dict(record, license_tier="unknown")), encoding="utf-8")
            report = backend.home_engage()
            assert calls[-1] is None and not report["ok"]
            assert report["deployment_record"]["status"] == "present"
            assert report["deployment_record"]["reason"] == "DEPLOYMENT_RECORD_INVALID"
            print("[13/16] OK unknown tier 按既有契约拒绝，不伪造许可放行")

            without_evidence = {key: value for key, value in record.items() if key != "evidence_url"}
            path.write_text(json.dumps(without_evidence), encoding="utf-8")
            report = backend.home_engage()
            assert calls[-1] is None and not report["ok"]
            assert report["deployment_record"]["status"] == "present"
            assert "LICENSE_UNKNOWN" in report["errors"]
            print("[14/16] OK 缺 evidence_url 失败关闭，仍不传部署记录")

            path.write_text(json.dumps(record), encoding="utf-8")
            sandbox = {"ok": False, "dry_run": True, "errors": ["DRY_RUN"]}
            doctor = diagnostics.doctor(
                sandbox_report=sandbox, source_loader=lambda: [], node_loader=lambda _: [],
            )
            summary = doctor["home_deployment_record"]
            assert summary == {"status": "valid", "valid": True, "reason": "DEPLOYMENT_RECORD_VALID"}
            assert record["license_tier"] not in json.dumps(summary)
            assert record["evidence_url"] not in json.dumps(summary)
            path.unlink()
            missing_doctor = diagnostics.doctor(
                sandbox_report=sandbox, source_loader=lambda: [], node_loader=lambda _: [],
            )
            assert missing_doctor["home_deployment_record"]["status"] == "missing"
            assert any("REAL_MACHINE_CHECKLIST_HOME.md §1" in item
                       for item in missing_doctor["next_actions"])
            print("[15/16] OK 诊断含 valid/missing 摘要行，只含状态与固定原因码")

            root = Path(__file__).resolve().parents[2]
            sample_path = root / "us-env" / "sample-config" / "home_deployment_record.sample.json"
            sample = json.loads(sample_path.read_text(encoding="utf-8"))
            assert set(sample) == set(record)
            assert sandboxie._validate_record(sample) is None
            ignore_text = (root / ".gitignore").read_text(encoding="utf-8")
            assert "home_deployment_record.json" in ignore_text.splitlines()
            source = Path(__file__).read_text(encoding="utf-8")
            assert "v0.4 家庭版一键隔离（真机验收前未交付）" in source
            assert 'self.home_status_var = tk.StringVar(value="未交付")' in source
            assert "编排阶段完成（真机矩阵未验收，仍未交付）" in source
            print("[16/16] OK 脱敏样例字段齐且不可直接放行；本地文件忽略；未交付三处保留")
        finally:
            home.engage = original_engage
            if previous_state is None:
                os.environ.pop("USENV_STATE_DIR", None)
            else:
                os.environ["USENV_STATE_DIR"] = previous_state
            if previous_dry is None:
                os.environ.pop("USENV_DRY_RUN", None)
            else:
                os.environ["USENV_DRY_RUN"] = previous_dry
    print("=== GUI 部署记录接线扩展自测通过 7/7（累计 16/16；纯离线合成）===")
    return 0


# ---------------------------------------------------------------------------
# Tk 界面
# ---------------------------------------------------------------------------


# 缺 tkinter 时用 object 作占位基类，保证模块可导入（自检用）；
# 真正的 App 只会在 tkinter 可用的 main() 分支里被实例化。
_TkBase = tk.Tk if tk is not None else object


class App(_TkBase):
    def __init__(self, backend: Backend) -> None:
        super().__init__()
        self.backend = backend
        self.title("UsEnv 纯净隔离助手（托盘常驻）")
        self.geometry("1020x780")
        self._queue: queue.Queue[Callable[[], None]] = queue.Queue()
        self._log_lines: list[str] = []
        self._busy = False
        self._quitting = False
        self._last_auto_ip = ""
        self._active_node_name = ""
        self._cleanest_node_name = ""
        self._last_node_rows: list[dict] = []
        self._node_speeds: dict[str, float] = {}
        self._node_purity: dict[str, dict[str, Any]] = {}
        self._node_regions: dict[str, str] = {}
        self._tray = None
        self._instance_srv = None
        self._build()
        self.backend._log = self._log
        self.protocol("WM_DELETE_WINDOW", self.hide_to_tray)
        self._start_daemon_services()
        self.after(80, self._poll)
        self.after(45000, self._tick_auto_tz)
        # 启动时拉一次状态，但真实 apply 需用户确认，不自动执行
        self._safe_refresh(initial=True)
        self._refresh_home_status()

    def _start_daemon_services(self) -> None:
        from .tray import SingleInstanceServer, WindowsTray

        self._instance_srv = SingleInstanceServer(lambda: self._queue.put(self.show_from_tray))
        self._instance_srv.start()

        def call_ui(fn: Callable[[], None]) -> None:
            self._queue.put(fn)

        menu = [
            ("打开主界面", lambda: call_ui(self.show_from_tray)),
            ("---", None),
            ("一键纯净隔离", lambda: call_ui(lambda: (self.show_from_tray(), self.on_apply()))),
            ("家庭版一键隔离", lambda: call_ui(lambda: (self.show_from_tray(), self.on_home_engage()))),
            ("家庭版一键恢复", lambda: call_ui(lambda: (self.show_from_tray(), self.on_home_disengage()))),
            ("时区跟随节点位置", lambda: call_ui(self.on_sync_timezone)),
            ("启动隔离浏览器", lambda: call_ui(self.on_profile_launch)),
            ("恢复原状", lambda: call_ui(lambda: (self.show_from_tray(), self.on_restore()))),
            ("---", None),
            ("退出程序", lambda: call_ui(self.quit_app)),
        ]
        self._tray = WindowsTray("UsEnv 纯净隔离助手（点击打开）", menu)
        self._tray.start()

    def hide_to_tray(self) -> None:
        if self._quitting:
            self.quit_app()
            return
        self.withdraw()
        self._log(f"[{_stamp()}] 窗口已最小化到右下角系统托盘（后台继续守护）")

    def show_from_tray(self) -> None:
        self.deiconify()
        try:
            self.state("normal")
        except Exception:
            pass
        self.lift()
        self.focus_force()

    def quit_app(self) -> None:
        self._quitting = True
        # 退出只清后台同步门禁，不删除 apply-state 原始恢复点。
        try:
            clear_gate = getattr(self.backend.apply_mod, "clear_isolation_active", None)
            if callable(clear_gate):
                clear_gate()
        except Exception as exc:
            self._log(f"[{_stamp()}] 退出清理隔离门禁失败：{type(exc).__name__}；恢复点仍保留")
        if self._tray is not None:
            self._tray.stop()
        if self._instance_srv is not None:
            self._instance_srv.stop()
        try:
            from . import subscription
            subscription.stop_managed_core()
        except Exception:
            pass
        self.destroy()

    def _auto_tz_allowed(self) -> bool:
        """门禁不可读/不存在时失败关闭；只有 apply 成功标志才允许后台同步。"""
        if (self._quitting or self._busy or self.backend.mode != "real"
                or not getattr(self, "auto_tz_var", None) or not self.auto_tz_var.get()):
            return False
        gate = getattr(self.backend.apply_mod, "isolation_active", None)
        if not callable(gate):
            return False
        try:
            return bool(gate())
        except Exception:
            return False

    def _auto_tz_check(self) -> bool:
        """执行一次巡检；保持只有 IP 变化才进入同步判断的省电语义。"""
        if not self._auto_tz_allowed():
            return False
        try:
            st = self.backend.apply_mod.collect_status(force_live=False)
            ip = getattr(st, "ip", "") or ""
            exit_tz = getattr(st, "exit_timezone", "") or ""
            win_tz = self.backend.apply_mod._iana_to_windows_tz(exit_tz) if exit_tz else None
            cur_tz = getattr(st, "timezone", "") or ""
            if ip and ip != self._last_auto_ip and win_tz and win_tz != cur_tz:
                self._last_auto_ip = ip
                res = self.backend.apply_mod.sync_timezone_to_exit()
                self._queue.put(lambda: self._on_auto_tz_synced(res))
                return True
            if ip:
                self._last_auto_ip = ip
        except Exception:
            pass
        return False

    def _tick_auto_tz(self) -> None:
        if not self._quitting:
            if self._auto_tz_allowed():
                threading.Thread(target=self._auto_tz_check, daemon=True, name="usenv-auto-tz").start()
            self.after(45000, self._tick_auto_tz)

    def _on_auto_tz_synced(self, res: dict) -> None:
        self._log(f"[{_stamp()}] [后台自动同步] {res.get('note', '时区已跟随节点真实位置')}")
        if "timezone" in self.status_vars and res.get("windows_timezone"):
            self.status_vars["timezone"].set(str(res["windows_timezone"]))
        if "ip" in self.status_vars and res.get("ip"):
            self.status_vars["ip"].set(str(res["ip"]))
        if "geo" in self.status_vars and res.get("geo"):
            self.status_vars["geo"].set(str(res["geo"]))

    # -- 布局 -------------------------------------------------------------
    def _build(self) -> None:
        top = ttk.Frame(self, padding=8)
        top.pack(fill="x")
        mode_text = {
            "real": "模式：真实引擎",
            "dry-run": "模式：演练（不改动系统）",
            "demo": "模式：DEMO 演示数据（非真实节点/IP）",
        }[self.backend.mode]
        self.lbl_mode = ttk.Label(top, text=mode_text, font=("Segoe UI", 10, "bold"))
        self.lbl_mode.pack(side="left")
        ttk.Label(top, text="  关闭窗口将最小化到右下角托盘常驻",
                  foreground="#8a5a00").pack(side="left")
        self.auto_tz_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(top, text="后台自动跟随节点真实时区", variable=self.auto_tz_var).pack(side="right", padx=(8, 0))
        ttk.Button(top, text="退出程序", command=self.quit_app).pack(side="right")

        # 订阅管理栏（仅保存在本机 %LOCALAPPDATA%\UsEnv，无需打开 Clash Verge）
        subf = ttk.LabelFrame(self, text="订阅管理（本机直连 verge-mihomo 核心，无需打开 Clash Verge）", padding=6)
        subf.pack(fill="x", padx=8, pady=(0, 6))
        ttk.Label(subf, text="订阅链接：").pack(side="left")
        saved_sub = self.backend.load_subscription_info()
        self.sub_url_var = tk.StringVar(value=str(saved_sub.get("url") or ""))
        self.sub_entry = ttk.Entry(subf, textvariable=self.sub_url_var, width=48, show="*")
        self.sub_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.sub_show_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            subf, text="显示", variable=self.sub_show_var,
            command=lambda: self.sub_entry.configure(show="" if self.sub_show_var.get() else "*"),
        ).pack(side="left", padx=(0, 6))
        self.btn_sub_update = ttk.Button(subf, text="更新订阅", command=self.on_update_subscription)
        self.btn_sub_update.pack(side="left", padx=(0, 8))
        sub_hint = f"上次更新：{saved_sub['updated_at']}" if saved_sub.get("updated_at") else "未配置（或使用本机 Clash 配置）"
        self.sub_status_var = tk.StringVar(value=sub_hint)
        ttk.Label(subf, textvariable=self.sub_status_var, foreground="#555555").pack(side="left")

        # 节点列表
        mid = ttk.Frame(self, padding=(8, 0))
        mid.pack(fill="both", expand=True)
        cols = ("name", "region", "latency", "speed", "purity", "flag")
        self.tree = ttk.Treeview(mid, columns=cols, show="headings", height=8)
        for key, text, width in [
            ("name", "节点", 200), ("region", "地区", 150),
            ("latency", "延迟(ms)", 75), ("speed", "速度(Mbps)", 80),
            ("purity", "纯净度", 145), ("flag", "标记", 105),
        ]:
            self.tree.heading(key, text=text)
            self.tree.column(key, width=width, anchor="w")
        self.tree.pack(fill="both", expand=True, side="left")
        sb = ttk.Scrollbar(mid, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self._on_tree_select)
        self.tree.bind("<Double-1>", lambda _e: self.on_switch_node())

        # 节点选择与直接切换栏
        sel_bar = ttk.Frame(self, padding=(8, 6, 8, 0))
        sel_bar.pack(fill="x")
        ttk.Label(sel_bar, text="已选节点：").pack(side="left")
        self.selected_node_var = tk.StringVar(value="")
        self.node_combo = ttk.Combobox(
            sel_bar, textvariable=self.selected_node_var,
            values=(), width=38, state="readonly",
        )
        self.node_combo.pack(side="left", padx=(0, 8))
        self.node_combo.bind("<<ComboboxSelected>>", self._on_combo_select)
        self.btn_switch_node = ttk.Button(sel_bar, text="切换节点", command=self.on_switch_node)
        self.btn_switch_node.pack(side="left", padx=(0, 8))
        self.btn_speed_test = ttk.Button(sel_bar, text="测当前节点速度", command=self.on_speed_test)
        self.btn_speed_test.pack(side="left", padx=(0, 8))
        self.btn_purity_scan = ttk.Button(sel_bar, text="扫描最干净节点", command=self.on_purity_scan)
        self.btn_purity_scan.pack(side="left", padx=(0, 10))
        self.active_node_var = tk.StringVar(value="未手动切换")
        ttk.Label(sel_bar, text="当前节点：").pack(side="left")
        ttk.Label(sel_bar, textvariable=self.active_node_var, foreground="#0a7d28").pack(side="left")

        # 按钮区
        btns = ttk.Frame(self, padding=8)
        btns.pack(fill="x")
        self.btn_apply = tk.Button(btns, text="一键纯净隔离", bg="#1f6feb", fg="white",
                                   font=("Segoe UI", 13, "bold"), width=16,
                                   command=self.on_apply)
        self.btn_apply.pack(side="left", padx=(0, 8))
        self.btn_restore = ttk.Button(btns, text="恢复", command=self.on_restore)
        self.btn_restore.pack(side="left", padx=(0, 8))
        self.btn_refresh = ttk.Button(btns, text="重新检测", command=self.on_refresh)
        self.btn_refresh.pack(side="left", padx=(0, 8))
        self.btn_sync_tz = ttk.Button(btns, text="时区跟随节点位置", command=self.on_sync_timezone)
        self.btn_sync_tz.pack(side="left", padx=(0, 8))

        self.prefer_pure_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(btns, text="优先纯净节点", variable=self.prefer_pure_var).pack(side="left", padx=(4, 6))
        self.isolate_browser_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(btns, text="同步隔离浏览器", variable=self.isolate_browser_var).pack(side="left")

        # 状态面板
        stf = ttk.LabelFrame(self, text="当前状态", padding=8)
        stf.pack(fill="x", padx=8)
        self.status_vars: dict[str, tk.StringVar] = {}
        for i, (key, label) in enumerate([
            ("ip", "出口 IP"), ("geo", "归属地"), ("timezone", "时区"),
            ("tun", "TUN"), ("dns_leak", "DNS 泄漏"), ("exit_purity", "节点纯净度"),
            ("speed", "下载速度"),
        ]):
            ttk.Label(stf, text=label + "：").grid(row=i // 3 * 2, column=(i % 3) * 2, sticky="e")
            var = tk.StringVar(value="—")
            ttk.Label(stf, textvariable=var, width=22).grid(
                row=i // 3 * 2, column=(i % 3) * 2 + 1, sticky="w")
            self.status_vars[key] = var

        # v0.4 家庭版一键入口：编排完成也不等于真机验收/交付。
        v04 = ttk.LabelFrame(self, text="v0.4 家庭版一键隔离（真机验收前未交付）", padding=8)
        v04.pack(fill="x", padx=8, pady=(8, 0))
        self.btn_home_engage = ttk.Button(v04, text="一键隔离", command=self.on_home_engage)
        self.btn_home_engage.pack(side="left", padx=(0, 8))
        self.btn_home_disengage = ttk.Button(v04, text="一键恢复", command=self.on_home_disengage)
        self.btn_home_disengage.pack(side="left", padx=(0, 12))
        self.home_status_var = tk.StringVar(value="未交付")
        ttk.Label(v04, text="阶段：").pack(side="left")
        ttk.Label(v04, textvariable=self.home_status_var, foreground="#8a5a00").pack(side="left")
        ttk.Label(v04, text="  使用独立事务沙箱；UNKNOWN/失败不会显示已恢复",
                  foreground="#8a5a00").pack(side="left", padx=(12, 0))

        # v0.3 功能区：沿用现有按钮、日志与二次确认，不另起界面。
        self._v03_controls: list[tuple[Any, str]] = []
        v03 = ttk.LabelFrame(self, text="v0.3 功能增强（自测始终 dry-run）", padding=8)
        v03.pack(fill="x", padx=8, pady=(8, 0))
        btn_doctor = ttk.Button(v03, text="统一诊断", command=self.on_doctor)
        btn_doctor.grid(row=0, column=0, padx=(0, 8), pady=2, sticky="w")
        self._v03_controls.append((btn_doctor, "normal"))
        btn_test = ttk.Button(v03, text="v0.3 一键自测", command=self.on_selftest_v03)
        btn_test.grid(row=0, column=1, padx=(0, 8), pady=2, sticky="w")
        self._v03_controls.append((btn_test, "normal"))
        ttk.Label(v03, text="诊断 ok 仅表示采集完成，不代表真实环境验收通过",
                  foreground="#8a5a00").grid(row=0, column=2, columnspan=5, sticky="w")

        ttk.Label(v03, text="浏览器：").grid(row=1, column=0, pady=(6, 2), sticky="e")
        self.browser_var = tk.StringVar(value="chrome")
        browser_box = ttk.Combobox(v03, textvariable=self.browser_var,
                                   values=("edge", "chrome"), width=10, state="readonly")
        browser_box.grid(row=1, column=1, pady=(6, 2), sticky="w")
        self._v03_controls.append((browser_box, "readonly"))
        btn_profile_apply = ttk.Button(v03, text="创建/启用独立档案", command=self.on_profile_apply)
        btn_profile_apply.grid(row=1, column=2, padx=8, pady=(6, 2), sticky="w")
        self._v03_controls.append((btn_profile_apply, "normal"))
        btn_profile_restore = ttk.Button(v03, text="停用档案（保留数据）", command=self.on_profile_restore)
        btn_profile_restore.grid(row=1, column=3, pady=(6, 2), sticky="w")
        self._v03_controls.append((btn_profile_restore, "normal"))
        btn_profile_launch = ttk.Button(v03, text="启动隔离浏览器", command=self.on_profile_launch)
        btn_profile_launch.grid(row=1, column=4, padx=8, pady=(6, 2), sticky="w")
        self._v03_controls.append((btn_profile_launch, "normal"))

        ttk.Label(v03, text="美国时区：").grid(row=2, column=0, pady=(6, 2), sticky="e")
        zones = self.backend.timezones()
        self.timezone_var = tk.StringVar(value="America/New_York" if "America/New_York" in zones else zones[0])
        timezone_box = ttk.Combobox(v03, textvariable=self.timezone_var,
                                    values=zones, width=24, state="readonly")
        timezone_box.grid(row=2, column=1, pady=(6, 2), sticky="w")
        self._v03_controls.append((timezone_box, "readonly"))
        ttk.Label(v03, text="NTP：").grid(row=2, column=2, pady=(6, 2), sticky="e")
        self.ntp_var = tk.StringVar(value="time.nist.gov")
        ntp_box = ttk.Combobox(v03, textvariable=self.ntp_var,
                               values=("time.nist.gov", "time.windows.com", "pool.ntp.org"), width=20)
        ntp_box.grid(row=2, column=3, pady=(6, 2), sticky="w")
        self._v03_controls.append((ntp_box, "normal"))
        btn_time_apply = ttk.Button(v03, text="应用时区/NTP", command=self.on_time_apply)
        btn_time_apply.grid(row=2, column=4, padx=8, pady=(6, 2), sticky="w")
        self._v03_controls.append((btn_time_apply, "normal"))
        btn_time_restore = ttk.Button(v03, text="恢复时间配置", command=self.on_time_restore)
        btn_time_restore.grid(row=2, column=5, pady=(6, 2), sticky="w")
        self._v03_controls.append((btn_time_restore, "normal"))

        # 日志区
        logf = ttk.LabelFrame(self, text="日志", padding=4)
        logf.pack(fill="both", expand=True, padx=8, pady=8)
        self.logbox = tk.Text(logf, height=6, state="disabled")
        self.logbox.pack(fill="both", expand=True, side="left")
        lsb = ttk.Scrollbar(logf, orient="vertical", command=self.logbox.yview)
        self.logbox.configure(yscrollcommand=lsb.set)
        lsb.pack(side="right", fill="y")

    # -- 线程安全的 UI 更新（工作线程只入队，主线程 after 里执行） --------
    def _poll(self) -> None:
        try:
            while True:
                self._queue.get_nowait()()
        except queue.Empty:
            pass
        self.after(80, self._poll)

    def _log(self, text: str) -> None:
        self._queue.put(lambda: self._append_log(text))

    def _append_log(self, text: str) -> None:
        self._log_lines.append(text)
        self.logbox.configure(state="normal")
        self.logbox.insert("end", text + "\n")
        self.logbox.see("end")
        self.logbox.configure(state="disabled")

    def _busy_ui(self, busy: bool) -> None:
        state = "disabled" if busy else "normal"
        self.btn_apply.configure(state=state)
        self.btn_restore.configure(state=state)
        self.btn_refresh.configure(state=state)
        self.btn_sync_tz.configure(state=state)
        self.btn_sub_update.configure(state=state)
        self.btn_switch_node.configure(state=state)
        self.btn_speed_test.configure(state=state)
        self.btn_purity_scan.configure(state=state)
        self.node_combo.configure(state="disabled" if busy else "readonly")
        self.btn_home_engage.configure(state=state)
        self.btn_home_disengage.configure(state=state)
        for widget, normal_state in self._v03_controls:
            widget.configure(state="disabled" if busy else normal_state)
        self._busy = busy

    def _async(self, fn: Callable[[], Any], done: Callable[[Any], None]) -> None:
        def worker() -> None:
            try:
                result = fn()
                self._queue.put(lambda: done(result))
            except Exception as exc:
                message = str(exc)
                self._queue.put(lambda: self._on_error(message))
        threading.Thread(target=worker, daemon=True).start()

    def _on_error(self, msg: str) -> None:
        self._busy_ui(False)
        self._log(f"[{_stamp()}] 错误：{msg}")
        messagebox.showerror("操作失败", msg, parent=self)

    def _fmt(self, v: Any) -> str:
        if v is None:
            return "—"
        if isinstance(v, bool):
            return "是" if v else "否"
        if isinstance(v, float):
            return f"{v:.1f}"
        return str(v)

    # -- 按钮回调 ---------------------------------------------------------
    def _confirm_admin(self, action: str) -> bool:
        if self.backend.mode == "real":
            msg = (f"“{action}”需要管理员权限，会修改本机的时区、TUN、DNS、防火墙规则。\n"
                   "请确认：① 以管理员身份运行本程序；② 已了解操作可逆（“恢复”可还原）。\n\n"
                   "确定继续吗？")
        else:
            msg = (f"当前为{self.backend.mode}模式，“{action}”不会改动系统。\n确定继续演示吗？")
        return messagebox.askokcancel("权限确认", msg, parent=self)

    def _node_flag(self, row: dict) -> str:
        flag = "★ 最优" if row["best"] else ("可用" if row["ok"] else "不可用")
        if not row["ok"] and "超时" in row.get("note", ""):
            flag = "超时"
        if self._cleanest_node_name and row["name"] == self._cleanest_node_name:
            flag = "★ 最干净"
        if self._active_node_name and row["name"] == self._active_node_name:
            flag = f"● 当前（{flag}）"
        return flag

    def _on_tree_select(self, _event: Any = None) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        vals = self.tree.item(sel[0], "values")
        if vals:
            self.selected_node_var.set(str(vals[0]))

    def _on_combo_select(self, _event: Any = None) -> None:
        target = self.selected_node_var.get().strip()
        if not target:
            return
        for iid in self.tree.get_children():
            vals = self.tree.item(iid, "values")
            if vals and str(vals[0]) == target:
                self.tree.selection_set(iid)
                self.tree.focus(iid)
                self.tree.see(iid)
                break

    def _current_selected_node(self) -> str:
        name = self.selected_node_var.get().strip()
        if name:
            return name
        sel = self.tree.selection()
        if sel:
            vals = self.tree.item(sel[0], "values")
            if vals:
                return str(vals[0])
        return ""

    def _update_active_flags(self) -> None:
        by_name = {r["name"]: r for r in self._last_node_rows}
        for iid in self.tree.get_children():
            vals = list(self.tree.item(iid, "values"))
            if not vals:
                continue
            row = by_name.get(str(vals[0]))
            if row is not None:
                vals[5] = self._node_flag(row)
                self.tree.item(iid, values=tuple(vals))
                tags = []
                if row["best"]:
                    tags.append("best")
                if self._active_node_name and row["name"] == self._active_node_name:
                    tags.append("active")
                self.tree.item(iid, tags=tuple(tags))

    def _render_nodes(self, rows: list[dict]) -> None:
        previous = self.selected_node_var.get().strip()
        self._last_node_rows = [dict(r) for r in rows]
        self.tree.delete(*self.tree.get_children())
        node_names: list[str] = []
        best_name = ""
        target_iid = ""
        first_iid = ""
        for r in rows:
            node_names.append(r["name"])
            if r["best"] and not best_name:
                best_name = r["name"]
            flag = self._node_flag(r)
            spd_val = r["speed"]
            if spd_val is None and r["name"] in self._node_speeds:
                spd_val = self._node_speeds[r["name"]]
            purity_info = self._node_purity.get(r["name"])
            purity_text = str(purity_info.get("label") or "—") if purity_info else "—"
            region_text = self._node_regions.get(r["name"], r["region"])
            iid = self.tree.insert("", "end", values=(
                r["name"], region_text, self._fmt(r["latency"]),
                self._fmt(spd_val), purity_text, flag,
            ))
            if not first_iid:
                first_iid = iid
            tags = []
            if r["best"]:
                tags.append("best")
            if self._active_node_name and r["name"] == self._active_node_name:
                tags.append("active")
            if tags:
                self.tree.item(iid, tags=tuple(tags))
            if previous and r["name"] == previous:
                target_iid = iid
        self.tree.tag_configure("best", foreground="#0a7d28")
        self.tree.tag_configure("active", background="#e6f4ea")
        self.node_combo.configure(values=tuple(node_names))
        if node_names:
            chosen = previous if previous in node_names else (best_name or node_names[0])
            self.selected_node_var.set(chosen)
            if not target_iid:
                for iid in self.tree.get_children():
                    vals = self.tree.item(iid, "values")
                    if vals and str(vals[0]) == chosen:
                        target_iid = iid
                        break
            if target_iid or first_iid:
                pick = target_iid or first_iid
                self.tree.selection_set(pick)
                self.tree.focus(pick)
        else:
            self.selected_node_var.set("")

    def _safe_refresh(self, initial: bool = False) -> None:
        if self._busy:
            return
        self._busy_ui(True)
        self.tree.delete(*self.tree.get_children())
        if not initial:
            self._log(f"[{_stamp()}] 用户点击：重新检测")

        def progress(rows: list[dict]) -> None:
            snapshot = [dict(row) for row in rows]
            self._queue.put(lambda: self._render_nodes(snapshot))

        def done(rows: list[dict]) -> None:
            self._render_nodes(rows)
            # 顺带刷新只读状态
            try:
                st = self.backend.status()
                for key, var in self.status_vars.items():
                    var.set(self._fmt(st.get(key)))
            except Exception:
                pass  # 状态失败已记日志，不阻断节点列表
            self._busy_ui(False)
            if not initial:
                note = self.backend.last_refresh_note or f"检测到 {len(rows)} 个节点"
                if self.backend.last_refresh_timed_out:
                    messagebox.showwarning("部分检测完成", note, parent=self)
                else:
                    messagebox.showinfo("检测完成", note, parent=self)

        self._async(lambda: self.backend.refresh(progress), done)

    def on_refresh(self) -> None:
        self._safe_refresh()

    def on_update_subscription(self) -> None:
        if self._busy:
            return
        url = self.sub_url_var.get().strip()
        if not url:
            messagebox.showwarning("提示", "请先粘贴 Clash 订阅链接", parent=self)
            return
        self._busy_ui(True)
        self._log(f"[{_stamp()}] 用户点击：更新订阅（链接已脱敏，仅保存本机）")

        def done(res: dict) -> None:
            self._busy_ui(False)
            self.sub_status_var.set(f"上次更新：{res.get('updated_at', '刚刚')}（美国 {res.get('us_count', 0)} 个）")
            messagebox.showinfo("订阅更新成功", res.get("note", "已更新"), parent=self)
            self._safe_refresh()

        self._async(lambda: self.backend.update_subscription(url), done)

    def on_apply(self) -> None:
        if self._busy or not self._confirm_admin("一键纯净隔离"):
            return
        if not self.tree.get_children():
            self._log(f"[{_stamp()}] 没有可用节点：未发现美国节点，请确认 Clash Verge 已安装且订阅里有美国节点")
            return
        self._busy_ui(True)
        selected_name = self._current_selected_node()
        self._log(f"[{_stamp()}] 用户点击：一键纯净隔离（{'已选节点：' + selected_name if selected_name else '自动选优'}）")
        prefer_pure = bool(self.prefer_pure_var.get())
        isolate_browser = bool(self.isolate_browser_var.get())
        browser = self.browser_var.get()

        def done(rep: Any) -> None:
            self._busy_ui(False)
            for key, var in self.status_vars.items():
                var.set(self._fmt(_attr(rep, key)))
            note = _attr(rep, "note", "")
            self._log(f"[{_stamp()}] 一键纯净隔离结果：{_attr(rep, 'ip')} / {_attr(rep, 'geo')} / "
                      f"{_attr(rep, 'timezone')} / {_attr(rep, 'exit_purity', '—')}")
            messagebox.showinfo(
                "一键纯净隔离完成",
                f"出口 IP：{_attr(rep, 'ip')}\n归属地：{_attr(rep, 'geo')}\n"
                f"系统时区：{_attr(rep, 'timezone')}\n节点纯净度：{_attr(rep, 'exit_purity', '—')}\n"
                f"TUN：{_attr(rep, 'tun')}\nDNS 泄漏：{_attr(rep, 'dns_leak')}\n\n{note}",
                parent=self,
            )

        self._async(
            lambda: self.backend.apply(
                prefer_pure=prefer_pure, isolate_browser=isolate_browser,
                browser=browser, selected_name=selected_name,
            ),
            done,
        )

    def _apply_measured_speed(self, node_name: str, speed_mbps: float | None) -> None:
        if "speed" in self.status_vars:
            self.status_vars["speed"].set(f"{speed_mbps:.1f} Mbps" if speed_mbps is not None else "—")
        if speed_mbps is None or not node_name:
            return
        val = float(speed_mbps)
        self._node_speeds[node_name] = val
        for row in self._last_node_rows:
            if row.get("name") == node_name:
                row["speed"] = val
        for iid in self.tree.get_children():
            vals = list(self.tree.item(iid, "values"))
            if vals and str(vals[0]) == node_name:
                vals[3] = self._fmt(val)
                self.tree.item(iid, values=tuple(vals))
                break

    def on_switch_node(self) -> None:
        if self._busy:
            return
        selected_name = self._current_selected_node()
        if not selected_name:
            messagebox.showwarning("提示", "请先在上方列表点击或下拉选择一个节点", parent=self)
            return
        self._busy_ui(True)
        self._log(f"[{_stamp()}] 用户点击：切换节点 -> {selected_name}")

        def done(res: dict) -> None:
            self._busy_ui(False)
            active = str(res.get("node") or selected_name)
            self._active_node_name = active
            self.active_node_var.set(active)
            for key in ("ip", "geo", "timezone", "tun", "dns_leak", "exit_purity"):
                if key in self.status_vars and res.get(key) is not None:
                    self.status_vars[key].set(self._fmt(res.get(key)))
            self._apply_measured_speed(active, res.get("speed_mbps"))
            real_region = self._format_real_region(res)
            if real_region:
                self._node_regions[active] = real_region
                for iid in self.tree.get_children():
                    vals = list(self.tree.item(iid, "values"))
                    if vals and str(vals[0]) == active:
                        vals[1] = real_region
                        self.tree.item(iid, values=tuple(vals))
                        break
            self._update_active_flags()
            lines = [f"节点：{active}"]
            if res.get("ip") is not None:
                lines.append(f"出口 IP：{self._fmt(res.get('ip'))}")
            if res.get("geo") is not None:
                lines.append(f"归属地：{self._fmt(res.get('geo'))}")
            if res.get("speed_mbps") is not None:
                lines.append(f"下载速度：{float(res['speed_mbps']):.1f} Mbps")
            note = str(res.get("note") or "")
            if note:
                lines.append("")
                lines.append(note)
            messagebox.showinfo("节点切换完成", "\n".join(lines), parent=self)

        self._async(lambda: self.backend.switch_node(selected_name), done)

    def on_speed_test(self) -> None:
        if self._busy:
            return
        target = self._active_node_name or self._current_selected_node()
        self._busy_ui(True)
        self._log(f"[{_stamp()}] 用户点击：测当前节点速度（{target or '当前出口'}）")

        def done(res: dict) -> None:
            self._busy_ui(False)
            if res.get("ok") and res.get("speed_mbps") is not None:
                self._apply_measured_speed(str(res.get("node") or target), float(res["speed_mbps"]))
                messagebox.showinfo("测速完成", str(res.get("note") or "测速完成"), parent=self)
            else:
                messagebox.showwarning("测速未取得结果", str(res.get("note") or "测速失败"), parent=self)

        self._async(lambda: self.backend.measure_speed(target), done)

    @staticmethod
    def _format_real_region(info: dict[str, Any]) -> str:
        geo = str(info.get("geo") or "").strip()
        cc = str(info.get("country_code") or "").strip().upper()
        if geo and geo not in ("未知", "查询失败"):
            compact = geo.replace("United States", "US").replace("United Kingdom", "UK")
            return compact
        return cc

    def _update_purity_cell(self, done_cnt: int, total: int, item: dict[str, Any]) -> None:
        name = str(item.get("name") or "")
        if name:
            self._node_purity[name] = item
            real_region = self._format_real_region(item) if item.get("ok") else ""
            if real_region:
                self._node_regions[name] = real_region
            for iid in self.tree.get_children():
                vals = list(self.tree.item(iid, "values"))
                if vals and str(vals[0]) == name:
                    if real_region:
                        vals[1] = real_region
                    vals[4] = str(item.get("label") or "—")
                    self.tree.item(iid, values=tuple(vals))
                    break
        self.active_node_var.set(f"扫描中 {done_cnt}/{total}...")

    def on_purity_scan(self) -> None:
        if self._busy:
            return
        self._busy_ui(True)
        self._log(f"[{_stamp()}] 用户点击：扫描最干净节点（遍历所有美国节点测真实出口 IP 纯净度，扫完自动恢复原节点）")
        self.active_node_var.set("准备扫描...")

        def progress(done_cnt: int, total: int, item: dict[str, Any]) -> None:
            snap = dict(item)
            self._queue.put(lambda: self._update_purity_cell(done_cnt, total, snap))

        def done(results: list[dict[str, Any]]) -> None:
            self._busy_ui(False)
            self.active_node_var.set(self._active_node_name or "未手动切换")
            for item in results:
                if item.get("name"):
                    iname = str(item["name"])
                    self._node_purity[iname] = item
                    if item.get("ok"):
                        real_region = self._format_real_region(item)
                        if real_region:
                            self._node_regions[iname] = real_region
            best = next((r for r in results if r.get("ok") and int(r.get("score", -1)) >= 0), None)
            self._cleanest_node_name = str(best["name"]) if best else ""
            if self._last_node_rows:
                ordered = sorted(
                    self._last_node_rows,
                    key=lambda r: (
                        -int(self._node_purity.get(r["name"], {}).get("score", -2)),
                        not bool(r.get("ok")),
                    ),
                )
                if self._cleanest_node_name:
                    self.selected_node_var.set(self._cleanest_node_name)
                self._render_nodes(ordered)
            lines = []
            for idx, r in enumerate(results[:15], 1):
                ip = r.get("ip") or "—"
                geo = r.get("geo") or "—"
                isp = r.get("isp") or ""
                ab = r.get("abuser_score")
                ab_text = f"  abuser={ab}" if ab is not None else ""
                lines.append(f"{idx}. [{r.get('label', '—')}] {r.get('name', '?')}  |  {ip} ({geo}) {isp}{ab_text}")
            if len(results) > 15:
                lines.append(f"… 共 {len(results)} 个节点，完整结果已填入上方表格「纯净度」列并按得分降序排列。")
            self._show_report(
                "节点纯净度扫描结果",
                {
                    "ok": bool(best),
                    "total": len(results),
                    "cleanest": best["name"] if best else "",
                    "cleanest_label": best.get("label", "") if best else "",
                    "top_nodes": lines,
                    "all_results": results,
                },
            )

        self._async(lambda: self.backend.scan_purity(progress), done)

    def on_sync_timezone(self) -> None:
        if self._busy or not self._confirm_admin("时区跟随节点真实位置"):
            return
        self._busy_ui(True)

        def done(res: dict) -> None:
            self._busy_ui(False)
            try:
                st = self.backend.status()
                for key, var in self.status_vars.items():
                    var.set(self._fmt(st.get(key)))
            except Exception:
                pass
            messagebox.showinfo("时区同步完成", res.get("note", "已同步"), parent=self)

        self._async(self.backend.sync_timezone, done)

    def on_restore(self) -> None:
        if self._busy or not self._confirm_admin("恢复"):
            return
        self._busy_ui(True)
        self._log(f"[{_stamp()}] 用户点击：恢复（已确认）")

        def done(rep: Any) -> None:
            self._busy_ui(False)
            note = _attr(rep, "note", "")
            self._log(f"[{_stamp()}] 恢复结果：{note}")
            messagebox.showinfo("恢复完成", f"已回到操作前状态（以引擎报告为准）。\n\n{note}", parent=self)
            self._safe_refresh()

        self._async(self.backend.restore, done)

    # -- v0.4 家庭版一键隔离/恢复 ------------------------------------------
    def _refresh_home_status(self) -> None:
        report = self.backend.home_status()
        label = str(report.get("phase_label") or report.get("phase") or "UNKNOWN")
        if report.get("recovery_required"):
            label += " · 需恢复/确认"
        self.home_status_var.set(label)

    def _run_home(self, title: str, fn: Callable[[], dict]) -> None:
        if self._busy:
            return
        self._busy_ui(True)
        self.home_status_var.set("回滚中…" if "恢复" in title else "隔离中…")
        self._log(f"[{_stamp()}] 用户点击：{title}（已确认）")

        def done(report: dict) -> None:
            self._busy_ui(False)
            self._refresh_home_status()
            self._show_report(title, report)

        self._async(fn, done)

    def on_home_engage(self) -> None:
        if self._busy or not self.tree.get_children():
            self._log(f"[{_stamp()}] 没有可用节点，家庭版一键隔离未启动")
            return
        if not self._confirm_v03(
            "家庭版一键隔离",
            "先执行核心九步，再做 Sandboxie 预检与独立沙箱编排；失败会整体回滚。真机验收前仍未交付。",
        ):
            return
        self._run_home("家庭版一键隔离", self.backend.home_engage)

    def on_home_disengage(self) -> None:
        if not self._confirm_v03(
            "家庭版一键恢复",
            "将依次尝试本事务沙箱终止、内容删除和核心恢复；UNKNOWN 会保留恢复点。",
        ):
            return
        self._run_home("家庭版一键恢复", self.backend.home_disengage)

    # -- v0.3 按钮回调与报告展示 -------------------------------------------
    def _show_report(self, title: str, report: dict) -> None:
        """完整报告显示在可滚动窗口；ok=False 同时明确弹错。"""
        window = tk.Toplevel(self)
        window.title(title)
        window.geometry("820x560")
        window.transient(self)
        ok = bool(report.get("ok"))
        header = "操作完成（以报告为准）" if ok else "操作失败"
        if title == "统一诊断" and ok:
            header = "诊断采集完成（不代表真机验收通过）"
        elif title.startswith("家庭版") and ok:
            header = "编排阶段完成（真机矩阵未验收，仍未交付）"
        elif title == "v0.3 一键自测" and ok:
            header = "离线自测通过"
        ttk.Label(window, text=header, foreground="#0a7d28" if ok else "#b42318",
                  font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=10, pady=(10, 4))
        frame = ttk.Frame(window, padding=(10, 0, 10, 10))
        frame.pack(fill="both", expand=True)
        text = tk.Text(frame, wrap="word", width=100, height=28)
        text.pack(fill="both", expand=True, side="left")
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=text.yview)
        text.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        payload = dict(report)
        raw_output = payload.pop("output", "")
        rendered = json.dumps(payload, ensure_ascii=False, indent=2, default=str)
        if raw_output:
            rendered += "\n\n原始输出：\n" + str(raw_output)
        text.insert("1.0", rendered)
        text.configure(state="disabled")
        if not ok:
            errors = report.get("errors") or report.get("collection_errors") or []
            detail = "；".join(str(item) for item in errors) or "详见完整报告"
            if report.get("operator_hint"):
                detail += "\n\n" + str(report["operator_hint"])
            messagebox.showerror(title, detail, parent=window)

    def _run_v03(self, title: str, fn: Callable[[], dict]) -> None:
        if self._busy:
            return
        self._busy_ui(True)
        self._log(f"[{_stamp()}] 用户点击：{title}")

        def done(report: dict) -> None:
            self._busy_ui(False)
            self._show_report(title, report)

        self._async(fn, done)

    def _confirm_v03(self, action: str, detail: str) -> bool:
        if self._busy:
            return False
        if self.backend.mode == "real":
            msg = (f"“{action}”需要管理员权限。{detail}\n"
                   "请确认已以管理员身份运行，并了解恢复入口与报告口径。\n\n确定继续吗？")
        else:
            msg = f"当前为 {self.backend.mode} 模式，“{action}”不会改动真实系统或档案。\n确定继续演练吗？"
        return messagebox.askokcancel("权限确认", msg, parent=self)

    def on_doctor(self) -> None:
        self._run_v03("统一诊断", self.backend.doctor)

    def on_selftest_v03(self) -> None:
        self._run_v03("v0.3 一键自测", self.backend.selftest_v03)

    def on_profile_apply(self) -> None:
        browser = self.browser_var.get()
        if not self._confirm_v03("创建/启用独立浏览器档案", "只操作本模块 UsEnv-US 档案，不启动浏览器。"):
            return
        self._run_v03("创建/启用独立浏览器档案", lambda: self.backend.profile_apply(browser))

    def on_profile_restore(self) -> None:
        browser = self.browser_var.get()
        if not self._confirm_v03("停用独立浏览器档案", "档案将改名停用，不删除任何浏览数据。"):
            return
        self._run_v03("停用独立浏览器档案", lambda: self.backend.profile_restore(browser))

    def on_profile_launch(self) -> None:
        browser = self.browser_var.get()
        self._run_v03("启动隔离浏览器", lambda: self.backend.profile_launch(browser))

    def on_time_apply(self) -> None:
        timezone_name = self.timezone_var.get()
        ntp_server = self.ntp_var.get().strip()
        if not self._confirm_v03("应用美国时区/NTP", f"将应用 {timezone_name} 和 NTP {ntp_server}，并保存原值供恢复。"):
            return
        self._run_v03("应用美国时区/NTP", lambda: self.backend.time_apply(timezone_name, ntp_server))

    def on_time_restore(self) -> None:
        if not self._confirm_v03("恢复时间配置", "将按已保存状态恢复原时区、NTP 和 W32Time 服务状态。"):
            return
        self._run_v03("恢复时间配置", self.backend.time_restore)


def autotz_selftest() -> int:
    """GAP-3 专项：三项门禁 + 一项独立同步快照，全程内存 dry-run。"""
    from . import apply as apply_mod
    from . import dns as dns_core
    from . import time_sync

    previous_dry = os.environ.get("USENV_DRY_RUN")
    old_collect = apply_mod.collect_status
    old_sync = apply_mod.sync_timezone_to_exit
    old_apply_backend = apply_mod._DRY_BACKEND
    old_dns_backend = dns_core._DRY_BACKEND
    old_time_backend = time_sync._DRY_BACKEND
    os.environ["USENV_DRY_RUN"] = "1"
    apply_mod._DRY_BACKEND = None
    dns_core._DRY_BACKEND = None
    time_sync._DRY_BACKEND = None
    sync_calls: list[dict] = []
    try:
        status = apply_mod.Status(
            ip="198.51.100.10", geo="DRY-RUN", timezone="China Standard Time",
            dns_leak=None, tun=None, dry_run=True, exit_timezone="America/New_York",
        )
        apply_mod.collect_status = lambda *args, **kwargs: status

        def counted_sync() -> dict:
            result = old_sync()
            sync_calls.append(result)
            return result

        apply_mod.sync_timezone_to_exit = counted_sync
        backend = types.SimpleNamespace(mode="real", apply_mod=apply_mod)
        app = types.SimpleNamespace(
            _quitting=False, _busy=False, backend=backend, _last_auto_ip="",
            auto_tz_var=types.SimpleNamespace(get=lambda: True),
            _queue=queue.Queue(), status_vars={}, _log=lambda text: None,
        )
        app._auto_tz_allowed = lambda: App._auto_tz_allowed(app)
        app._on_auto_tz_synced = lambda result: None

        assert not apply_mod.isolation_active()
        assert App._auto_tz_check(app) is False and not sync_calls
        print("[1/4] OK 未隔离：不读取状态、不调用同步，缺失门禁失败关闭")

        node = apply_mod.Node("DRY-RUN-US", "dry-run.invalid", 443, "ss", "US", "America/New_York")
        applied = apply_mod.apply(node)
        assert applied.ok and apply_mod.isolation_active()
        assert App._auto_tz_check(app) is True and len(sync_calls) == 1
        assert sync_calls[-1]["dry_run"] and time_sync.has_active_state()
        assert App._auto_tz_check(app) is False and len(sync_calls) == 1
        print("[2/4] OK 隔离成功：IP 变化且时区不同才触发；同一 IP 不重复触发")

        time_backend = time_sync._DRY_BACKEND
        assert time_backend is not None
        assert time_backend.current["timezone_id"] == "Eastern Standard Time"
        assert time_backend.snapshot_data["original"]["timezone_id"] == "China Standard Time"
        assert time_backend.snapshot_data["target_ntp_server"] == ""
        counted_sync()  # 第二次同步不得覆盖最早恢复点。
        assert time_backend.snapshot_data["original"]["timezone_id"] == "China Standard Time"
        print("[3/4] OK 独立同步快照：仅改内存时区、不改 NTP，重复同步保留最早原值")

        restored = apply_mod.restore()
        assert restored.ok and restored.steps[0] == "restore_time"
        assert not apply_mod.isolation_active() and not time_sync.has_active_state()
        assert time_backend.current["timezone_id"] == "China Standard Time"
        app._last_auto_ip = ""  # 排除“同 IP 不触发”的干扰，证明是门禁阻断。
        assert App._auto_tz_check(app) is False and len(sync_calls) == 2

        reapplied = apply_mod.apply(node)
        assert reapplied.ok and apply_mod.isolation_active()
        apply_mod.clear_isolation_active()
        assert not apply_mod.isolation_active() and apply_mod._DRY_BACKEND.snapshot_data
        assert App._auto_tz_check(app) is False and len(sync_calls) == 2
        assert apply_mod.restore().ok
        print("[4/4] OK restore 后不再触发；退出清标志但保留恢复点，仍可完整恢复")
        print("=== 后台时区门禁专项自测通过 4/4（纯内存 dry-run；零真实时区/网络修改）===")
        return 0
    finally:
        try:
            has_apply = apply_mod._DRY_BACKEND is not None and bool(apply_mod._DRY_BACKEND.snapshot_data)
            if has_apply or time_sync.has_active_state():
                apply_mod.restore()
        except Exception:
            pass
        apply_mod.collect_status = old_collect
        apply_mod.sync_timezone_to_exit = old_sync
        apply_mod._DRY_BACKEND = old_apply_backend
        dns_core._DRY_BACKEND = old_dns_backend
        time_sync._DRY_BACKEND = old_time_backend
        if previous_dry is None:
            os.environ.pop("USENV_DRY_RUN", None)
        else:
            os.environ["USENV_DRY_RUN"] = previous_dry


def main() -> int:
    if "--selftest-autotz-guard" in sys.argv:
        return autotz_selftest()
    if "--selftest-home-deploy" in sys.argv:
        return home_deploy_selftest()
    if "--selftest-v03-gui" in sys.argv:
        return v03_selftest()
    if "--selftest" in sys.argv:
        return selftest()
    if tk is None:
        print("Tkinter 不可用，无法启动图形界面；可运行 --selftest 验证后端流程。", file=sys.stderr)
        return 2
    from .tray import try_focus_existing
    if try_focus_existing():
        return 0
    backend = Backend()
    app = App(backend)
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
