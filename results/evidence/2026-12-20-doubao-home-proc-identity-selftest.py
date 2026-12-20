#!/usr/bin/env python3
"""进程身份三要素离线自测：沿用 Sandboxie spike 的 91–104 续编号。"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "us-env"))
from us_env import sandboxie_backend as s  # noqa: E402

TID = "12345678-1234-5678-1234-567812345678"
LOCAL = r"C:\Users\Test\AppData\Local"
PROFILE = r"C:\Users\Test"
START = r"C:\Program Files\Sandboxie-Plus\Start.exe"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
USER_DATA = r"C:\Users\Test\AppData\Local\UsEnv\home-isolation\txn\ChromeUserData"
BASE_TIME = "2026-12-20T10:00:00.900000+00:00"
SPEC = s.make_transaction_spec(
    transaction_id=TID, browser="chrome", browser_path=CHROME,
    user_data_dir=USER_DATA, local_app_data=LOCAL, user_profile=PROFILE,
)
checks = []


def identity(path=CHROME, start=BASE_TIME):
    return {100: {"image_path": path, "start_time": start}}


def report(expected=None, observed=None, output="1\n100\n"):
    return s.process_identity_report(
        SPEC, START, output, [100],
        identity() if expected is None else expected,
        identity() if observed is None else observed,
    )


def check(number, name, condition):
    checks.append((number, name, bool(condition)))


def forbidden_command(*args, **kwargs):
    raise AssertionError("真实外部命令在离线身份测试中禁止调用")


s.subprocess.run = forbidden_command

r = report(observed=identity(start="20261220100000.900000+000"))
check(91, "THREE_FACTORS_MATCH_AND_REDACTED", r["ok"] and not r["errors"] and not r["unknowns"] and CHROME not in str(r) and BASE_TIME not in str(r))

r = report(observed=identity(path=r"C:\Users\Test\chrome.exe"))
check(92, "PID_REUSED_IMAGE_REJECTED", not r["ok"] and r["errors"] == ["PROCESS_IMAGE_MISMATCH:100"])

r = report(observed=identity(start="2026-12-20T10:00:02.000000+00:00"))
check(93, "START_TIME_BEYOND_TOLERANCE_REJECTED", not r["ok"] and r["errors"] == ["PROCESS_START_TIME_MISMATCH:100"])

r = report(observed=identity(start="20261220100001.000000+000"))
check(94, "START_TIME_WITHIN_TOLERANCE", r["ok"] and r["tolerance_seconds"] == 1.0)

r = report(observed=identity(start="2026-12-20T10:00:01.900000Z"))
check(95, "START_TIME_EXACT_TOLERANCE", r["ok"])

r = report(expected=identity(path=None))
check(96, "IMAGE_MISSING_UNKNOWN", not r["ok"] and r["unknowns"] == ["PROCESS_IMAGE_UNKNOWN:100"])

r = report(observed=identity(start=None))
check(97, "START_TIME_MISSING_UNKNOWN", not r["ok"] and r["unknowns"] == ["PROCESS_START_TIME_UNKNOWN:100"])

r = report(observed=identity(start="2026-12-20 10:00:00.9"))
huge = report(observed=identity(start=10 ** 10000))
check(98, "INVALID_START_TIME_UNKNOWN", not r["ok"] and r["unknowns"] == ["PROCESS_START_TIME_UNKNOWN:100"] and not huge["ok"] and huge["unknowns"] == ["PROCESS_START_TIME_UNKNOWN:100"])

r = report(observed={})
check(99, "OBSERVED_RECORD_MISSING_UNKNOWN", not r["ok"] and r["unknowns"] == ["PROCESS_IDENTITY_OBSERVED_UNKNOWN:100"])

r = report(expected={})
check(100, "EXPECTED_RECORD_MISSING_UNKNOWN", not r["ok"] and r["unknowns"] == ["PROCESS_IDENTITY_EXPECTED_UNKNOWN:100"])

r = report(output="not-a-pid-list")
check(101, "PID_ENUM_UNKNOWN", not r["ok"] and r["unknowns"] == ["PROCESS_PID_ENUM_UNKNOWN"])

check(102, "LEGACY_PID_SUBSET_COMPAT", s.process_identity_confirmed(SPEC, START, "2\n100\n200\n", [100, 200]))
check(103, "LEGACY_FAILURE_COMPAT", not s.process_identity_confirmed(SPEC, START, "1\n100\n", [100, 200]) and not s.process_identity_confirmed(SPEC, START, "0\n", []))

lower = CHROME.lower()
strict = s.process_identity_confirmed(
    SPEC, START, "1\n100\n", [100],
    expected_identities=identity(path=lower, start=1700000000),
    observed_identities=identity(start="1700000000.5"),
)
strict_missing = s.process_identity_confirmed(
    SPEC, START, "1\n100\n", [100], expected_identities=identity(),
)
check(104, "STRICT_WRAPPER_AND_UNKNOWN_FAIL_CLOSED", strict and not strict_missing)

for number, name, passed in checks:
    print(f"CHECK [{number}/104] {name}={'PASS' if passed else 'FAIL'}")
passed = sum(value for _, _, value in checks)
print(f"EXTENDED_SUMMARY={passed}/{len(checks)} PASS · failures={len(checks)-passed}")
print("PLATFORM=Linux synthetic identities · no PowerShell/tasklist/wmic/Sandboxie execution · no system mutation")
if passed != len(checks):
    raise SystemExit(1)
