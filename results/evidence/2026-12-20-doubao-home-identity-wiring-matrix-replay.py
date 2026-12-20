#!/usr/bin/env python3
"""65 项矩阵迁移重放：历史证据不改，仅临时替换第 40 项 PID-only 启动夹具。"""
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

OLD = '''            real_life = home.SandboxieLifecycle()
            commands = []
            def fake_launch_run(command):
                commands.append(command)
                return "1\\n4321" if "/listpids" in command else ""
            real_life._run = fake_launch_run  # type: ignore[method-assign]
            launched = real_life.launch(spec=spec, tools=TOOLS)
'''

NEW = '''            class LaunchIdentityInspector:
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


def sha(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")).hexdigest()


def write_temp(name, content):
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="\n", dir=EVIDENCE,
        prefix=".identity-wiring-" + name + "-", suffix=".py", delete=False,
    ) as handle:
        handle.write(content)
        return Path(handle.name)


def main():
    original_hashes = {BASE: sha(BASE), MATRIX: sha(MATRIX)}
    base_source = BASE.read_text(encoding="utf-8")
    matrix_source = MATRIX.read_text(encoding="utf-8")
    if base_source.count(OLD) != 1:
        raise RuntimeError("HISTORICAL_LAUNCH_FIXTURE_NOT_UNIQUE")
    migrated_base = base_source.replace(OLD, NEW, 1)
    if matrix_source.count(BASE.name) != 1:
        raise RuntimeError("HISTORICAL_MATRIX_BASE_REFERENCE_NOT_UNIQUE")
    temporary = []
    try:
        base_temp = write_temp("base", migrated_base)
        temporary.append(base_temp)
        migrated_matrix = matrix_source.replace(BASE.name, base_temp.name, 1)
        matrix_temp = write_temp("matrix", migrated_matrix)
        temporary.append(matrix_temp)
        print("MIGRATION_SCOPE=仅历史第40项：0→1 PID序列 + 两次合成三要素QueryResult；其余断言逐字不变")
        print(f"LOCKED_BASE_LF_SHA256={original_hashes[BASE]}")
        print(f"LOCKED_MATRIX_LF_SHA256={original_hashes[MATRIX]}")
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
        print("OFFLINE_BOUNDARY=临时迁移脚本执行后删除；原矩阵与原46项脚本不修改；零真实系统/进程/Sandboxie调用")
        return 0 if ok else 1
    finally:
        for path in temporary:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    raise SystemExit(main())
