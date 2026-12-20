#!/usr/bin/env python3
"""home-identity-wiring 续编号离线自测 [105]-[114]；禁止真实外部命令。"""
from pathlib import Path
import inspect
import json
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "us-env"))
from us_env import home_isolation as home  # noqa: E402
from us_env import sandboxie_backend as s  # noqa: E402

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
OTHER = r"C:\Windows\System32\notepad.exe"
START = r"C:\Program Files\Sandboxie-Plus\Start.exe"
INI = r"C:\Program Files\Sandboxie-Plus\SbieIni.exe"
TOOLS = {"start_exe": START, "sbieini_exe": INI}
SPEC = s.make_transaction_spec(
    str(uuid.uuid4()), "chrome", CHROME,
    r"C:\Users\Test\AppData\Local\UsEnv\home-isolation\txn\ChromeUserData",
    r"C:\Users\Test\AppData\Local", r"C:\Users\Test",
)
BASE = "2026-12-20T10:00:00.900000+00:00"
results = []


def check(number, name, condition):
    results.append((number, name, bool(condition)))
    print(f"CHECK [{number}/114] {name}={'PASS' if condition else 'FAIL'}")


def rows(path=CHROME, start=BASE, pid=4321, omit_start=False):
    row = {"ProcessId": pid, "ExecutablePath": path, "StartTime": start}
    if omit_start:
        del row["StartTime"]
    return json.dumps([row])


def lifecycle(pid_outputs, identity_outputs=(), inspector_mode="synthetic"):
    pid_iter = iter(pid_outputs)
    identity_iter = iter(identity_outputs)
    identity_commands = []

    class Inspector:
        def run(self, command):
            identity_commands.append(command)
            return s.QueryResult(stdout=next(identity_iter))

    inspector = Inspector() if inspector_mode == "synthetic" else (
        object() if inspector_mode == "missing" else None
    )
    life = home.SandboxieLifecycle(identity_inspector=inspector)

    def fake_run(command):
        if command == s.process_list_command(SPEC, START):
            return next(pid_iter)
        if command == s.browser_launch_command(SPEC, START):
            return ""
        if command and command[0] == "powershell.exe":
            return ""
        raise AssertionError("UNPLANNED_COMMAND")

    life._run = fake_run
    return life, identity_commands


def failure(life):
    try:
        life.launch(spec=SPEC, tools=TOOLS)
    except home.HomeIsolationError as exc:
        return exc
    raise AssertionError("IDENTITY_FAILURE_DID_NOT_CLOSE")


def main():
    original_run = subprocess.run
    subprocess.run = lambda *a, **k: (_ for _ in ()).throw(AssertionError("REAL_COMMAND_FORBIDDEN"))
    try:
        command = s.process_identity_command([4321])
        invalid = []
        for value in ([], [True], [4321, 4321], [[4321]]):
            try:
                s.process_identity_command(value)
            except ValueError:
                invalid.append(True)
        parsed = s.parse_process_identities(rows())
        check(105, "IDENTITY_COMMAND_AND_STRICT_PARSE", command[-1] == "4321" and len(invalid) == 4
              and parsed == {4321: {"image_path": CHROME, "start_time": BASE}}
              and s.parse_process_identities("[]") == {}
              and s.parse_process_identities("not-json") is None)

        life, identity_commands = lifecycle(
            ["1\n4000\n", "2\n4000\n4321\n", "2\n4000\n4321\n"], [rows(), rows()],
        )
        launched = life.launch(spec=SPEC, tools=TOOLS)
        check(106, "PRELAUNCH_BASELINE_AND_STRICT_MATCH", launched["pids"] == [4321]
              and launched["identity_mode"] == "pid_image_start_time"
              and "browser_identity_readback" in launched["steps"]
              and len(identity_commands) == 2
              and all(cmd[-1] == "4321" and "4000" not in cmd[-1] for cmd in identity_commands))

        exc = failure(lifecycle(["0\n", "1\n4321\n", "1\n4321\n"], [rows(), "[]"])[0])
        check(107, "OBSERVED_IDENTITY_MISSING_UNKNOWN", "BROWSER_PROCESS_IDENTITY_UNKNOWN" in exc.unknowns
              and "PROCESS_IDENTITY_OBSERVED_UNKNOWN:4321" in exc.unknowns)

        original_strict = s.process_identity_confirmed
        calls = []
        def forbidden_legacy(*args, **kwargs):
            calls.append((args, kwargs))
            return original_strict(*args, **kwargs)
        s.process_identity_confirmed = forbidden_legacy
        try:
            exc = failure(lifecycle(["0\n", "1\n4321\n", "1\n4321\n"], inspector_mode="missing")[0])
        finally:
            s.process_identity_confirmed = original_strict
        check(108, "MISSING_INTERFACE_NEVER_PID_FALLBACK", not calls
              and "PROCESS_IDENTITY_EXPECTED_UNKNOWN" in exc.unknowns
              and "PROCESS_IDENTITY_OBSERVED_UNKNOWN" in exc.unknowns)

        exc = failure(lifecycle(["0\n", "1\n4321\n", "1\n4321\n"], inspector_mode="default")[0])
        check(109, "EMPTY_BACKEND_IDENTITY_OUTPUT_UNKNOWN", "BROWSER_PROCESS_IDENTITY_UNKNOWN" in exc.unknowns
              and "PROCESS_IDENTITY_EXPECTED_UNKNOWN" in exc.unknowns
              and "PROCESS_IDENTITY_OBSERVED_UNKNOWN" in exc.unknowns)

        exc = failure(lifecycle(["0\n", "1\n4321\n", "1\n4321\n"], [rows(), rows(path=OTHER)])[0])
        check(110, "OBSERVED_IMAGE_MISMATCH_REJECTED", "PROCESS_IMAGE_MISMATCH:4321" in exc.errors
              and "BROWSER_PROCESS_IDENTITY_UNKNOWN" in exc.unknowns)

        cim_naive = "20261220100000.900000"
        check(111, "WMI_P10_STRICT_AND_UNIX_P9_COMPAT", s._process_start_time(cim_naive) is None
              and s._process_start_time("20261220100000") is None
              and s._process_start_time(cim_naive + "Z") is not None
              and s._process_start_time("1700000000.0") == 1700000000.0)

        source = inspect.getsource(home.SandboxieLifecycle.launch)
        check(112, "OLD_PID_ONLY_CALL_SITE_MIGRATED", "expected_identities=expected_identities" in source
              and "observed_identities=observed_identities" in source
              and "None/None 会触发旧 PID-only 分支" in source
              and "if not pids or not sb.process_identity_confirmed" not in source)

        exc = failure(lifecycle(
            ["0\n", "1\n4321\n", "1\n4321\n"], [rows(), rows(omit_start=True)],
        )[0])
        check(113, "PARTIAL_OBSERVATION_TIME_UNKNOWN", "PROCESS_START_TIME_UNKNOWN:4321" in exc.unknowns
              and not exc.errors)

        life, identity_commands = lifecycle(["not-a-pid-list"], [rows(), rows()])
        exc = failure(life)
        check(114, "INVALID_BASELINE_PID_ENUM_FAIL_CLOSED", "PROCESS_PID_ENUM_UNKNOWN" in exc.unknowns
              and not identity_commands)

        passed = sum(item[2] for item in results)
        print(f"WIRING_SUMMARY={passed}/{len(results)} PASS · failures={len(results)-passed}")
        print("OFFLINE_BOUNDARY=合成 PID/QueryResult 注入；未执行 PowerShell、真实进程、Sandboxie 或系统修改")
        return 0 if passed == len(results) else 1
    finally:
        subprocess.run = original_run


if __name__ == "__main__":
    raise SystemExit(main())
