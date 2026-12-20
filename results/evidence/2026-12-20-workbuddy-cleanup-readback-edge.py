# -*- coding: utf-8 -*-
"""WorkBuddy 独立边界探针 v2：cleanup-readback 解析器严格性（零系统调用）。"""
import json
import sys

REPO = r"C:/Users/EDY/WorkBuddy/spaces/2026_12_16_00-33-21/muse-work-hub"
sys.path.insert(0, REPO + "/us-env")
import us_env.sandboxie_backend as sb  # noqa: E402

spec = sb.SandboxSpec(
    transaction_id="00000000-0000-0000-0000-" + "a" * 12,
    browser="chrome",
    browser_path="C:\\Program Files\\Chrome\\chrome.exe",
    user_data_dir="C:\\Users\\test\\profile",
    profile_name="p1",
    closed_file_paths=("C:\\Users\\test\\Downloads",),
    closed_key_paths=("HKEY_CURRENT_USER\\Software\\test",),
)
BOX = spec.box_name
print("BOX =", BOX)

fails = []

def check(name, cond):
    print(f"PROBE {name}={'PASS' if cond else 'FAIL'}")
    if not cond:
        fails.append(name)

check("W1_VAR_REJECTED", sb.parse_content_root("%FileRootPath%\n", spec) is None)
check("W2_MULTILINE_REJECTED", sb.parse_content_root("C:\\Sandbox\\x\nC:\\Sandbox\\y\n", spec) is None)
ok_root = "C:\\Sandbox\\" + BOX
check("W4_VALID_ACCEPTED", sb.parse_content_root(ok_root + "\n", spec) == ok_root)
check("W5_BOOL_PENDING_REJECTED", sb.parse_content_root_readback(json.dumps({"RootPresent": False, "PendingCount": True})) is None)
check("W6_MISSING_FIELD_REJECTED", sb.parse_content_root_readback(json.dumps({"RootPresent": False})) is None)
check("W7_NEG_PENDING_REJECTED", sb.parse_content_root_readback(json.dumps({"RootPresent": False, "PendingCount": -1})) is None)
check("W8_VALID_READBACK", sb.parse_content_root_readback(json.dumps({"RootPresent": False, "PendingCount": 0})) == {"root_present": False, "pending_count": 0})
try:
    sb.box_inventory_contains("", BOX)
    check("W9_EMPTY_INVENTORY_FAIL_CLOSED", False)
except ValueError:
    check("W9_EMPTY_INVENTORY_FAIL_CLOSED", True)
check("W10_CONTAINS_TRUE", sb.box_inventory_contains("GlobalSettings\n" + BOX + "\nOther\n", BOX) is True)
check("W11_ABSENT_FALSE", sb.box_inventory_contains("GlobalSettings\nOther\n", BOX) is False)
cmd = sb.remove_box_section_command(spec, "C:\\Program Files\\Sandboxie-Plus\\SbieIni.exe")
check("W12_REMOVE_CMD_SHAPE", cmd[1:4] == ["set", BOX, "*"] and cmd[4] == "")
try:
    sb.content_root_readback_command(spec, "C:\\Sandbox\\SomeOtherBox\\")
    check("W13_FOREIGN_ROOT_REJECTED", False)
except ValueError:
    check("W13_FOREIGN_ROOT_REJECTED", True)

print(f"PROBE_SUMMARY={12 - len(fails)}/12 PASS")
sys.exit(1 if fails else 0)
