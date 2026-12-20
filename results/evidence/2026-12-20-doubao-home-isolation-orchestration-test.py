#!/usr/bin/env python3
"""home_isolation 外层事务离线故障注入；零真实系统、浏览器、节点或 DNS 修改。"""
from __future__ import annotations

import copy
import hashlib
import inspect
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import uuid

ROOT = Path(__file__).resolve().parents[2]
USENV = ROOT / "us-env"
sys.path.insert(0, str(USENV))

from us_env import apply as apply_engine  # noqa: E402
from us_env import diagnostics  # noqa: E402
from us_env import dns as dns_core  # noqa: E402
from us_env import gui  # noqa: E402
from us_env import home_isolation as home  # noqa: E402
from us_env import sandboxie_backend as sb  # noqa: E402
from us_env.nodes import ConfigSource, Node  # noqa: E402

NODE = Node("DRY-US", "dry-run.invalid", 443, "ss", "US", "America/New_York")
TOOLS = {
    "start_exe": r"C:\Program Files\Sandboxie-Plus\Start.exe",
    "sbieini_exe": r"C:\Program Files\Sandboxie-Plus\SbieIni.exe",
}
PASSED = 0


def check(condition: bool, label: str) -> None:
    global PASSED
    if not condition:
        raise AssertionError(label)
    PASSED += 1
    print(f"[{PASSED:02d}] PASS {label}")


def reset() -> None:
    apply_engine._DRY_BACKEND = apply_engine.DryRunBackend()
    dns_core._DRY_BACKEND = dns_core.DryRunBackend()
    home._LAST_REPORT = {}


def good_preflight(log: list[str] | None = None):
    def run(inspector, *, deployment_record=None):
        if log is not None:
            log.append("preflight")
        return {
            "ok": True, "dry_run": True, "errors": [],
            "browser": "chrome",
            "browser_path": r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            **TOOLS,
        }
    return run


class FakeLifecycle:
    def __init__(self, log: list[str], *, fail: str = "", cleanups: list[dict] | None = None):
        self.log = log
        self.fail = fail
        self.cleanups = list(cleanups or [])
        self.specs = []

    def configure(self, *, spec, tools):
        self.specs.append(spec)
        self.log.append("configure")
        if self.fail == "configure":
            raise RuntimeError("injected configure failure")
        return {"steps": ["sandbox_configure", "sandbox_config_readback"]}

    def launch(self, *, spec, tools):
        self.log.append("launch")
        if self.fail == "launch":
            raise RuntimeError("injected launch failure")
        return {"steps": ["browser_launch", "browser_pid_readback"], "pids": [4321]}

    def cleanup(self, *, spec, tools):
        self.log.extend(["terminate", "delete"])
        if self.cleanups:
            return copy.deepcopy(self.cleanups.pop(0))
        return {"steps": ["sandbox_terminate", "sandbox_terminate_readback",
                          "sandbox_delete_contents", "sandbox_delete_readback"],
                "errors": [], "unknowns": []}


def lf_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")).hexdigest()


def protected_hashes() -> dict[str, str]:
    files = [USENV / "us_env" / "apply.py", USENV / "us_env" / "sandboxie_backend.py"]
    files.extend(sorted(USENV.glob("DESIGN_V0*.md")))
    files.extend(sorted(path for path in (ROOT / "agent-hub").rglob("*") if path.is_file()))
    return {str(path.relative_to(ROOT)): lf_sha(path) for path in files}


def main() -> int:
    protected_before = protected_hashes()
    original_run = subprocess.run
    original_apply = apply_engine.apply
    original_restore = apply_engine.restore
    with tempfile.TemporaryDirectory(prefix="usenv-home-isolation-test-") as temp:
        state_dir = Path(temp) / "must-not-exist" / "state"
        os.environ["USENV_STATE_DIR"] = str(state_dir)
        os.environ["USENV_DRY_RUN"] = "1"
        # subprocess 模块由各模块共享；此处全局封死外部命令，fake _run 不经过它。
        subprocess.run = lambda *a, **k: (_ for _ in ()).throw(AssertionError("REAL_SUBPROCESS_FORBIDDEN"))
        try:
            reset()
            initial = home.status()
            check(initial["phase"] == "not_delivered" and initial["delivered"] is False,
                  "初始只读状态为未交付")
            check(str(inspect.signature(home.status)) == "() -> dict[str, typing.Any]" or
                  list(inspect.signature(home.status).parameters) == [],
                  "status() 公共无参签名稳定")
            check(list(inspect.signature(home.engage).parameters)[0] == "node" and
                  list(inspect.signature(home.disengage).parameters) == ["lifecycle"],
                  "engage(node)/disengage() 入口及依赖注入签名稳定")
            check(not state_dir.exists(), "只读 status 不创建状态目录")

            # 六态 schema 均有稳定中文标签；合成状态仅用于状态机测试。
            for phase, label in (("not_delivered", "未交付"), ("engaging", "隔离中"),
                                 ("isolated", "已隔离"), ("rolling_back", "回滚中"),
                                 ("failed", "失败"), ("unknown", "UNKNOWN")):
                reset()
                apply_engine._DRY_BACKEND.snapshot_data = {
                    "state_version": 1, "config_path": "dry-run",
                    "home_isolation": {"transaction_id": str(uuid.uuid4()), "phase": phase,
                                       "spec": {}, "errors": [], "unknowns": [], "steps": []},
                }
                observed = home.status()
                check(observed["phase"] == phase and observed["phase_label"] == label,
                      f"状态机覆盖 {phase}/{label}")

            # 成功链与统一恢复顺序。
            reset()
            log: list[str] = []
            def logged_apply(node):
                log.append("core_apply")
                return original_apply(node)
            def logged_restore():
                log.append("core_restore")
                return original_restore()
            apply_engine.apply = logged_apply
            apply_engine.restore = logged_restore
            life = FakeLifecycle(log)
            engaged = home.engage(NODE, preflight_fn=good_preflight(log), lifecycle=life)
            check(engaged["ok"] and engaged["phase"] == "isolated" and not engaged["delivered"],
                  "核心→预检→配置→启动成功后才进入已隔离")
            check(log == ["core_apply", "preflight", "configure", "launch"],
                  "engage 严格按核心/预检/沙箱顺序执行")
            first_tid = engaged["transaction_id"]
            uuid.UUID(first_tid)
            spec = life.specs[0]
            check(spec.box_name.startswith("UsEnv_") and spec.transaction_id == first_tid,
                  "事务 UUID 与 UsEnv_ 沙箱命名空间绑定")
            check(spec.closed_file_paths and spec.closed_key_paths,
                  "默认个人目录 ClosedFilePath/ClosedKeyPath 已接线")
            state = home._load_state()
            check(state["state_version"] == 1 and "config_path" in state and
                  state["home_isolation"]["transaction_id"] == first_tid and state["isolation_active"] is True,
                  "复用核心 apply-state schema，不另建状态文件")
            isolated_status = home.status()
            check(isolated_status["active"] and isolated_status["recovery_point"],
                  "已隔离状态带活动标记与恢复点")
            restored = home.disengage(lifecycle=life)
            check(restored["phase"] == "not_delivered" and restored["core_restored"] and
                  not restored["recovery_required"],
                  "成功恢复后回到未交付且无待恢复点")
            check(log[-3:] == ["terminate", "delete", "core_restore"] and not home._load_state(),
                  "沙箱 terminate→delete→核心恢复且状态清理")

            # 第二个事务必须重新生成 UUID，不复用首个沙箱。
            reset()
            log2: list[str] = []
            life2 = FakeLifecycle(log2)
            second = home.engage(NODE, preflight_fn=good_preflight(log2), lifecycle=life2)
            check(second["transaction_id"] != first_tid and life2.specs[0].box_name != spec.box_name,
                  "第二次 engage 使用全新 UUID/独立沙箱")
            home.disengage(lifecycle=life2)
            apply_engine.apply = original_apply
            apply_engine.restore = original_restore

            # 默认 dry-run 预检必须失败关闭，不能退化为无沙箱成功。
            reset()
            default_failed = home.engage(NODE)
            check(not default_failed["ok"] and "SANDBOX_PREFLIGHT_FAILED" in default_failed["errors"],
                  "默认 dry-run 预检失败关闭")
            check(default_failed["core_restored"] and not default_failed["recovery_required"] and
                  not home._load_state(),
                  "预检失败整体回滚核心，不留下活动状态")

            # 预检失败绝不调用生命周期。
            reset()
            log = []
            life = FakeLifecycle(log)
            def bad_preflight(inspector, *, deployment_record=None):
                log.append("preflight")
                return {"ok": False, "dry_run": True, "errors": ["LICENSE_UNKNOWN"]}
            failed = home.engage(NODE, preflight_fn=bad_preflight, lifecycle=life)
            check("LICENSE_UNKNOWN" in failed["errors"] and failed["core_restored"],
                  "许可未知进入整体回滚并保留错误码")
            check("configure" not in log and "launch" not in log and not home._load_state(),
                  "预检失败未配置/启动沙箱")

            # 配置和启动失败都必须逆序清理。
            for stage in ("configure", "launch"):
                reset()
                log = []
                life = FakeLifecycle(log, fail=stage)
                failed = home.engage(NODE, preflight_fn=good_preflight(log), lifecycle=life)
                check(not failed["ok"] and failed["core_restored"] and
                      log[-2:] == ["terminate", "delete"] and "core_restore" in failed["steps"],
                      f"{stage} 失败仍 terminate/delete/核心恢复")
                check(failed["phase"] == "failed" and not failed["recovery_required"] and
                      not home._load_state(),
                      f"{stage} 失败在完整回滚后不留恢复点")

            # terminate 失败不得跳过 delete 和核心恢复，且保留可重试状态。
            reset()
            log = []
            life = FakeLifecycle(log, cleanups=[{
                "steps": ["sandbox_delete_contents"],
                "errors": ["SANDBOX_TERMINATE_FAILED"], "unknowns": [],
            }])
            home.engage(NODE, preflight_fn=good_preflight(log), lifecycle=life)
            partial = home.disengage(lifecycle=life)
            check(partial["phase"] == "failed" and partial["recovery_required"] and
                  "SANDBOX_TERMINATE_FAILED" in partial["errors"],
                  "terminate 失败明确失败并保留恢复点")
            check(log[-1] == "delete" and "core_restore" in partial["steps"] and
                  home._load_state()["home_isolation"]["core_restored"] is True,
                  "terminate 失败仍继续 delete 和核心恢复")

            # delete 失败同样不得跳过核心恢复。
            reset()
            log = []
            life = FakeLifecycle(log, cleanups=[{
                "steps": ["sandbox_terminate"], "errors": ["SANDBOX_DELETE_FAILED"],
                "unknowns": ["SANDBOX_CONTENT_DELETE_UNCONFIRMED"],
            }])
            home.engage(NODE, preflight_fn=good_preflight(log), lifecycle=life)
            delete_failed = home.disengage(lifecycle=life)
            check(delete_failed["phase"] == "unknown" and delete_failed["core_restored"] and
                  delete_failed["recovery_point"] and "core_restore" in delete_failed["steps"],
                  "delete 失败/未知仍恢复核心并保留 UNKNOWN")

            # UNKNOWN 重试不得重复核心 restore，也不能提前显示完全恢复。
            reset()
            log = []
            restore_calls = [0]
            def counting_restore():
                restore_calls[0] += 1
                return original_restore()
            apply_engine.restore = counting_restore
            life = FakeLifecycle(log, cleanups=[
                {"steps": ["sandbox_terminate", "sandbox_delete_contents"],
                 "errors": [], "unknowns": ["SANDBOX_CONTENT_DELETE_UNCONFIRMED"]},
                {"steps": ["sandbox_terminate", "sandbox_delete_contents", "sandbox_delete_readback"],
                 "errors": [], "unknowns": []},
            ])
            home.engage(NODE, preflight_fn=good_preflight(log), lifecycle=life)
            unknown = home.disengage(lifecycle=life)
            check(unknown["phase"] == "unknown" and unknown["phase_label"] == "UNKNOWN" and
                  unknown["recovery_required"],
                  "异步删除未确认保持 UNKNOWN，不显示已完全恢复")
            retry = home.disengage(lifecycle=life)
            check(retry["phase"] == "not_delivered" and restore_calls[0] == 1 and not home._load_state(),
                  "UNKNOWN 重试只补沙箱清理，不重复核心 restore")
            apply_engine.restore = original_restore

            # 核心恢复自身失败时也保留原始恢复点；沙箱清理已经执行。
            reset()
            log = []
            life = FakeLifecycle(log)
            home.engage(NODE, preflight_fn=good_preflight(log), lifecycle=life)
            def broken_restore():
                raise RuntimeError("injected core restore failure")
            apply_engine.restore = broken_restore
            core_failed = home.disengage(lifecycle=life)
            check(core_failed["phase"] == "failed" and core_failed["recovery_point"] and
                  not core_failed["core_restored"] and home._load_state(),
                  "核心恢复失败保留原核心快照与事务恢复点")
            apply_engine.restore = original_restore
            core_retry = home.disengage(lifecycle=life)
            check(core_retry["phase"] == "not_delivered" and not home._load_state(),
                  "核心恢复故障解除后可重试并最终清理")

            # 状态损坏/非本模块核心状态均失败关闭，不盲目接管。
            reset()
            apply_engine._DRY_BACKEND.snapshot_data = "broken"  # type: ignore[assignment]
            corrupt = home.status()
            check(corrupt["phase"] == "unknown" and corrupt["recovery_required"],
                  "损坏状态读作 UNKNOWN，而非 clean")
            reset()
            apply_engine._DRY_BACKEND.snapshot_data = {"state_version": 1, "config_path": "dry-run"}
            legacy = home.disengage()
            check(legacy["phase"] == "unknown" and home._load_state(),
                  "非家庭版核心状态不被盲目清除")
            before_legacy_engage = copy.deepcopy(home._load_state())
            legacy_engage = home.engage(NODE)
            check("ACTIVE_OR_LEGACY_STATE_REQUIRES_RESTORE" in legacy_engage["errors"] and
                  home._load_state() == before_legacy_engage,
                  "engage 发现历史核心状态时不代替原入口恢复")

            # 默认真实执行器只通过计划函数；注入 _run 验证 terminate/listpids/delete 顺序。
            reset()
            spec = sb.make_transaction_spec(
                str(uuid.uuid4()), "chrome", r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                r"C:\Users\Dry\AppData\Local\UsEnv\BrowserUserData",
                r"C:\Users\Dry\AppData\Local", r"C:\Users\Dry",
            )
            real_life = home.SandboxieLifecycle()
            commands: list[list[str]] = []
            def fake_run(command):
                commands.append(command)
                return "0" if "/listpids" in command else ""
            real_life._run = fake_run  # type: ignore[method-assign]
            cleanup = real_life.cleanup(spec=spec, tools=TOOLS)
            check(["/terminate" in cmd for cmd in commands] == [True, False, False] and
                  "/listpids" in commands[1] and "delete_sandbox" in commands[2],
                  "默认清理执行器依次 terminate/listpids/delete_sandbox")
            check("SANDBOX_CONTENT_DELETE_UNCONFIRMED" in cleanup["unknowns"],
                  "delete rc=0 不冒充异步内容删除回读")

            real_life = home.SandboxieLifecycle()
            commands = []
            def fake_launch_run(command):
                commands.append(command)
                return "1\n4321" if "/listpids" in command else ""
            real_life._run = fake_launch_run  # type: ignore[method-assign]
            launched = real_life.launch(spec=spec, tools=TOOLS)
            check(launched["pids"] == [4321] and any("/listpids" in cmd for cmd in commands),
                  "默认启动执行器要求沙箱 PID 回读后才返回")

            # GUI Backend 与 diagnostics 接线；不启动 Tk，不读取真实订阅。
            reset()
            backend = gui.Backend(mode="dry-run")
            gui_report = backend.home_engage()
            check(gui_report["phase"] == "failed" and not gui_report["delivered"] and
                  callable(gui.App.on_home_engage) and callable(gui.App.on_home_disengage),
                  "GUI 一键入口接线且 dry-run 预检失败关闭")
            gui_status = backend.home_status()
            check(gui_status["phase"] == "failed" and not gui_status["recovery_required"],
                  "GUI 只读状态与外层事务一致")

            reset()
            source = ConfigSource(path=Path("dry-run.yaml"), kind="dry-run")
            doctor = diagnostics.doctor(
                sandbox_report={"ok": False, "dry_run": True, "errors": ["DRY_RUN"]},
                source_loader=lambda: [source], node_loader=lambda _: [NODE],
            )
            check(doctor["home_isolation"]["phase"] == "not_delivered" and
                  doctor["home_isolation"]["delivered"] is False,
                  "doctor/collect 纳入家庭版只读未交付摘要")
            check(inspect.signature(diagnostics.collect) == inspect.signature(diagnostics.doctor),
                  "diagnostics 公共 collect/doctor 签名不变")

            check(not state_dir.exists(), "全矩阵 dry-run 零状态目录/文件写入")
            check(protected_hashes() == protected_before,
                  "apply/Sandboxie/设计文档/agent-hub 哈希全程不变")
        finally:
            apply_engine.apply = original_apply
            apply_engine.restore = original_restore
            subprocess.run = original_run

    print(f"SUMMARY={PASSED}/{PASSED} PASS")
    print("SCOPE=离线编排/故障注入/内存 dry-run；非 Windows、Sandboxie、浏览器、节点、出口 IP/DNS 真机证据")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
