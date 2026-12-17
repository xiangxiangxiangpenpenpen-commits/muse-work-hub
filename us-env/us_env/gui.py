"""一键美国环境 v0.1 —— Tkinter 图形界面（只用标准库）。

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

import importlib
import os
import queue
import sys
import threading
from dataclasses import dataclass, field
from datetime import datetime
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
    def refresh(self) -> list[dict]:
        """返回可显示的节点行：name/region/latency/speed/best/ok。"""
        rows: list[dict] = []
        if self.mode in ("real", "dry-run") and self.nodes_mod and self.health_mod:
            try:
                sources = self.nodes_mod.discover_configs()
                nodes: list[Any] = []
                for src in sources:
                    nodes.extend(self.nodes_mod.load_nodes(src) or [])
                results = self.health_mod.rank(nodes) or []
                best_node = self.health_mod.best(nodes)
                best_name = _attr(best_node, "name") if best_node is not None else None
                for r in results:
                    n = _attr(r, "node")
                    rows.append({
                        "name": _attr(n, "name", "?"),
                        "region": _attr(n, "region", "US"),
                        "latency": _attr(r, "latency_ms"),
                        "speed": _attr(r, "speed_mbps"),
                        "best": _attr(n, "name") == best_name,
                        "ok": bool(_attr(r, "ok", False)),
                    })
                self._log(f"[{_stamp()}] 重新检测完成：{len(rows)} 个美国节点（真实引擎）")
                return rows
            except Exception as exc:
                self._log(f"[{_stamp()}] 真实检测失败：{exc}；本次不显示编造数据")
                raise RuntimeError(f"检测失败：{exc}") from exc

        # DEMO：假数据，字段值一眼可辨
        for n in _DEMO_NODES:
            rows.append({
                "name": n.name,
                "region": n.region,
                "latency": _DEMO_LATENCY[n.name],
                "speed": _DEMO_SPEED[n.name],
                "best": n.name == _DEMO_NODES[0].name,
                "ok": True,
            })
        self._log(f"[{_stamp()}] 重新检测完成：{len(rows)} 个演示节点（DEMO，非真实节点）")
        return rows

    def best_node(self) -> Any:
        if self.mode in ("real", "dry-run") and self.nodes_mod and self.health_mod:
            sources = self.nodes_mod.discover_configs()
            nodes: list[Any] = []
            for src in sources:
                nodes.extend(self.nodes_mod.load_nodes(src) or [])
            node = self.health_mod.best(nodes)
            if node is None:
                raise RuntimeError("没有可用节点，请检查本机 VPN 配置或指认配置文件")
            return node
        return _DEMO_NODES[0]

    # -- 应用 / 恢复 / 状态 ------------------------------------------------
    def apply(self) -> _DemoReport:
        node = self.best_node()
        name = _attr(node, "name", "?")
        if self.mode == "demo":
            note = "演示模式：未修改系统（时区/TUN/DNS/防火墙均未动）"
            self._log(f"[{_stamp()}] [演示] 一键美国 -> {name}；{note}")
            return _DemoReport(node, "DEMO（未检测）", "DEMO", "DEMO", False, False, note)
        if self.mode == "dry-run":
            note = "演练模式：仅探测，未执行任何系统改动"
            self._log(f"[{_stamp()}] [演练] 一键美国 -> {name}；{note}")
            return _DemoReport(node, "—（未执行）", "—", "—", False, False, note)
        try:
            report = self.apply_mod.apply(node)
            self._log(f"[{_stamp()}] 一键美国已执行 -> {name}（结果以引擎报告为准）")
            return report
        except Exception as exc:
            self._log(f"[{_stamp()}] 一键美国失败：{exc}")
            raise RuntimeError(f"一键美国失败：{exc}") from exc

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
                    "note": note,
                }
            except Exception as exc:
                self._log(f"[{_stamp()}] 状态探测失败：{exc}")
                raise RuntimeError(f"状态探测失败：{exc}") from exc
        return {
            "ip": "DEMO（未检测）", "geo": "DEMO", "timezone": "DEMO",
            "tun": "DEMO", "dns_leak": "DEMO", "note": "演示数据，非真实状态",
        }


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
        self.title("一键美国环境 v0.1")
        self.geometry("780x560")
        self._queue: queue.Queue[Callable[[], None]] = queue.Queue()
        self._log_lines: list[str] = []
        self._busy = False
        self._build()
        self.backend._log = self._log
        self.after(80, self._poll)
        # 启动时拉一次状态，但真实 apply 需用户确认，不自动执行
        self._safe_refresh(initial=True)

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
        ttk.Label(top, text="  操作需管理员权限；会改时区/TUN/DNS/防火墙，操作前会二次确认",
                  foreground="#8a5a00").pack(side="left")

        # 节点列表
        mid = ttk.Frame(self, padding=(8, 0))
        mid.pack(fill="both", expand=True)
        cols = ("name", "region", "latency", "speed", "flag")
        self.tree = ttk.Treeview(mid, columns=cols, show="headings", height=8)
        for key, text, width in [
            ("name", "节点", 220), ("region", "地区", 90),
            ("latency", "延迟(ms)", 90), ("speed", "速度(Mbps)", 100), ("flag", "标记", 90),
        ]:
            self.tree.heading(key, text=text)
            self.tree.column(key, width=width, anchor="w")
        self.tree.pack(fill="both", expand=True, side="left")
        sb = ttk.Scrollbar(mid, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")

        # 按钮区
        btns = ttk.Frame(self, padding=8)
        btns.pack(fill="x")
        self.btn_apply = tk.Button(btns, text="一键美国", bg="#1f6feb", fg="white",
                                   font=("Segoe UI", 13, "bold"), width=16,
                                   command=self.on_apply)
        self.btn_apply.pack(side="left", padx=(0, 8))
        self.btn_restore = ttk.Button(btns, text="恢复", command=self.on_restore)
        self.btn_restore.pack(side="left", padx=(0, 8))
        self.btn_refresh = ttk.Button(btns, text="重新检测", command=self.on_refresh)
        self.btn_refresh.pack(side="left")

        # 状态面板
        stf = ttk.LabelFrame(self, text="当前状态", padding=8)
        stf.pack(fill="x", padx=8)
        self.status_vars: dict[str, tk.StringVar] = {}
        for i, (key, label) in enumerate([
            ("ip", "出口 IP"), ("geo", "归属地"), ("timezone", "时区"),
            ("tun", "TUN"), ("dns_leak", "DNS 泄漏"),
        ]):
            ttk.Label(stf, text=label + "：").grid(row=i // 3 * 2, column=(i % 3) * 2, sticky="e")
            var = tk.StringVar(value="—")
            ttk.Label(stf, textvariable=var, width=20).grid(
                row=i // 3 * 2, column=(i % 3) * 2 + 1, sticky="w")
            self.status_vars[key] = var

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
        self._busy = busy

    def _async(self, fn: Callable[[], Any], done: Callable[[Any], None]) -> None:
        def worker() -> None:
            try:
                result = fn()
                self._queue.put(lambda: done(result))
            except Exception as exc:
                self._queue.put(lambda: self._on_error(str(exc)))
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

    def _safe_refresh(self, initial: bool = False) -> None:
        if self._busy:
            return
        self._busy_ui(True)
        if not initial:
            self._log(f"[{_stamp()}] 用户点击：重新检测")

        def done(rows: list[dict]) -> None:
            self.tree.delete(*self.tree.get_children())
            for r in rows:
                iid = self.tree.insert("", "end", values=(
                    r["name"], r["region"], self._fmt(r["latency"]),
                    self._fmt(r["speed"]), "★ 最优" if r["best"] else ("可用" if r["ok"] else "不可用"),
                ))
                if r["best"]:
                    self.tree.item(iid, tags=("best",))
            self.tree.tag_configure("best", foreground="#0a7d28")
            # 顺带刷新只读状态
            try:
                st = self.backend.status()
                for key, var in self.status_vars.items():
                    var.set(self._fmt(st.get(key)))
            except Exception:
                pass  # 状态失败已记日志，不阻断节点列表
            self._busy_ui(False)
            if not initial:
                messagebox.showinfo("检测完成", f"检测到 {len(rows)} 个节点，详见列表与日志。", parent=self)

        self._async(self.backend.refresh, done)

    def on_refresh(self) -> None:
        self._safe_refresh()

    def on_apply(self) -> None:
        if self._busy or not self._confirm_admin("一键美国"):
            return
        if not self.tree.get_children():
            self._log(f"[{_stamp()}] 没有可用节点：未发现美国节点，请确认 Clash Verge 已安装且订阅里有美国节点")
            return
        self._busy_ui(True)
        self._log(f"[{_stamp()}] 用户点击：一键美国（已确认）")

        def done(rep: Any) -> None:
            self._busy_ui(False)
            for key, var in self.status_vars.items():
                var.set(self._fmt(_attr(rep, key)))
            note = _attr(rep, "note", "")
            self._log(f"[{_stamp()}] 一键美国结果：{_attr(rep, 'ip')} / {_attr(rep, 'geo')} / "
                      f"{_attr(rep, 'timezone')}")
            messagebox.showinfo(
                "一键美国完成",
                f"出口 IP：{_attr(rep, 'ip')}\n归属地：{_attr(rep, 'geo')}\n"
                f"时区：{_attr(rep, 'timezone')}\nTUN：{_attr(rep, 'tun')}\n"
                f"DNS 泄漏：{_attr(rep, 'dns_leak')}\n\n{note}",
                parent=self,
            )

        self._async(self.backend.apply, done)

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


def main() -> int:
    if "--selftest" in sys.argv:
        return selftest()
    if tk is None:
        print("Tkinter 不可用，无法启动图形界面；可运行 --selftest 验证后端流程。", file=sys.stderr)
        return 2
    backend = Backend()
    app = App(backend)
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
