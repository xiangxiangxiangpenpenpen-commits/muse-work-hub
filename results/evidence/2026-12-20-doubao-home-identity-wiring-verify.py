#!/usr/bin/env python3
"""home-identity-wiring 只读交付核验：源码、行为、证据摘要和保护哈希。"""
from pathlib import Path
import hashlib
import inspect
import os
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "us-env"))
from us_env import home_isolation as home  # noqa: E402
from us_env import sandboxie_backend as s  # noqa: E402

EVIDENCE = ROOT / "results" / "evidence"
results = []


def check(name, condition):
    results.append((name, bool(condition)))
    print(f"CHECK {name}={'PASS' if condition else 'FAIL'}")


def lf_sha(relative):
    data = (ROOT / relative).read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    return hashlib.sha256(data).hexdigest()


def text(name):
    return (EVIDENCE / name).read_text(encoding="utf-8")


def main():
    launch = inspect.getsource(home.SandboxieLifecycle.launch)
    check("STRICT_PARAMETERS_WIRED", "expected_identities=expected_identities" in launch
          and "observed_identities=observed_identities" in launch)
    check("NONE_NONE_PID_FALLBACK_BLOCKED", "False if expected_identities is None and observed_identities is None" in launch)
    check("PRELAUNCH_BASELINE_BEFORE_BROWSER", launch.index("_, before_pids = self._pid_snapshot")
          < launch.index("self._run(sb.browser_launch_command"))
    check("TWO_IDENTITY_OBSERVATIONS", launch.count("self._identity_snapshot(pids)") == 2)
    check("OLD_PID_ONLY_CALL_REMOVED", "if not pids or not sb.process_identity_confirmed" not in launch)
    check("P10_NAIVE_WMI_UNKNOWN", s._process_start_time("20261220100000.900000") is None
          and s._process_start_time("20261220100000") is None)
    check("P1_P9_TIME_COMPAT", s._process_start_time("20261220043000.900000-330") is not None
          and s._process_start_time("1700000000.0") == 1700000000.0)
    check("FIXED_COMMAND_AND_PID_FAIL_CLOSED", s.process_identity_command([4321])[-1] == "4321"
          and s.parse_process_identities("bad-json") is None)
    check("PARTIAL_RECORD_PRESERVED_FOR_UNKNOWN",
          s.parse_process_identities('[{"ProcessId":100}]') == {100: {"image_path": None, "start_time": None}})
    check("SELFTEST_10_OF_10", "WIRING_SUMMARY=10/10 PASS · failures=0" in text("2026-12-20-doubao-home-identity-wiring-selftest.txt"))
    check("EDGE_10_OF_10", "WIRING_EDGE_SUMMARY=10/10 PASS · failures=0" in text("2026-12-20-doubao-home-identity-wiring-edge.txt"))
    matrix = text("2026-12-20-doubao-home-identity-wiring-matrix.txt")
    check("MIGRATED_MATRIX_65_OF_65", "MATRIX_SUMMARY=65/65 PASS" in matrix
          and "MIGRATED_MATRIX_REPLAY=PASS · rc=0" in matrix)
    check("LOCKED_MATRIX_UNCHANGED_DURING_REPLAY", "LOCKED_HISTORICAL_FILES_UNCHANGED=PASS" in matrix)
    regressions = text("2026-12-20-doubao-home-identity-wiring-regressions.txt")
    check("REGRESSIONS_10_OF_10", "REGRESSION_SUMMARY PASS 10/10 FAIL 0" in regressions)
    check("SANDBOXIE_90_OF_90", "SUMMARY=90/90 PASS · failures=0" in regressions)
    protected = {
        "us-env/us_env/apply.py": "45d0298020578c11b7af12ca9e3ac5b6ec2f927b124547c941b57f38e01913c6",
        "us-env/us_env/gui.py": "4e086233d562d034b38a3accb5c712611818022491ec8106f1e41c11aadc728b",
        "us-env/us_env/diagnostics.py": "05370746b0c4b947d63ec3c85bfae0b320c99703f061ae70ec688aa0d29d8dd6",
        "us-env/DESIGN_V04_HOME_ISOLATION.md": "9be4a1801cb9f9850bb0e11859436eca46e6ee979f4742144637fd05a7df5ca6",
    }
    check("PROTECTED_FILES_LF_HASH", all(lf_sha(path) == digest for path, digest in protected.items()))
    locked = {
        "results/evidence/2026-12-20-workbuddy-home-proc-identity-edge.py": "d6ebbd462aeaba37a2c0cafdecc9a0ad8c680f20bb7faac547e6cbba8328b5ca",
        "results/evidence/2026-12-20-doubao-home-isolation-orchestration-test.py": "0cbed354a13836d138886208a21eaf64f24f32ad6a0ffb0477432940c8d4d82e",
        "results/evidence/2026-12-20-doubao-home-isolation-fault-injection-matrix.py": "5c08e81a999b4861203525f443b34a938decbfaa78be4435ebb132698453c424",
    }
    check("HISTORICAL_EVIDENCE_LF_HASH", all(lf_sha(path) == digest for path, digest in locked.items()))
    checklist = (ROOT / "us-env" / "REAL_MACHINE_CHECKLIST_HOME.md").read_text(encoding="utf-8")
    check("CHECKLIST_WIRING_STATUS_CURRENT", "代码补证与外层接线已实现、待真机复核" in checklist
          and "不再回退旧四参数 PID-only 判定" in checklist)
    check("MIGRATION_SCOPE_AUDITABLE", "仅历史第40项" in matrix
          and "0cbed354a13836d138886208a21eaf64f24f32ad6a0ffb0477432940c8d4d82e" in matrix)
    check("OFFLINE_OUTPUT_BOUNDARY", "REAL_COMMAND_FORBIDDEN" in text("2026-12-20-doubao-home-identity-wiring-selftest.py")
          and "未执行 PowerShell、真实进程、Sandboxie 或系统修改" in text("2026-12-20-doubao-home-identity-wiring-selftest.txt"))

    passed = sum(value for _, value in results)
    print(f"VERIFY_SUMMARY={passed}/{len(results)} PASS · failures={len(results)-passed}")
    print("REAL_MACHINE_EXECUTED=False")
    print("REAL_PROCESS_QUERY_EXECUTED=False")
    print("WINDOWS_NATIVE_REPLAY=" + ("EXECUTED_ON_CURRENT_NT" if os.name == "nt" else "PENDING"))
    print("DELIVERED=False")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
