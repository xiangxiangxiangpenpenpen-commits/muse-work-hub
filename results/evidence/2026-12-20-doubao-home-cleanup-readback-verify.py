#!/usr/bin/env python3
"""home-cleanup-readback 26 项只读交付核验；不重放任何真实系统命令。"""
from pathlib import Path
import hashlib
import inspect
import os
import runpy
import sys

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "results" / "evidence"
sys.path.insert(0, str(ROOT / "us-env"))
from us_env import home_isolation as home  # noqa: E402
from us_env import sandboxie_backend as s  # noqa: E402

NS = runpy.run_path(str(EVIDENCE / "2026-12-20-doubao-home-cleanup-readback-selftest.py"))
run_cleanup = NS["run_cleanup"]
make_spec = NS["make_spec"]
content_output = NS["content_output"]
INI = NS["INI"]
START = NS["START"]
results = []


def check(name, condition):
    results.append((name, bool(condition)))
    print(f"CHECK {name}={'PASS' if condition else 'FAIL'}")


def lf_sha(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")).hexdigest()


def source_sha(obj):
    text = inspect.getsource(obj).replace("\r\n", "\n").replace("\r", "\n")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def main():
    spec = make_spec()
    root = r"C:\Sandbox\TestUser" + "\\" + spec.box_name
    check("ROOT_QUERY_COMMAND", s.content_root_query_command(spec, INI)
          == [INI, "queryex", spec.box_name, "FileRootPath"])
    readback_command = s.content_root_readback_command(spec, root)
    check("CONTENT_READBACK_COMMAND", readback_command[:4]
          == ["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive"]
          and readback_command[-2:] == [root, spec.box_name]
          and "Test-Path -LiteralPath $root" in readback_command[5]
          and "__Delete_" in readback_command[5])
    check("ROOT_PARSER_OWNERSHIP", s.parse_content_root(root + "\n", spec) == root
          and s.parse_content_root("", spec) is None
          and s.parse_content_root(r"C:\Sandbox\TestUser\OtherBox", spec) is None
          and s.parse_content_root(r"C:\Sandbox\TestUser\%SANDBOX%", spec) is None)
    check("READBACK_PARSER_STRICT", s.parse_content_root_readback(content_output()) ==
          {"root_present": False, "pending_count": 0}
          and s.parse_content_root_readback("not-json") is None
          and s.parse_content_root_readback("{}") is None
          and s.parse_content_root_readback(content_output(pending=True)) is None)
    check("REMOVE_SECTION_COMMAND", s.remove_box_section_command(spec, INI)
          == [INI, "set", spec.box_name, "*", ""])
    inventory_unknown = False
    try:
        s.box_inventory_contains("", spec.box_name)
    except ValueError:
        inventory_unknown = True
    check("INVENTORY_STRICT", inventory_unknown
          and s.box_inventory_contains("GlobalSettings\n", spec.box_name) is False
          and s.box_inventory_contains("GlobalSettings\n" + spec.box_name + "\n", spec.box_name) is True)

    report, _, labels, _ = run_cleanup(spec)
    check("HAPPY_DOUBLE_CONFIRM", not report["errors"] and not report["unknowns"]
          and "sandbox_delete_readback" in report["steps"]
          and "sandbox_config_remove_readback" in report["steps"]
          and labels.count("config_inventory") == 2)
    report, _, _, _ = run_cleanup(spec, content_readback=content_output(root=True))
    check("ROOT_RESIDUE", "SANDBOX_CONTENT_RESIDUE_PRESENT" in report["unknowns"]
          and "SANDBOX_CONTENT_DELETE_UNCONFIRMED" in report["unknowns"])
    report, _, _, _ = run_cleanup(spec, content_readback=content_output(pending=1))
    check("PENDING_RESIDUE", "SANDBOX_CONTENT_RESIDUE_PRESENT" in report["unknowns"]
          and "SANDBOX_CONTENT_DELETE_UNCONFIRMED" in report["unknowns"])
    occupied = "GlobalSettings\n" + spec.box_name + "\n"
    report, _, _, _ = run_cleanup(spec, config_inventory=[occupied, occupied])
    check("CONFIG_RESIDUE", "SANDBOX_CONFIG_SECTION_RESIDUE" in report["unknowns"]
          and "SANDBOX_CONFIG_REMOVE_UNCONFIRMED" in report["unknowns"]
          and "SANDBOX_CONTENT_DELETE_UNCONFIRMED" in report["unknowns"])
    report, _, labels, _ = run_cleanup(spec, root_query=home.HomeIsolationError("INJECTED"))
    check("ROOT_QUERY_FAILURE", "SANDBOX_CONTENT_ROOT_UNKNOWN" in report["unknowns"]
          and "content_readback" not in labels)
    report, _, _, _ = run_cleanup(spec, content_readback="not-json")
    check("CONTENT_INVALID", "SANDBOX_CONTENT_READBACK_UNKNOWN" in report["unknowns"]
          and "sandbox_delete_readback" not in report["steps"])
    report, _, _, _ = run_cleanup(spec, config_remove=home.HomeIsolationError("INJECTED"))
    check("CONFIG_REMOVE_FAILURE", "SANDBOX_CONFIG_REMOVE_FAILED" in report["errors"]
          and "SANDBOX_CONFIG_REMOVE_UNCONFIRMED" in report["unknowns"]
          and "sandbox_config_remove_readback" not in report["steps"])
    report, _, _, _ = run_cleanup(spec, config_inventory=["GlobalSettings\n", ""])
    check("CONFIG_POST_INVALID", "SANDBOX_CONFIG_READBACK_UNKNOWN" in report["unknowns"]
          and "SANDBOX_CONTENT_DELETE_UNCONFIRMED" in report["unknowns"])
    report, _, labels, _ = run_cleanup(spec, delete=home.HomeIsolationError("INJECTED"))
    check("DELETE_FAILURE_CONTINUE", "SANDBOX_DELETE_FAILED" in report["errors"]
          and "SANDBOX_CONTENT_DELETE_UNCONFIRMED" in report["unknowns"]
          and "content_readback" in labels and "config_remove" in labels)
    other = make_spec()
    _, commands, _, _ = run_cleanup(spec)
    check("TRANSACTION_BOX_SCOPING", spec.box_name != other.box_name
          and all(other.box_name not in part for command in commands for part in command)
          and s.remove_box_section_command(other, INI)[2] == other.box_name)

    check("LAUNCH_UNCHANGED", source_sha(home.SandboxieLifecycle.launch)
          == "4c6321f1cd085a9e943dbbae553458fbeb79e6179dfb5f9cf9f388bba4c978e0")
    check("CONFIGURE_UNCHANGED", source_sha(home.SandboxieLifecycle.configure)
          == "83d7c749cfe47648d67bb112923f7d6d2268b27f38cfdf86063cc8d8a526be7f")
    check("ENGAGE_UNCHANGED", source_sha(home.engage)
          == "0f1ce0b164f7d8edf61539829ad0599fb8272f453358f7163f719b06202086b1")
    check("DISENGAGE_UNCHANGED", source_sha(home.disengage)
          == "686cfae2438e4b124438ff380aeaff8fc55c876f400d555ac026c38e23b205aa")
    protected = {
        "us-env/us_env/apply.py": "45d0298020578c11b7af12ca9e3ac5b6ec2f927b124547c941b57f38e01913c6",
        "us-env/us_env/gui.py": "4e086233d562d034b38a3accb5c712611818022491ec8106f1e41c11aadc728b",
        "us-env/us_env/diagnostics.py": "05370746b0c4b947d63ec3c85bfae0b320c99703f061ae70ec688aa0d29d8dd6",
        "us-env/DESIGN_V04_HOME_ISOLATION.md": "9be4a1801cb9f9850bb0e11859436eca46e6ee979f4742144637fd05a7df5ca6",
        "agent-hub/MESSAGE_TO_DOUBAO.md": "760efbf6b6c20125e2541e7e2fdd5eb1916960b9eb1562bf35b8bce82120a7fe",
        "results/evidence/2026-12-20-doubao-home-isolation-orchestration-test.py": "0cbed354a13836d138886208a21eaf64f24f32ad6a0ffb0477432940c8d4d82e",
        "results/evidence/2026-12-20-doubao-home-isolation-fault-injection-matrix.py": "5c08e81a999b4861203525f443b34a938decbfaa78be4435ebb132698453c424",
        "results/evidence/2026-12-20-doubao-home-identity-wiring-matrix-replay.py": "1d05a3ae4565d03540cee4ed6c5af33af2ae097251882a0773b93d09967f0597",
        "results/evidence/2026-12-20-doubao-home-isolation-adapter-spike-test.py": "585a110862a0bcbf7c40170a356533e0f1cc7a042b8e667cb46250b937ec5240",
        "results/evidence/2026-12-20-doubao-home-identity-wiring-selftest.py": "be16357144513a7459c4bae3f5c4445f786d5becb3cbac225242b7fde30e1c32",
        "results/evidence/2026-12-20-doubao-home-identity-wiring-edge.py": "53d0b97fdd7847a1573017e69dfab138ed4f48a2f10d2f1097699a54b7e21596",
        "results/evidence/2026-12-20-workbuddy-home-proc-identity-edge.py": "d6ebbd462aeaba37a2c0cafdecc9a0ad8c680f20bb7faac547e6cbba8328b5ca",
    }
    actual = {name: lf_sha(ROOT / name) for name in protected}
    check("PROTECTED_HASHES", actual == protected)

    selftest_output = (EVIDENCE / "2026-12-20-doubao-home-cleanup-readback-selftest.txt").read_text(encoding="utf-8")
    check("SELFTEST_EVIDENCE", "CLEANUP_READBACK_SUMMARY=12/12 PASS · failures=0" in selftest_output
          and "CHECK [126/126]" in selftest_output and "=FAIL" not in selftest_output)
    matrix_output = (EVIDENCE / "2026-12-20-doubao-home-cleanup-readback-matrix.txt").read_text(encoding="utf-8")
    check("MATRIX_EVIDENCE", "MATRIX_SUMMARY=65/65 PASS" in matrix_output
          and "MIGRATED_MATRIX_REPLAY=PASS · rc=0" in matrix_output
          and "LOCKED_HISTORICAL_FILES_UNCHANGED=PASS" in matrix_output
          and "历史第38/39项" in matrix_output and "第40项" in matrix_output)
    regression_output = (EVIDENCE / "2026-12-20-doubao-home-cleanup-readback-regressions.txt").read_text(encoding="utf-8")
    check("REGRESSION_EVIDENCE", "REGRESSION_SUMMARY PASS 10/10 FAIL 0" in regression_output
          and "SUMMARY=90/90 PASS" in regression_output)
    checklist = (ROOT / "us-env/REAL_MACHINE_CHECKLIST_HOME.md").read_text(encoding="utf-8")
    task = (ROOT / "tasks/2026-12-20-doubao-home-cleanup-readback.md").read_text(encoding="utf-8")
    check("CHECKLIST_AND_TASK", "代码补证与清理双回读已实现、待真机复核" in checklist
          and "清理计划未体现独立内容根回读" not in checklist
          and "status: done" in task and "claimed_by: doubao" in task)
    check("TEMP_FILES_CLEAN", not list(EVIDENCE.glob(".cleanup-readback-*"))
          and not list(EVIDENCE.glob(".identity-wiring-*")))

    passed = sum(value for _, value in results)
    print(f"VERIFY_SUMMARY={passed}/{len(results)} PASS · failures={len(results)-passed}")
    print("WINDOWS_NATIVE_REPLAY=" + ("EXECUTED_ON_CURRENT_NT" if os.name == "nt" else "PENDING"))
    print("REAL_MACHINE_EXECUTED=False")
    print("REAL_SANDBOXIE_DELETE_EXECUTED=False")
    print("DELIVERED=False")
    print("OFFLINE_BOUNDARY=只读源码/证据核验与合成注入；未执行 PowerShell、SbieIni、Start 或真实删除/配置修改")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
