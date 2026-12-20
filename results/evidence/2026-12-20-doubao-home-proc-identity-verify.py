#!/usr/bin/env python3
"""home-proc-identity 交付只读核验；不执行真实进程或 Sandboxie 查询。"""
from pathlib import Path
import hashlib
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "us-env"))
from us_env import sandboxie_backend as s  # noqa: E402

checks = []


def check(name, condition):
    passed = bool(condition)
    checks.append((name, passed))
    print(f"{'PASS' if passed else 'FAIL'} {name}")


def digest(name):
    raw = (ROOT / name).read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    return hashlib.sha256(raw).hexdigest()


source = (ROOT / "us-env/us_env/sandboxie_backend.py").read_text(encoding="utf-8")
compile(source, "sandboxie_backend.py", "exec")
check("MODULE_COMPILES", True)
check("FIXED_TOLERANCE", s.PROCESS_START_TIME_TOLERANCE_SECONDS == 1.0)
new_section = source[source.index("def _process_image"):]
check("NO_REAL_COMMAND_IN_IDENTITY_CODE", "subprocess." not in new_section and "PowerShellInspector" not in new_section)
check("LEGACY_SUBSET_RETAINED", "return set(expected).issubset(actual)" in new_section)

protected = {
    "us-env/us_env/apply.py": "45d0298020578c11b7af12ca9e3ac5b6ec2f927b124547c941b57f38e01913c6",
    "us-env/us_env/home_isolation.py": "367e403524e7713c3fb2edbc7f092a8787ad003567439c5d4ea660cf9cf7af2b",
    "us-env/us_env/gui.py": "4e086233d562d034b38a3accb5c712611818022491ec8106f1e41c11aadc728b",
    "us-env/us_env/diagnostics.py": "05370746b0c4b947d63ec3c85bfae0b320c99703f061ae70ec688aa0d29d8dd6",
    "us-env/DESIGN_V04_HOME_ISOLATION.md": "9be4a1801cb9f9850bb0e11859436eca46e6ee979f4742144637fd05a7df5ca6",
}
for name, expected in protected.items():
    check("PROTECTED " + name, digest(name) == expected)
check("CHECKLIST_SINGLE_STATUS_VERSION", digest("us-env/REAL_MACHINE_CHECKLIST_HOME.md") == "16e49f0f98bf9f87625aed85e2241a9657d69e410c482eacedc39131e0faf403")

selftest = (ROOT / "results/evidence/2026-12-20-doubao-home-proc-identity-selftest.txt").read_text(encoding="utf-8")
matrix = (ROOT / "results/evidence/2026-12-20-doubao-home-proc-identity-matrix.txt").read_text(encoding="utf-8")
regressions = (ROOT / "results/evidence/2026-12-20-doubao-home-proc-identity-regressions.txt").read_text(encoding="utf-8")
check("SELFTEST_14", "EXTENDED_SUMMARY=14/14 PASS · failures=0" in selftest)
check("LEGACY_90", "SUMMARY=90/90 PASS · failures=0" in regressions)
check("MATRIX_65", "MATRIX_SUMMARY=65/65 PASS" in matrix and "SUMMARY=46/46 PASS" in matrix)
check("REGRESSIONS_10", "REGRESSION_SUMMARY PASS 10/10 FAIL 0" in regressions and "FAILED_CASES=" not in regressions)

TID = "12345678-1234-5678-1234-567812345678"
START = r"C:\Program Files\Sandboxie-Plus\Start.exe"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
spec = s.make_transaction_spec(
    transaction_id=TID, browser="chrome", browser_path=CHROME,
    user_data_dir=r"C:\Users\Test\AppData\Local\UsEnv\home-isolation\txn\ChromeUserData",
    local_app_data=r"C:\Users\Test\AppData\Local", user_profile=r"C:\Users\Test",
)
base = {100: {"image_path": CHROME, "start_time": "2026-12-20T10:00:00.900000Z"}}


def report(observed, expected=None):
    return s.process_identity_report(spec, START, "1\n100\n", [100], base if expected is None else expected, observed)


r = report({100: {"image_path": CHROME.lower(), "start_time": "20261220100001.000000+000"}})
check("THREE_FACTOR_AND_TOLERANCE", r["ok"] and r["tolerance_seconds"] == 1.0)
r = report({100: {"image_path": r"C:\Users\Test\chrome.exe", "start_time": "2026-12-20T10:00:00.900000Z"}})
check("PID_REUSE_IMAGE_MISMATCH", not r["ok"] and r["errors"] == ["PROCESS_IMAGE_MISMATCH:100"])
r = report({100: {"image_path": CHROME}})
check("MISSING_START_UNKNOWN", not r["ok"] and r["unknowns"] == ["PROCESS_START_TIME_UNKNOWN:100"])
r = report({100: {"start_time": "2026-12-20T10:00:00.900000Z"}})
check("MISSING_IMAGE_UNKNOWN", not r["ok"] and r["unknowns"] == ["PROCESS_IMAGE_UNKNOWN:100"])
r = report({100: {"image_path": CHROME, "start_time": "2026-12-20T10:00:02.000000Z"}})
check("START_MISMATCH", not r["ok"] and r["errors"] == ["PROCESS_START_TIME_MISMATCH:100"])
check("LEGACY_TRUE_UNCHANGED", s.process_identity_confirmed(spec, START, "2\n100\n200\n", [100, 200]))
check("LEGACY_FALSE_UNCHANGED", not s.process_identity_confirmed(spec, START, "1\n100\n", [100, 200]))
check("STRICT_MISSING_FAIL_CLOSED", not s.process_identity_confirmed(spec, START, "1\n100\n", [100], expected_identities=base))

passed = sum(value for _, value in checks)
print(f"VERIFY_SUMMARY={passed}/{len(checks)} PASS · failures={len(checks)-passed}")
print("REAL_MACHINE_EXECUTED=False")
print("REAL_PROCESS_QUERY_EXECUTED=False")
print("WINDOWS_NATIVE_REPLAY=PENDING")
print("DELIVERED=False")
if passed != len(checks):
    raise SystemExit(1)
