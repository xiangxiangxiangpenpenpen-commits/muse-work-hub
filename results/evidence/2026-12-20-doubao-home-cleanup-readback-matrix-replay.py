#!/usr/bin/env python3
"""65 项矩阵二次迁移重放：历史证据不改，临时迁移清理双回读与启动身份夹具。"""
from pathlib import Path
import hashlib
import os
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "results" / "evidence"
BASE = EVIDENCE / "2026-12-20-doubao-home-isolation-orchestration-test.py"
MATRIX = EVIDENCE / "2026-12-20-doubao-home-isolation-fault-injection-matrix.py"
PRIOR_REPLAY = EVIDENCE / "2026-12-20-doubao-home-identity-wiring-matrix-replay.py"

LAUNCH_OLD = '''            real_life = home.SandboxieLifecycle()
            commands = []
            def fake_launch_run(command):
                commands.append(command)
                return "1\\n4321" if "/listpids" in command else ""
            real_life._run = fake_launch_run  # type: ignore[method-assign]
            launched = real_life.launch(spec=spec, tools=TOOLS)
'''

LAUNCH_NEW = '''            class LaunchIdentityInspector:
                def run(self, command):
                    return sb.QueryResult(stdout=json.dumps([{
                        "ProcessId": 4321,
                        "ExecutablePath": spec.browser_path,
                        "StartTime": "2026-12-20T10:00:00.900000+00:00",
                    }]))

            real_life = home.SandboxieLifecycle(identity_inspector=LaunchIdentityInspector())
            commands = []
            launch_pid_outputs = iter(["0\\n", "1\\n4321\\n", "1\\n4321\\n"])
            def fake_launch_run(command):
                commands.append(command)
                if "/listpids" in command:
                    return next(launch_pid_outputs)
                return ""
            real_life._run = fake_launch_run  # type: ignore[method-assign]
            launched = real_life.launch(spec=spec, tools=TOOLS)
'''

CLEANUP_OLD = '''            # 默认真实执行器只通过计划函数；注入 _run 验证 terminate/listpids/delete 顺序。
            reset()
            spec = sb.make_transaction_spec(
                str(uuid.uuid4()), "chrome", r"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
                r"C:\\Users\\Dry\\AppData\\Local\\UsEnv\\BrowserUserData",
                r"C:\\Users\\Dry\\AppData\\Local", r"C:\\Users\\Dry",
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
'''

CLEANUP_NEW = '''            # 临时迁移历史第38/39项：同一事务内容根与配置节双确认，原文件不改。
            reset()
            spec = sb.make_transaction_spec(
                str(uuid.uuid4()), "chrome", r"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
                r"C:\\Users\\Dry\\AppData\\Local\\UsEnv\\BrowserUserData",
                r"C:\\Users\\Dry\\AppData\\Local", r"C:\\Users\\Dry",
            )
            real_life = home.SandboxieLifecycle()
            commands: list[list[str]] = []
            content_root = r"C:\\Sandbox\\Dry" + "\\\\" + spec.box_name
            inventories = iter(["GlobalSettings\\n" + spec.box_name + "\\n", "GlobalSettings\\n"])
            def fake_run(command):
                commands.append(command)
                if "/listpids" in command:
                    return "0\\n"
                if command == sb.content_root_query_command(spec, TOOLS["sbieini_exe"]):
                    return content_root
                if command == sb.content_root_readback_command(spec, content_root):
                    return json.dumps({"RootPresent": False, "PendingCount": 0})
                if command == sb.box_inventory_command(TOOLS["sbieini_exe"]):
                    return next(inventories)
                return ""
            real_life._run = fake_run  # type: ignore[method-assign]
            cleanup = real_life.cleanup(spec=spec, tools=TOOLS)
            check(["/terminate" in cmd for cmd in commands[:3]] == [True, False, False] and
                  "/listpids" in commands[1] and "delete_sandbox" in commands[2] and
                  "queryex" in commands[3] and commands[4][0] == "powershell.exe" and
                  commands[5][-1] == "*" and commands[6][2:4] == [spec.box_name, "*"] and
                  commands[7][-1] == "*",
                  "默认清理依次 terminate/listpids/delete/内容根回读/配置节移除回读")
            check(not cleanup["errors"] and not cleanup["unknowns"] and
                  "sandbox_delete_readback" in cleanup["steps"] and
                  "sandbox_config_remove_readback" in cleanup["steps"],
                  "内容根为空且配置节移除后才解除删除UNCONFIRMED")
'''


def sha(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")).hexdigest()


def write_temp(name, content):
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="\n", dir=EVIDENCE,
        prefix=".cleanup-readback-" + name + "-", suffix=".py", delete=False,
    ) as handle:
        handle.write(content)
        return Path(handle.name)


def main():
    locked = (BASE, MATRIX, PRIOR_REPLAY)
    original_hashes = {path: sha(path) for path in locked}
    base_source = BASE.read_text(encoding="utf-8")
    matrix_source = MATRIX.read_text(encoding="utf-8")
    for label, old in (("LAUNCH", LAUNCH_OLD), ("CLEANUP", CLEANUP_OLD)):
        if base_source.count(old) != 1:
            raise RuntimeError("HISTORICAL_" + label + "_FIXTURE_NOT_UNIQUE")
    migrated_base = base_source.replace(LAUNCH_OLD, LAUNCH_NEW, 1).replace(CLEANUP_OLD, CLEANUP_NEW, 1)
    if matrix_source.count(BASE.name) != 1:
        raise RuntimeError("HISTORICAL_MATRIX_BASE_REFERENCE_NOT_UNIQUE")
    temporary = []
    try:
        base_temp = write_temp("base", migrated_base)
        temporary.append(base_temp)
        migrated_matrix = matrix_source.replace(BASE.name, base_temp.name, 1)
        matrix_temp = write_temp("matrix", migrated_matrix)
        temporary.append(matrix_temp)
        print("MIGRATION_SCOPE=历史第38/39项迁移为内容根+配置节双确认；第40项沿用三要素身份夹具；其余断言逐字不变")
        for path in locked:
            print(f"LOCKED_{path.name}_LF_SHA256={original_hashes[path]}")
        env = os.environ.copy()
        env.update(USENV_DRY_RUN="1", PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
        proc = subprocess.run(
            [sys.executable, str(matrix_temp)], cwd=ROOT, env=env,
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180, check=False,
        )
        output = (proc.stdout or "") + (proc.stderr or "")
        print(output, end="" if output.endswith("\n") else "\n")
        unchanged = all(sha(path) == digest for path, digest in original_hashes.items())
        ok = proc.returncode == 0 and "MATRIX_SUMMARY=65/65 PASS" in output and unchanged
        print(f"MIGRATED_MATRIX_REPLAY={'PASS' if ok else 'FAIL'} · rc={proc.returncode}")
        print(f"LOCKED_HISTORICAL_FILES_UNCHANGED={'PASS' if unchanged else 'FAIL'}")
        print("OFFLINE_BOUNDARY=临时迁移脚本执行后删除；原矩阵、原46项和上一迁移驱动不修改；零真实系统/进程/Sandboxie调用")
        return 0 if ok else 1
    finally:
        for path in temporary:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    raise SystemExit(main())
