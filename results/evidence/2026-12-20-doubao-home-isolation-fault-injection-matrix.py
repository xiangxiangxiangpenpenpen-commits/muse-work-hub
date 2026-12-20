#!/usr/bin/env python3
"""家庭版一键隔离可重放离线故障矩阵。

先实际执行上一任务 46 项，再执行本任务新增返工、事务所有权、敏感信息、
跨平台安全断言与回滚门禁场景。Windows/Linux 均使用 Path 与显式 UTF-8；
不依赖平台隐式换行，不执行真实 Sandboxie、节点、DNS 或系统修改。
"""
from __future__ import annotations

import importlib.util
import inspect
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import uuid

BASE_PATH = Path(__file__).resolve().with_name(
    "2026-12-20-doubao-home-isolation-orchestration-test.py"
)
SPEC = importlib.util.spec_from_file_location("home_isolation_base_46", BASE_PATH)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("BASE_MATRIX_LOAD_FAILED")
base = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(base)

SECRET = "SENSITIVE_CANARY_DO_NOT_PERSIST_7F3A"
PASSWORD = "SENSITIVE_CANARY_PASSWORD_91BC"
SUBSCRIPTION = "https://user:pass@dry-run.invalid/subscription?credential=SENSITIVE_CANARY"


def sensitive_node():
    return base.Node(
        "DRY-SENSITIVE", "dry-run.invalid", 443, "ss", "US", "America/New_York",
        raw={"secret": SECRET, "password": PASSWORD, "subscription": SUBSCRIPTION},
    )


def public_text(value) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


def assert_no_canary(value) -> bool:
    text = public_text(value)
    return all(marker not in text for marker in (SECRET, PASSWORD, SUBSCRIPTION))


def make_spec():
    return base.sb.make_transaction_spec(
        str(uuid.uuid4()), "chrome",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Users\Dry\AppData\Local\UsEnv\BrowserUserData",
        r"C:\Users\Dry\AppData\Local", r"C:\Users\Dry",
    )


def additional_matrix(protected_before: dict[str, str]) -> int:
    original_run = subprocess.run
    original_restore = base.apply_engine.restore
    with tempfile.TemporaryDirectory(prefix="usenv-home-fault-matrix-") as temp:
        state_dir = Path(temp) / "状态 空间" / "must-not-exist"
        os.environ["USENV_STATE_DIR"] = str(state_dir)
        os.environ["USENV_DRY_RUN"] = "1"
        subprocess.run = lambda *a, **k: (_ for _ in ()).throw(
            AssertionError("REAL_SUBPROCESS_FORBIDDEN")
        )
        try:
            # 返工 1：按稳定异常类型分类，消息语言与内容不参与判断。
            base.reset()
            def english_apply_error():
                raise base.apply_engine.ApplyError("untranslated core restore failure")
            base.apply_engine.restore = english_apply_error
            typed = base.home._core_restore()
            base.check(
                typed["errors"] == ["CORE_RESTORE_FAILED"]
                and typed["unknowns"] == ["CORE_RESTORE_READBACK_UNKNOWN"],
                "ApplyError 英文消息仍按异常类型判定核心恢复 UNKNOWN",
            )
            def generic_failure():
                raise RuntimeError("generic injected failure")
            base.apply_engine.restore = generic_failure
            generic = base.home._core_restore()
            base.check(
                generic["errors"] == ["CORE_RESTORE_FAILED"] and not generic["unknowns"],
                "普通注入异常保持明确失败且不伪造 UNKNOWN",
            )
            base.apply_engine.restore = original_restore
            restore_source = inspect.getsource(base.home._core_restore)
            base.check(
                '"无法"' not in restore_source and '"状态"' not in restore_source
                and "apply_engine.ApplyError" in restore_source,
                "_core_restore 源码不再匹配中文异常消息",
            )

            # 返工 2：一次 inventory，随后配置写入及三项逐值回读。
            base.reset()
            sandbox_spec = make_spec()
            lifecycle = base.home.SandboxieLifecycle()
            commands: list[list[str]] = []
            expected = {
                "Enabled": ["y"],
                "ClosedFilePath": list(sandbox_spec.closed_file_paths),
                "ClosedKeyPath": list(sandbox_spec.closed_key_paths),
            }
            inventory_command = base.sb.box_inventory_command(base.TOOLS["sbieini_exe"])
            def fake_configure_run(command):
                commands.append(list(command))
                if list(command) == inventory_command:
                    return "GlobalSettings\r\n"
                if len(command) >= 4 and command[1] == "query":
                    return "\r\n".join(expected[command[-1]]) + "\r\n"
                return ""
            lifecycle._run = fake_configure_run
            configured = lifecycle.configure(spec=sandbox_spec, tools=base.TOOLS)
            base.check(
                sum(command == inventory_command for command in commands) == 1,
                "Sandboxie configure 仅执行一次 box inventory",
            )
            base.check(
                configured["steps"] == ["sandbox_configure", "sandbox_config_readback"]
                and len(commands) == 1 + len(base.sb.configuration_plan(
                    sandbox_spec, base.TOOLS["sbieini_exe"])) + 3,
                "配置写入与 Enabled/ClosedFilePath/ClosedKeyPath 回读完整",
            )

            # 事务 ID 中途被篡改：不得继续启动，也不得清理或恢复他人事务。
            class TamperingLifecycle(base.FakeLifecycle):
                def configure(self, *, spec, tools):
                    self.specs.append(spec)
                    self.log.append("configure")
                    state = base.home._load_state()
                    state["home_isolation"]["transaction_id"] = str(uuid.uuid4())
                    base.home._save_state(state)
                    return {"steps": ["sandbox_configure"]}
            base.reset()
            log: list[str] = []
            tamper_life = TamperingLifecycle(log)
            tampered = base.home.engage(
                base.NODE, preflight_fn=base.good_preflight(log), lifecycle=tamper_life,
            )
            tampered_state = base.home._load_state()
            base.check(
                tampered["phase"] == "unknown"
                and "HOME_TRANSACTION_MISMATCH" in tampered["errors"]
                and "HOME_STATE_UNKNOWN" in tampered["unknowns"],
                "engage 中途 transaction_id 篡改触发所有权 UNKNOWN",
            )
            base.check(
                log == ["preflight", "configure"]
                and tampered_state["home_isolation"]["transaction_id"] != tampered["transaction_id"]
                and not tampered["core_restored"]
                and tampered_state["isolation_active"] is False,
                "事务篡改后不启动/不清理/不代替他人恢复核心",
            )

            # home_isolation 中途损坏：保留现场并失败关闭。
            class CorruptingLifecycle(base.FakeLifecycle):
                def configure(self, *, spec, tools):
                    self.log.append("configure")
                    state = base.home._load_state()
                    state["home_isolation"] = "INJECTED_CORRUPT_STATE"
                    base.home._save_state(state)
                    return {"steps": ["sandbox_configure"]}
            base.reset()
            log = []
            corrupt_life = CorruptingLifecycle(log)
            corrupted = base.home.engage(
                base.NODE, preflight_fn=base.good_preflight(log), lifecycle=corrupt_life,
            )
            base.check(
                corrupted["phase"] == "unknown"
                and "HOME_ISOLATION_STATE_MISSING" in corrupted["errors"]
                and "CORE_STATE_OWNERSHIP_UNKNOWN" in corrupted["unknowns"]
                and base.home._load_state()["home_isolation"] == "INJECTED_CORRUPT_STATE"
                and "terminate" not in log and "delete" not in log,
                "engage 中途状态损坏保留现场且不盲目清理",
            )

            # 节点 raw/secret/订阅只存在输入内存，不进入状态、报告或错误。
            base.reset()
            log = []
            sensitive_life = base.FakeLifecycle(log)
            sensitive_ok = base.home.engage(
                sensitive_node(), preflight_fn=base.good_preflight(log), lifecycle=sensitive_life,
            )
            sensitive_state = base.home._load_state()
            base.check(
                sensitive_ok["phase"] == "isolated"
                and assert_no_canary([sensitive_ok, sensitive_state, base.home.status()]),
                "成功链状态/错误/unknowns 不泄露节点 raw/secret/订阅",
            )
            sensitive_restored = base.home.disengage(lifecycle=sensitive_life)
            base.check(
                sensitive_restored["phase"] == "not_delivered"
                and assert_no_canary([sensitive_restored, base.home._LAST_REPORT]),
                "成功恢复报告同样不泄露节点敏感内容",
            )

            class SecretFailureLifecycle(base.FakeLifecycle):
                def launch(self, *, spec, tools):
                    self.log.append("launch")
                    raise RuntimeError("injected " + SECRET + " " + SUBSCRIPTION)
            base.reset()
            log = []
            secret_failure_life = SecretFailureLifecycle(log)
            secret_failure = base.home.engage(
                sensitive_node(), preflight_fn=base.good_preflight(log),
                lifecycle=secret_failure_life,
            )
            base.check(
                secret_failure["phase"] == "failed"
                and assert_no_canary([secret_failure, base.home._load_state()]),
                "沙箱异常消息含敏感串时仅保留稳定错误码",
            )

            # 核心恢复异常也不得把敏感异常文本写进状态或报告。
            base.reset()
            log = []
            sensitive_life = base.FakeLifecycle(log)
            base.home.engage(
                sensitive_node(), preflight_fn=base.good_preflight(log), lifecycle=sensitive_life,
            )
            def secret_restore_error():
                raise base.apply_engine.ApplyError("untranslated " + SECRET + " " + SUBSCRIPTION)
            base.apply_engine.restore = secret_restore_error
            secret_unknown = base.home.disengage(lifecycle=sensitive_life)
            base.check(
                secret_unknown["phase"] == "unknown"
                and "CORE_RESTORE_READBACK_UNKNOWN" in secret_unknown["unknowns"]
                and assert_no_canary([secret_unknown, base.home._load_state()]),
                "核心恢复异常脱敏且恢复点保留 UNKNOWN",
            )
            base.apply_engine.restore = original_restore

            # 回滚完备性：无论完整回滚还是有恢复点，auto-tz 门禁均须关闭。
            base.reset()
            log = []
            preflight_failed = base.home.engage(
                base.NODE,
                preflight_fn=lambda inspector, *, deployment_record=None: {
                    "ok": False, "dry_run": True, "errors": ["INJECTED_PREFLIGHT_FAIL"],
                },
                lifecycle=base.FakeLifecycle(log),
            )
            base.check(
                preflight_failed["core_restored"]
                and not base.apply_engine.isolation_active()
                and not base.home._load_state(),
                "预检失败完整回滚后 isolation_active=False",
            )

            base.reset()
            log = []
            unknown_life = base.FakeLifecycle(log, cleanups=[{
                "steps": ["sandbox_terminate", "sandbox_delete_contents"],
                "errors": [], "unknowns": ["SANDBOX_CONTENT_DELETE_UNCONFIRMED"],
            }])
            base.home.engage(base.NODE, preflight_fn=base.good_preflight(log), lifecycle=unknown_life)
            base.check(
                base.apply_engine.isolation_active() is True,
                "成功隔离时 isolation_active=True 作为对照",
            )
            incomplete = base.home.disengage(lifecycle=unknown_life)
            gate_state = base.home._load_state()
            base.check(
                incomplete["phase"] == "unknown"
                and gate_state["isolation_active"] is False
                and base.apply_engine.isolation_active() is False,
                "回滚不完整保留恢复点时 isolation_active 仍=False",
            )
            app = types.SimpleNamespace(
                _quitting=False, _busy=False,
                backend=types.SimpleNamespace(mode="real", apply_mod=base.apply_engine),
                auto_tz_var=types.SimpleNamespace(get=lambda: True),
            )
            app._auto_tz_allowed = lambda: base.gui.App._auto_tz_allowed(app)
            base.check(
                base.gui.App._auto_tz_allowed(app) is False
                and base.gui.App._auto_tz_check(app) is False,
                "非隔离恢复点状态不会触发后台自动时区同步",
            )

            base.reset()
            log = []
            clean_life = base.FakeLifecycle(log)
            base.home.engage(base.NODE, preflight_fn=base.good_preflight(log), lifecycle=clean_life)
            clean = base.home.disengage(lifecycle=clean_life)
            base.check(
                clean["phase"] == "not_delivered"
                and not base.apply_engine.isolation_active()
                and not base.home._load_state(),
                "正常 disengage 后门禁关闭且无状态残留",
            )

            # 路径含空格/非 ASCII 也可重放；dry-run 全程不得创建状态目录。
            base.check(not state_dir.exists(), "跨平台路径夹具下全程零状态目录/文件写入")
            base.check(
                base.protected_hashes() == protected_before,
                "新增矩阵全程保持 apply/Sandboxie/设计/agent-hub 哈希不变",
            )
        finally:
            base.apply_engine.restore = original_restore
            subprocess.run = original_run
    return 0


def main() -> int:
    protected_before = base.protected_hashes()
    base.PASSED = 0
    if base.main() != 0:
        return 1
    print("BASE_REPLAY=46/46 PASS")
    additional_matrix(protected_before)
    print(f"MATRIX_SUMMARY={base.PASSED}/{base.PASSED} PASS")
    print("LINUX_REPLAY=rc=0（本次实际执行）")
    print("WINDOWS_REPLAY=待 Windows 11 原生 dry-run 复跑；不得以本 Linux 结果代替")
    print("SCOPE=离线故障注入/所有权/脱敏/回滚门禁；零真实系统、浏览器、节点或 DNS 修改")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
