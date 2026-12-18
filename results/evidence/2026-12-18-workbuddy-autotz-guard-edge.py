#!/usr/bin/env python3
"""WorkBuddy 独立边界探针：autotz-guard 隔离门禁与独立同步快照（GAP-3 复核）。

全程零真实系统修改：
- R 组：真实代码路径分支（os.name=='nt' 且未强制 dry），但 USENV_STATE_DIR 指向
  一次性临时目录，仅调用只读门禁/清理函数，不触发任何 apply/restore 系统动作。
- D 组：USENV_DRY_RUN=1 内存模型边界。
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "us-env"))

results: list[tuple[str, bool, str]] = []


def record(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))


def run_real_group() -> None:
    """R 组：真实分支门禁读写（临时 USENV_STATE_DIR，无 USENV_DRY_RUN）。"""
    from us_env import apply as apply_mod

    tmp = Path(tempfile.mkdtemp(prefix="usenv-gate-probe-"))
    old_dir = os.environ.get("USENV_STATE_DIR")
    old_dry = os.environ.get("USENV_DRY_RUN")
    os.environ["USENV_STATE_DIR"] = str(tmp)
    os.environ.pop("USENV_DRY_RUN", None)
    try:
        state_path = tmp / "apply-state.json"

        # R1 缺失状态文件 → 失败关闭
        record("R1 isolation_active 缺失文件=False", apply_mod.isolation_active() is False)

        # R2 损坏 JSON → 失败关闭
        state_path.write_text("{not-json", encoding="utf-8")
        record("R2 isolation_active 损坏JSON=False", apply_mod.isolation_active() is False)

        # R3 字符串 "true" → 失败关闭（严格 is True）
        state_path.write_text(json.dumps({"isolation_active": "true", "config_path": "x"}), encoding="utf-8")
        record('R3 isolation_active "true"(str)=False', apply_mod.isolation_active() is False)

        # R4 True → 允许
        state_path.write_text(json.dumps({"isolation_active": True, "config_path": "x", "original_dns": ["1.1.1.1"]}), encoding="utf-8")
        record("R4 isolation_active True=True", apply_mod.isolation_active() is True)

        # R5 清理：保留恢复点字段，仅置 False
        apply_mod.clear_isolation_active()
        after = json.loads(state_path.read_text(encoding="utf-8"))
        record("R5 clear 保留恢复点仅清标志",
               after.get("isolation_active") is False and after.get("original_dns") == ["1.1.1.1"])

        # R6 清理后门禁关闭
        record("R6 clear 后 isolation_active=False", apply_mod.isolation_active() is False)

        # R7 损坏 JSON 时清理抛错（quit_app 会兜住并保留文件）
        state_path.write_text("{bad", encoding="utf-8")
        raised = False
        try:
            apply_mod.clear_isolation_active()
        except Exception:
            raised = True
        record("R7 clear 损坏JSON抛异常(quit_app兜底)", raised and state_path.read_text(encoding="utf-8") == "{bad")

        # R8 状态是数组（非 dict）→ isolation_active 失败关闭
        state_path.write_text("[1,2]", encoding="utf-8")
        record("R8 isolation_active 状态非dict=False", apply_mod.isolation_active() is False)
    finally:
        if old_dir is None:
            os.environ.pop("USENV_STATE_DIR", None)
        else:
            os.environ["USENV_STATE_DIR"] = old_dir
        if old_dry is None:
            os.environ.pop("USENV_DRY_RUN", None)
        else:
            os.environ["USENV_DRY_RUN"] = old_dry
        shutil.rmtree(tmp, ignore_errors=True)


def run_dry_group() -> None:
    """D 组：dry-run 内存模型边界。"""
    os.environ["USENV_DRY_RUN"] = "1"
    from us_env import apply as apply_mod
    from us_env import dns as dns_core
    from us_env import time_sync

    old = (apply_mod._DRY_BACKEND, dns_core._DRY_BACKEND, time_sync._DRY_BACKEND)
    apply_mod._DRY_BACKEND = None
    dns_core._DRY_BACKEND = None
    time_sync._DRY_BACKEND = None
    try:
        # D1 apply_timezone_only 非法时区（控制字符）→ 拒绝且不留状态
        rep = time_sync.apply_timezone_only("Eastern\x01Standard")
        record("D1 非法时区(控制字符)拒绝且无状态",
               not rep.ok and "TIMEZONE_UNSUPPORTED" in rep.errors and not time_sync.has_active_state())

        # D2 apply_timezone_only 非法时区（非 Windows 映射）→ 拒绝
        rep = time_sync.apply_timezone_only("Mars/Olympus")
        record("D2 无映射时区拒绝", not rep.ok and "TIMEZONE_UNSUPPORTED" in rep.errors)

        # D3 既有快照损坏 → 失败关闭且不改内存时区
        node = apply_mod.Node("DRY-US", "dry.invalid", 443, "ss", "US", "America/New_York")
        applied = apply_mod.apply(node)
        assert applied.ok, "前置 apply 失败"
        tb = time_sync._DRY_BACKEND
        tb.snapshot_data["original"] = {"bad": 1}
        rep = time_sync.apply_timezone_only("America/New_York", windows_id="Eastern Standard Time")
        record("D3 既有快照损坏失败关闭",
               not rep.ok and "TIME_STATE_INVALID" in rep.errors
               and tb.current["timezone_id"] != "Eastern Standard Time")
        # 还原干净前置：重建 dry 后端
        from us_env.time_sync import DryTimeBackend  # type: ignore[attr-defined]
        time_sync._DRY_BACKEND = DryTimeBackend()

        # D4 独立同步成功 → 回读一致 + 快照 NTP 空
        rep = time_sync.apply_timezone_only("America/New_York", windows_id="Eastern Standard Time")
        tb = time_sync._DRY_BACKEND
        record("D4 独立同步成功且回读一致",
               rep.ok and tb.current["timezone_id"] == "Eastern Standard Time"
               and tb.snapshot_data["target_ntp_server"] == "")

        # D5 只有独立时区状态、无 apply 状态时 restore 可单独恢复
        apply_mod._DRY_BACKEND = None
        rep = apply_mod.restore()
        record("D5 仅独立时区快照单独恢复",
               rep.ok and rep.steps == ["restore_time"] and not time_sync.has_active_state())

        # D6 无任何状态时 restore 明确报错
        raised = False
        try:
            apply_mod.restore()
        except apply_mod.ApplyError as exc:
            raised = "没有" in str(exc) or "dry-run" in str(exc)
        record("D6 无状态 restore 报 ApplyError", raised)

        # D7 gui 门禁 gate 抛异常 → allowed=False（失败关闭）
        from us_env import gui as gui_mod

        def boom() -> bool:
            raise RuntimeError("gate boom")

        backend = type("B", (), {})()
        backend.mode = "real"
        backend.apply_mod = apply_mod
        apply_mod.isolation_active = boom
        app = type("A", (), {})()
        app._quitting = False
        app._busy = False
        app.backend = backend
        app.auto_tz_var = type("V", (), {"get": staticmethod(lambda: True)})()
        try:
            record("D7 gate抛异常时allowed=False", gui_mod.App._auto_tz_allowed(app) is False)
        finally:
            # 恢复真实函数（reload 前先还原绑定）
            import importlib
            importlib.reload(apply_mod)
    finally:
        apply_mod._DRY_BACKEND, dns_core._DRY_BACKEND, time_sync._DRY_BACKEND = old
        os.environ.pop("USENV_DRY_RUN", None)


def main() -> int:
    run_real_group()
    run_dry_group()
    failed = [n for n, ok, _ in results if not ok]
    print("=" * 64)
    print(f"EDGE_SUMMARY PASS {len(results) - len(failed)}/{len(results)} FAIL {len(failed)}")
    if failed:
        print("FAILED_CASES=" + ",".join(failed))
        return 1
    print("BOUNDARY=临时USENV_STATE_DIR/USENV_DRY_RUN=1；零真实时区/DNS/网络修改")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
