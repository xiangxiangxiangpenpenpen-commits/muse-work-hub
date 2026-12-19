#!/usr/bin/env python3
"""Sandboxie 适配器 spike 全离线故障注入；所有 Windows 数据均为合成 fixture。"""
from pathlib import Path
import copy
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "us-env"))
from us_env import sandboxie_backend as s  # noqa: E402

checks = []


def check(name, condition):
    checks.append((name, bool(condition)))


def raises(name, function, expected=None):
    try:
        function()
    except ValueError as exc:
        check(name, expected is None or expected in str(exc))
    else:
        check(name, False)


TID = "12345678-1234-5678-1234-567812345678"
LOCAL = r"C:\Users\Test\AppData\Local"
PROFILE = r"C:\Users\Test"
START = r"C:\Program Files\Sandboxie-Plus\Start.exe"
INI = r"C:\Program Files\Sandboxie-Plus\SbieIni.exe"
DRIVER = r"C:\Windows\System32\drivers\SbieDrv.sys"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
USER_DATA = r"C:\Users\Test\AppData\Local\UsEnv\home-isolation\txn\ChromeUserData"


def observation():
    return {
        "Caption": "Microsoft Windows 11 Home", "BuildNumber": "22631", "OSArchitecture": "64-bit",
        "StartExe": START, "SbieIniExe": INI, "SandboxieVersion": "1.16.4",
        "StartSignature": "Valid", "DriverPath": DRIVER, "DriverSignature": "Valid",
        "ServiceState": "Running",
        "Browsers": [
            {"Browser": "chrome", "Path": CHROME, "Version": "131.0.6778.86", "Signature": "Valid"},
            {"Browser": "edge", "Path": EDGE, "Version": "131.0.2903.70", "Signature": "Valid"},
        ],
    }


def record():
    return {
        "schema_version": 1, "windows_build": "22631", "sandboxie_version": "1.16.4",
        "license_tier": "deployment-verified", "license_verified": True,
        "evidence_url": "https://sandboxie-plus.com/downloads/",
    }


class FakeInspector:
    platform = "nt"

    def __init__(self, value=None, *, dry=False, error=None, raw=None, rc=0):
        self.value = copy.deepcopy(value if value is not None else observation())
        self.dry_run = dry
        self.error = error
        self.raw = raw
        self.rc = rc
        self.calls = 0

    def run(self, timeout):
        self.calls += 1
        if self.error:
            raise self.error
        raw = self.raw if self.raw is not None else json.dumps(self.value)
        return s.QueryResult(raw, "", self.rc)


def report(mutator=None, **kwargs):
    value = observation()
    if mutator:
        mutator(value)
    fake = FakeInspector(value, dry=kwargs.pop("dry", False), error=kwargs.pop("error", None),
                         raw=kwargs.pop("raw", None), rc=kwargs.pop("rc", 0))
    return s.preflight(fake, deployment_record=kwargs.pop("deployment_record", record()), **kwargs)


def spec(**changes):
    value = dict(transaction_id=TID, browser="chrome", browser_path=CHROME,
                 user_data_dir=USER_DATA, local_app_data=LOCAL, user_profile=PROFILE)
    value.update(changes)
    return s.make_transaction_spec(**value)


def replace_spec(base, **changes):
    values = dict(base.__dict__)
    values.update(changes)
    return s.SandboxSpec(**values)


source = (ROOT / "us-env/us_env/sandboxie_backend.py").read_text(encoding="utf-8")
compile(source, "sandboxie_backend.py", "exec")
check("MODULE_COMPILES", True)
check("NO_SHELL_TRUE", "shell=True" not in source)
check("NO_OPEN_FILE_PATH", "OpenFilePath" not in source)
check("NO_WINDOWS_SANDBOX_GATE", "Containers-DisposableClientVM" not in source and "Hyper-V" not in source)
check("OFFICIAL_REFERENCES", all(url in source for url in (s.SBIEINI_URL, s.START_URL, s.CLOSED_FILE_URL, s.CLOSED_KEY_URL)))

positive = report()
check("PREFLIGHT_HOME_64_OK", positive["ok"] and not positive["errors"])
check("PREFLIGHT_CHROME_SELECTED", positive["browser"] == "chrome" and positive["browser_version"] == "131.0.6778.86")
check("PREFLIGHT_LICENSE_FROM_RECORD", positive["license_tier"] == "deployment-verified")
pro = report(lambda value: value.update(Caption="Microsoft Windows 11 Pro"))
check("PREFLIGHT_NO_PRO_REQUIREMENT", pro["ok"])
check("PREFLIGHT_WINDOWS_10_REJECTED", "WINDOWS_11_64_REQUIRED" in report(lambda v: v.update(Caption="Microsoft Windows 10 Home"))["errors"])
check("PREFLIGHT_32BIT_REJECTED", "WINDOWS_11_64_REQUIRED" in report(lambda v: v.update(OSArchitecture="32-bit"))["errors"])
check("PREFLIGHT_OLD_BUILD_REJECTED", "BUILD_UNKNOWN" in report(lambda v: v.update(BuildNumber="19045"))["errors"])
check("PREFLIGHT_BUILD_MISSING", "BUILD_UNKNOWN" in report(lambda v: v.update(BuildNumber=None))["errors"])
check("PREFLIGHT_START_REQUIRED", "START_EXE_MISSING" in report(lambda v: v.update(StartExe=""))["errors"])
check("PREFLIGHT_INI_REQUIRED", "SBIEINI_EXE_MISSING" in report(lambda v: v.update(SbieIniExe="C:\\relative.exe"))["errors"])
check("PREFLIGHT_VERSION_REQUIRED", "SANDBOXIE_VERSION_UNKNOWN" in report(lambda v: v.update(SandboxieVersion="unknown"))["errors"])
check("PREFLIGHT_START_SIGNATURE", "START_SIGNATURE_INVALID" in report(lambda v: v.update(StartSignature="NotSigned"))["errors"])
check("PREFLIGHT_DRIVER_REQUIRED", "DRIVER_MISSING" in report(lambda v: v.update(DriverPath=""))["errors"])
check("PREFLIGHT_DRIVER_SIGNATURE", "DRIVER_SIGNATURE_INVALID" in report(lambda v: v.update(DriverSignature="HashMismatch"))["errors"])
check("PREFLIGHT_SERVICE_RUNNING", "SERVICE_NOT_RUNNING" in report(lambda v: v.update(ServiceState="Stopped"))["errors"])
check("PREFLIGHT_BROWSER_REQUIRED", "BROWSER_UNAVAILABLE" in report(lambda v: v.update(Browsers=[]))["errors"])
edge_only = report(lambda v: v.update(Browsers=[{"Browser": "edge", "Path": EDGE, "Version": "131.0.2903.70", "Signature": "Valid"}]))
check("PREFLIGHT_EDGE_FALLBACK", edge_only["ok"] and edge_only["browser"] == "edge")
check("PREFLIGHT_NO_LICENSE_ASSUMPTION", "LICENSE_UNKNOWN" in report(deployment_record=None)["errors"])
check("PREFLIGHT_LICENSE_RECORD_SHAPE", "LICENSE_RECORD_INVALID" in report(deployment_record={})["errors"])
bad = record(); bad["schema_version"] = True
check("PREFLIGHT_LICENSE_SCHEMA_BOOL", "LICENSE_RECORD_INVALID" in report(deployment_record=bad)["errors"])
bad = record(); bad["license_verified"] = 1
check("PREFLIGHT_LICENSE_STRICT_BOOL", "LICENSE_RECORD_INVALID" in report(deployment_record=bad)["errors"])
bad = record(); bad["license_tier"] = "UNKNOWN"
check("PREFLIGHT_LICENSE_TIER_UNKNOWN", "LICENSE_RECORD_INVALID" in report(deployment_record=bad)["errors"])
bad = record(); bad["evidence_url"] = "http://sandboxie-plus.com/downloads/"
check("PREFLIGHT_LICENSE_HTTPS_REQUIRED", "LICENSE_RECORD_INVALID" in report(deployment_record=bad)["errors"])
bad = record(); bad["evidence_url"] = "https://github.com/example/unrelated"
check("PREFLIGHT_LICENSE_OFFICIAL_SOURCE", "LICENSE_RECORD_INVALID" in report(deployment_record=bad)["errors"])
bad = record(); bad["windows_build"] = "26100"
check("PREFLIGHT_LICENSE_BUILD_MISMATCH", "LICENSE_BUILD_MISMATCH" in report(deployment_record=bad)["errors"])
bad = record(); bad["sandboxie_version"] = "1.16.3"
check("PREFLIGHT_LICENSE_VERSION_MISMATCH", "LICENSE_VERSION_MISMATCH" in report(deployment_record=bad)["errors"])
dry = report(dry=True)
check("PREFLIGHT_DRY_RUN_NEVER_OK", not dry["ok"] and "DRY_RUN" in dry["errors"])
non_windows_fake = FakeInspector()
non_windows = s.preflight(non_windows_fake, platform="linux")
check("PREFLIGHT_NON_WINDOWS_NO_QUERY", not non_windows["ok"] and non_windows["dry_run"] and non_windows["errors"] == ["UNSUPPORTED_OS", "DRY_RUN"])
check("PREFLIGHT_NON_WINDOWS_ZERO_CALLS", non_windows_fake.calls == 0)
check("PREFLIGHT_INSPECTOR_NOT_FOUND", "INSPECTOR_NOT_FOUND" in s.preflight(FakeInspector(error=FileNotFoundError()), deployment_record=record(), platform="nt")["errors"])
check("PREFLIGHT_INSPECTOR_TIMEOUT", "INSPECTOR_TIMEOUT" in s.preflight(FakeInspector(error=subprocess.TimeoutExpired("powershell", 1)), deployment_record=record(), platform="nt")["errors"])
check("PREFLIGHT_INSPECTOR_RC", "INSPECTION_FAILED" in report(rc=1)["errors"])
check("PREFLIGHT_INSPECTOR_JSON", "INSPECTION_PARSE_FAILED" in report(raw="not-json")["errors"])

base = spec()
check("SPEC_VALID", s.validate_spec(base) == [])
check("SPEC_DEFAULT_CHROME_EDGE_CLOSED", len(base.closed_file_paths) == 5 and "Chrome" in base.closed_file_paths[0] and "Edge" in base.closed_file_paths[1])
check("SPEC_PERSONAL_DIRS_CLOSED", all(any(path.endswith(name) for path in base.closed_file_paths) for name in ("Desktop", "Documents", "Downloads")))
check("SPEC_REGISTRY_CLOSED", len(base.closed_key_paths) == 2 and all(key.startswith("HKEY_CURRENT_USER\\") for key in base.closed_key_paths))
check("SPEC_BOX_OWNED", base.box_name == "UsEnv_123456781234567812345678" and base.box_name != "DefaultBox")
check("SPEC_MISSING_FILE_CLOSED", "CLOSED_FILE_PATHS_REQUIRED" in s.validate_spec(replace_spec(base, closed_file_paths=())))
check("SPEC_MISSING_KEY_CLOSED", "CLOSED_KEY_PATHS_REQUIRED" in s.validate_spec(replace_spec(base, closed_key_paths=())))
check("SPEC_FILE_COMMA_REJECTED", "CLOSED_FILE_PATH_INVALID" in s.validate_spec(replace_spec(base, closed_file_paths=(r"C:\Users\Test\a,b",))))
check("SPEC_FILE_WILDCARD_REJECTED", "CLOSED_FILE_PATH_INVALID" in s.validate_spec(replace_spec(base, closed_file_paths=(r"C:\Users\Test\*",))))
check("SPEC_DRIVE_ROOT_REJECTED", "CLOSED_FILE_PATH_INVALID" in s.validate_spec(replace_spec(base, closed_file_paths=("C:\\",))))
check("SPEC_FILE_DUPLICATE_REJECTED", "CLOSED_FILE_PATH_DUPLICATE" in s.validate_spec(replace_spec(base, closed_file_paths=(r"C:\Users\Test\Docs", r"c:\users\test\docs"))))
check("SPEC_KEY_INVALID", "CLOSED_KEY_PATH_INVALID" in s.validate_spec(replace_spec(base, closed_key_paths=("HKCU\\Software\\Chrome",))))
check("SPEC_KEY_DUPLICATE", "CLOSED_KEY_PATH_DUPLICATE" in s.validate_spec(replace_spec(base, closed_key_paths=(base.closed_key_paths[0], base.closed_key_paths[0].upper()))))
check("SPEC_BROWSER_IDENTITY", "BROWSER_PATH_INVALID" in s.validate_spec(replace_spec(base, browser_path=r"C:\Tools\firefox.exe")))
check("SPEC_COMMAND_INJECTION", "BROWSER_PATH_INVALID" in s.validate_spec(replace_spec(base, browser_path="C:\\chrome.exe\n/calc")))
check("SPEC_PROFILE_INJECTION", "PROFILE_NAME_INVALID" in s.validate_spec(replace_spec(base, profile_name="UsEnv-US --no-sandbox")))
check("SPEC_UUID_CANONICAL", "TRANSACTION_ID_INVALID" in s.validate_spec(replace_spec(base, transaction_id="abcdef12-1234-5678-1234-567812345678".upper())))
check("SPEC_PROFILE_NOT_CLOSED", "PROFILE_PATH_CLOSED" in s.validate_spec(replace_spec(base, user_data_dir=base.closed_file_paths[0] + "\\UsEnv")))

plan = s.configuration_plan(base, INI)
check("PLAN_CONFIG_COUNT", len(plan) == 8)
check("PLAN_ENABLES_OWN_BOX", plan[0] == [INI, "set", base.box_name, "Enabled", "y"])
check("PLAN_FILE_APPEND_COUNT", sum(cmd[1:3] == ["append", base.box_name] and cmd[3] == "ClosedFilePath" for cmd in plan) == 5)
check("PLAN_KEY_APPEND_COUNT", sum(cmd[1:3] == ["append", base.box_name] and cmd[3] == "ClosedKeyPath" for cmd in plan) == 2)
check("PLAN_ARGUMENT_ARRAYS", all(isinstance(cmd, list) and all(isinstance(arg, str) for arg in cmd) for cmd in plan))
readbacks = s.configuration_readback_plan(base, INI)
check("PLAN_READBACK_ALL", [cmd[-1] for cmd in readbacks] == ["Enabled", "ClosedFilePath", "ClosedKeyPath"] and all(cmd[1] == "query" for cmd in readbacks))
check("PLAN_INVENTORY_NOT_AMBIGUOUS_EMPTY", s.box_inventory_command(INI) == [INI, "query", "*"])
s.assert_box_absent("GlobalSettings\nDefaultBox\n", base.box_name)
check("PLAN_BOX_ABSENT_CONFIRMED", True)
raises("PLAN_BOX_EMPTY_UNKNOWN", lambda: s.assert_box_absent("", base.box_name), "BOX_INVENTORY_UNKNOWN")
raises("PLAN_BOX_COLLISION", lambda: s.assert_box_absent("GlobalSettings\n" + base.box_name, base.box_name), "BOX_ALREADY_EXISTS")
raises("PLAN_BOX_MALFORMED", lambda: s.assert_box_absent("GlobalSettings\nBad;Box", base.box_name), "BOX_INVENTORY_INVALID")
launch = s.browser_launch_command(base, START)
check("PLAN_LAUNCH_BOX", launch[:3] == [START, "/box:" + base.box_name, CHROME])
check("PLAN_LAUNCH_PROFILE", "--user-data-dir=" + USER_DATA in launch and "--profile-directory=UsEnv-US" in launch)
check("PLAN_LAUNCH_CLEAN", "--disable-sync" in launch and "--disable-extensions" in launch and launch[-1] == "about:blank")
check("PLAN_LISTPIDS", s.process_list_command(base, START) == [START, "/box:" + base.box_name, "/listpids"])
check("PLAN_TERMINATE_OWN_BOX", s.terminate_command(base, START) == [START, "/box:" + base.box_name, "/terminate"])
check("PLAN_DELETE_OWN_BOX", s.delete_contents_command(base, START) == [START, "/box:" + base.box_name, "delete_sandbox"])
check("PLAN_NO_GLOBAL_TERMINATE", "/terminate_all" not in source and "/terminate:*" not in source)
check("READBACK_FILE_SET", s.readback_matches("ClosedFilePath", base.closed_file_paths, "\n".join(reversed(base.closed_file_paths))))
check("READBACK_FILE_MISSING", not s.readback_matches("ClosedFilePath", base.closed_file_paths, base.closed_file_paths[0]))
check("READBACK_FILE_EXTRA", not s.readback_matches("ClosedFilePath", base.closed_file_paths[:1], "\n".join(base.closed_file_paths)))
check("READBACK_ENABLED", s.readback_matches("Enabled", ("y",), "y\n") and not s.readback_matches("Enabled", ("y",), "n\n"))
check("READBACK_REGISTRY_CASE", s.readback_matches("ClosedKeyPath", base.closed_key_paths, "\n".join(key.upper() for key in base.closed_key_paths)))
check("PID_PARSE_VALID", s.parse_pid_list("3\n3036\n2136\n384\n") == (3036, 2136, 384))
for name, raw in [
    ("PID_EMPTY", ""), ("PID_COUNT", "1\n2\n3\n"), ("PID_NEGATIVE", "1\n-2\n"),
    ("PID_DUPLICATE", "2\n4\n4\n"), ("PID_ALPHA", "1\nabc\n"), ("PID_EXTRA", "0\n4\n"),
    ("PID_HUGE_COUNT", "4097\n"),
]:
    raises(name, lambda raw=raw: s.parse_pid_list(raw), "PID_OUTPUT_INVALID")
check("PID_IDENTITY_SUBSET", s.process_identity_confirmed(base, START, "2\n100\n200\n", [100, 200]))
check("PID_IDENTITY_MISSING", not s.process_identity_confirmed(base, START, "1\n100\n", [100, 200]))
check("PID_IDENTITY_EMPTY_EXPECTED", not s.process_identity_confirmed(base, START, "0\n", []))

for name, passed in checks:
    print(f"CHECK {name}={'PASS' if passed else 'FAIL'}")
passed = sum(value for _, value in checks)
print(f"SUMMARY={passed}/{len(checks)} PASS · failures={len(checks)-passed}")
print("PLATFORM=Linux offline fixture · no Windows/Sandboxie execution · no system mutation")
if passed != len(checks):
    raise SystemExit(1)
