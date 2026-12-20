#!/usr/bin/env python3
"""65 项矩阵三次迁移重放：新增来宾校验夹具，锁定历史文件不改。"""
from pathlib import Path
import hashlib
import importlib.util
import os
import platform
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "results" / "evidence"
BASE = EVIDENCE / "2026-12-20-doubao-home-isolation-orchestration-test.py"
MATRIX = EVIDENCE / "2026-12-20-doubao-home-isolation-fault-injection-matrix.py"
IDENTITY_REPLAY = EVIDENCE / "2026-12-20-doubao-home-identity-wiring-matrix-replay.py"
CLEANUP_REPLAY = EVIDENCE / "2026-12-20-doubao-home-cleanup-readback-matrix-replay.py"

SPEC = importlib.util.spec_from_file_location("cleanup_replay_locked", CLEANUP_REPLAY)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("CLEANUP_REPLAY_LOAD_FAILED")
prior = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(prior)

GUEST_OLD = '''    def launch(self, *, spec, tools):
        self.log.append("launch")
        if self.fail == "launch":
            raise RuntimeError("injected launch failure")
        return {"steps": ["browser_launch", "browser_pid_readback"], "pids": [4321]}

    def cleanup(self, *, spec, tools):
'''

GUEST_NEW = '''    def launch(self, *, spec, tools):
        self.log.append("launch")
        if self.fail == "launch":
            raise RuntimeError("injected launch failure")
        return {"steps": ["browser_launch", "browser_pid_readback"], "pids": [4321]}

    def verify_guest_network(self, *, spec, tools, host_exit_ip):
        self.log.append("verify_guest")
        return {
            "ok": True, "source": "dry_run_synthetic", "host_source": "dry_run_synthetic",
            "checks": {name: True for name in home._GUEST_CHECK_NAMES},
            "steps": ["dry_guest_network_verified"], "errors": [], "unknowns": [],
        }

    def cleanup(self, *, spec, tools):
'''

ORDER_OLD = '''            check(engaged["ok"] and engaged["phase"] == "isolated" and not engaged["delivered"],
                  "核心→预检→配置→启动成功后才进入已隔离")
            check(log == ["core_apply", "preflight", "configure", "launch"],
                  "engage 严格按核心/预检/沙箱顺序执行")
'''
ORDER_NEW = '''            check(engaged["ok"] and engaged["phase"] == "isolated" and not engaged["delivered"],
                  "核心→预检→配置→启动→来宾校验成功后才进入已隔离")
            check(log == ["core_apply", "preflight", "configure", "launch", "verify_guest"],
                  "engage 严格按核心/预检/沙箱/来宾校验顺序执行")
'''


def sha(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")).hexdigest()


def write_temp(name, content):
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="\n", dir=EVIDENCE,
        prefix=".guest-exit-" + name + "-", suffix=".py", delete=False,
    ) as handle:
        handle.write(content)
        return Path(handle.name)


def main():
    locked = (BASE, MATRIX, IDENTITY_REPLAY, CLEANUP_REPLAY)
    original_hashes = {path: sha(path) for path in locked}
    base_source = BASE.read_text(encoding="utf-8")
    matrix_source = MATRIX.read_text(encoding="utf-8")
    replacements = (
        ("LAUNCH", prior.LAUNCH_OLD, prior.LAUNCH_NEW),
        ("CLEANUP", prior.CLEANUP_OLD, prior.CLEANUP_NEW),
        ("GUEST", GUEST_OLD, GUEST_NEW),
        ("ORDER", ORDER_OLD, ORDER_NEW),
    )
    migrated_base = base_source
    for label, old, new in replacements:
        if migrated_base.count(old) != 1:
            raise RuntimeError("HISTORICAL_" + label + "_FIXTURE_NOT_UNIQUE")
        migrated_base = migrated_base.replace(old, new, 1)
    if matrix_source.count(BASE.name) != 1:
        raise RuntimeError("HISTORICAL_MATRIX_BASE_REFERENCE_NOT_UNIQUE")
    temporary = []
    try:
        base_temp = write_temp("base", migrated_base)
        temporary.append(base_temp)
        migrated_matrix = matrix_source.replace(BASE.name, base_temp.name, 1)
        matrix_temp = write_temp("matrix", migrated_matrix)
        temporary.append(matrix_temp)
        print("MIGRATION_SCOPE=历史FakeLifecycle增加来宾五类合成通过夹具；成功顺序增加verify_guest；第38/39项沿用清理双回读；第40项沿用三要素身份；其余断言逐字不变")
        print(f"ACTUAL_REPLAY_PLATFORM={platform.system()}")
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
        print(f"THIRD_MIGRATED_MATRIX_REPLAY={'PASS' if ok else 'FAIL'} · rc={proc.returncode}")
        print(f"LOCKED_HISTORICAL_FILES_UNCHANGED={'PASS' if unchanged else 'FAIL'}")
        print("OFFLINE_BOUNDARY=三次临时迁移脚本执行后删除；原矩阵、原46项和前两轮迁移驱动不修改；零真实网络/代理/系统/Sandboxie调用")
        return 0 if ok else 1
    finally:
        for path in temporary:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    raise SystemExit(main())
