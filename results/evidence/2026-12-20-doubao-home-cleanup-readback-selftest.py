#!/usr/bin/env python3
"""home-cleanup-readback 续编号离线自测 [115]-[126]；禁止真实外部命令。"""
from pathlib import Path
import json
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "us-env"))
from us_env import home_isolation as home  # noqa: E402
from us_env import sandboxie_backend as s  # noqa: E402

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
START = r"C:\Program Files\Sandboxie-Plus\Start.exe"
INI = r"C:\Program Files\Sandboxie-Plus\SbieIni.exe"
TOOLS = {"start_exe": START, "sbieini_exe": INI}
LAST = 126
results = []


def make_spec():
    return s.make_transaction_spec(
        str(uuid.uuid4()), "chrome", CHROME,
        r"C:\Users\Test\AppData\Local\UsEnv\home-isolation\txn\ChromeUserData",
        r"C:\Users\Test\AppData\Local", r"C:\Users\Test",
    )


def content_output(root=False, pending=0):
    return json.dumps({"RootPresent": root, "PendingCount": pending})


def run_cleanup(spec=None, **overrides):
    spec = spec or make_spec()
    root = r"C:\Sandbox\TestUser" + "\\" + spec.box_name
    responses = {
        "terminate": [""],
        "listpids": ["0\n"],
        "delete": [""],
        "root_query": [root],
        "content_readback": [content_output()],
        "config_inventory": ["GlobalSettings\n" + spec.box_name + "\n", "GlobalSettings\n"],
        "config_remove": [""],
    }
    for key, value in overrides.items():
        responses[key] = value if isinstance(value, list) else [value]
    commands = []
    labels = []
    life = home.SandboxieLifecycle()

    def fake_run(command):
        commands.append(command)
        if command == s.terminate_command(spec, START):
            label = "terminate"
        elif command == s.process_list_command(spec, START):
            label = "listpids"
        elif command == s.delete_contents_command(spec, START):
            label = "delete"
        elif command == s.content_root_query_command(spec, INI):
            label = "root_query"
        elif command == sb_content_command(spec, root):
            label = "content_readback"
        elif command == s.box_inventory_command(INI):
            label = "config_inventory"
        elif command == s.remove_box_section_command(spec, INI):
            label = "config_remove"
        else:
            raise AssertionError("UNPLANNED_COMMAND")
        labels.append(label)
        values = responses[label]
        if not values:
            raise AssertionError("UNEXPECTED_EXTRA_" + label)
        value = values.pop(0) if len(values) > 1 else values[0]
        if isinstance(value, Exception):
            raise value
        return value

    life._run = fake_run
    report = life.cleanup(spec=spec, tools=TOOLS)
    return report, commands, labels, root


def sb_content_command(spec, root):
    return s.content_root_readback_command(spec, root)


def check(number, name, condition):
    results.append((number, name, bool(condition)))
    print(f"CHECK [{number}/{LAST}] {name}={'PASS' if condition else 'FAIL'}")


def main():
    original_run = subprocess.run
    subprocess.run = lambda *a, **k: (_ for _ in ()).throw(AssertionError("REAL_COMMAND_FORBIDDEN"))
    try:
        report, commands, labels, root = run_cleanup()
        check(115, "DOUBLE_CONFIRMATION_SUCCESS", not report["errors"] and not report["unknowns"]
              and "sandbox_delete_readback" in report["steps"]
              and "sandbox_config_remove_readback" in report["steps"]
              and labels == ["terminate", "listpids", "delete", "root_query", "content_readback",
                             "config_inventory", "config_remove", "config_inventory"])

        report, _, _, _ = run_cleanup(content_readback=content_output(root=True))
        check(116, "CONTENT_ROOT_RESIDUE_UNKNOWN", "SANDBOX_CONTENT_RESIDUE_PRESENT" in report["unknowns"]
              and "SANDBOX_CONTENT_DELETE_UNCONFIRMED" in report["unknowns"]
              and "sandbox_delete_readback" not in report["steps"])

        report, _, _, _ = run_cleanup(content_readback=content_output(pending=2))
        check(117, "PENDING_DELETE_RESIDUE_UNKNOWN", "SANDBOX_CONTENT_RESIDUE_PRESENT" in report["unknowns"]
              and "SANDBOX_CONTENT_DELETE_UNCONFIRMED" in report["unknowns"])

        spec = make_spec()
        occupied = "GlobalSettings\n" + spec.box_name + "\n"
        report, _, _, _ = run_cleanup(spec, config_inventory=[occupied, occupied])
        check(118, "CONFIG_SECTION_RESIDUE_UNKNOWN", "SANDBOX_CONFIG_SECTION_RESIDUE" in report["unknowns"]
              and "SANDBOX_CONFIG_REMOVE_UNCONFIRMED" in report["unknowns"]
              and "SANDBOX_CONTENT_DELETE_UNCONFIRMED" in report["unknowns"]
              and "sandbox_config_remove_readback" not in report["steps"])

        report, _, labels, _ = run_cleanup(root_query=home.HomeIsolationError("INJECTED"))
        check(119, "ROOT_QUERY_FAILURE_NO_FAKE_READBACK", "SANDBOX_CONTENT_ROOT_UNKNOWN" in report["unknowns"]
              and "SANDBOX_CONTENT_DELETE_UNCONFIRMED" in report["unknowns"]
              and "content_readback" not in labels and "sandbox_delete_readback" not in report["steps"])

        report, _, _, _ = run_cleanup(content_readback="not-json")
        check(120, "CONTENT_OUTPUT_INVALID_UNKNOWN", "SANDBOX_CONTENT_READBACK_UNKNOWN" in report["unknowns"]
              and "SANDBOX_CONTENT_DELETE_UNCONFIRMED" in report["unknowns"]
              and "sandbox_delete_readback" not in report["steps"])

        report, _, _, _ = run_cleanup(config_remove=home.HomeIsolationError("INJECTED"))
        check(121, "CONFIG_REMOVE_FAILURE_NOT_SUCCESS", "SANDBOX_CONFIG_REMOVE_FAILED" in report["errors"]
              and "SANDBOX_CONFIG_REMOVE_UNCONFIRMED" in report["unknowns"]
              and "SANDBOX_CONTENT_DELETE_UNCONFIRMED" in report["unknowns"]
              and "sandbox_config_remove_readback" not in report["steps"])

        report, _, _, _ = run_cleanup(config_inventory=["GlobalSettings\n", ""])
        check(122, "CONFIG_POST_READBACK_INVALID_UNKNOWN", "SANDBOX_CONFIG_READBACK_UNKNOWN" in report["unknowns"]
              and "SANDBOX_CONFIG_REMOVE_UNCONFIRMED" in report["unknowns"]
              and "SANDBOX_CONTENT_DELETE_UNCONFIRMED" in report["unknowns"])

        first, second = make_spec(), make_spec()
        _, commands, _, _ = run_cleanup(first)
        remove = s.remove_box_section_command(first, INI)
        query = s.content_root_query_command(first, INI)
        check(123, "BOX_NAME_FROM_TRANSACTION_CONTEXT", first.box_name != second.box_name
              and remove == [INI, "set", first.box_name, "*", ""]
              and query == [INI, "queryex", first.box_name, "FileRootPath"]
              and all(second.box_name not in part for cmd in commands for part in cmd))

        foreign = r"C:\Sandbox\TestUser" + "\\" + second.box_name
        check(124, "CONTENT_ROOT_OWNERSHIP_AND_STRICT_PARSE",
              s.parse_content_root(foreign, first) is None
              and s.parse_content_root("%SANDBOX%", first) is None
              and s.parse_content_root_readback("{}") is None
              and s.parse_content_root_readback(content_output(pending=True)) is None)

        report, _, labels, _ = run_cleanup(delete=home.HomeIsolationError("INJECTED"))
        check(125, "DELETE_FAILURE_STILL_READS_BACK_AND_CLOSES", "SANDBOX_DELETE_FAILED" in report["errors"]
              and "SANDBOX_CONTENT_DELETE_UNCONFIRMED" in report["unknowns"]
              and "content_readback" in labels and "config_remove" in labels)

        spec = make_spec()
        report, _, _, _ = run_cleanup(spec, config_inventory=["GlobalSettings\n", "GlobalSettings\n"])
        check(126, "PREABSENT_CONFIG_STILL_REMOVE_AND_VERIFY", not report["unknowns"]
              and "sandbox_config_remove" in report["steps"]
              and "sandbox_config_remove_readback" in report["steps"]
              and "sandbox_config_inventory" in report["steps"])

        passed = sum(item[2] for item in results)
        print(f"CLEANUP_READBACK_SUMMARY={passed}/{len(results)} PASS · failures={len(results)-passed}")
        print("OFFLINE_BOUNDARY=全部命令与输出均为合成注入；未执行 PowerShell、SbieIni、Start、文件/注册表或系统修改")
        return 0 if passed == len(results) else 1
    finally:
        subprocess.run = original_run


if __name__ == "__main__":
    raise SystemExit(main())
