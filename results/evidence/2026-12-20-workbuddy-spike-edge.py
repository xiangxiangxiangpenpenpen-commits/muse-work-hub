# -*- coding: utf-8 -*-
"""WorkBuddy 独立边界探针：sandboxie_backend 一次通过性抽查（v2，对齐真实 API）。"""
import sys
sys.path.insert(0, "us-env")
from us_env.sandboxie_backend import (SandboxSpec, validate_spec, configuration_plan,
                                     assert_box_absent, parse_pid_list, make_transaction_spec)

probes = []
def p(name, ok):
    probes.append((name, bool(ok)))

TID = "6f1c1b4e-1111-4aaa-8bbb-123456789abc"
BP = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe"
UD = "C:\\Users\\EDY\\AppData\\Local\\wb_probe_ud"
LA = "C:\\Users\\EDY\\AppData\\Local"
UP = "C:\\Users\\EDY"

def mk(tid=TID, cfp=None, ckp=None):
    return SandboxSpec(transaction_id=tid, browser="chrome", browser_path=BP,
                       user_data_dir=UD, profile_name="UsEnv-US",
                       closed_file_paths=cfp if cfp is not None else ("C:\\Users\\EDY\\Documents",),
                       closed_key_paths=ckp if ckp is not None else ("HKEY_CURRENT_USER\\Software\\Google\\Chrome",))

# 1) transaction_id 注入/畸形必须拒绝（box 名由 UUID 派生，UUID 是唯一注入面）
for bad in ["not-a-uuid", TID.upper(), TID + "\nset Enabled=pwn", "", "6f1c1b4e11114aaa8bbb123456789abc"]:
    p("tid_reject:" + repr(bad)[:24], len(validate_spec(mk(tid=bad))) > 0)

# 2) 闭路径注入（换行/通配符/逗号/相对路径/落在 user_data_dir 内）必须拒绝
for bad in ["C:\\x\nOpenFilePath=C:\\y", "C:\\x\\*", "C:\\x,y", "..\\Documents", UD + "\\inside"]:
    p("cfp_reject:" + repr(bad)[:24], len(validate_spec(mk(cfp=(bad,)))) > 0)

# 3) 合法 spec 零错误
p("valid_spec_zero_errors", validate_spec(mk()) == [])

# 4) make_transaction_spec 出厂默认闭路径包含 Chrome/Edge User Data + 桌面/文档/下载
spec4 = make_transaction_spec(TID, "chrome", BP, UD, LA, UP)
allc = spec4.closed_file_paths
p("factory_cdp_coverage", sum(1 for c in allc if "User Data" in c) == 2 and
  sum(1 for c in allc if any(k in c for k in ("Desktop", "Documents", "Downloads"))) == 3)

# 5) 命令计划全部为参数数组，且无 OpenFilePath
plan = configuration_plan(spec4, "C:\\Program Files\\Sandboxie-Plus\\SbieIni.exe")
p("plan_all_arg_arrays", all(isinstance(c, list) and all(isinstance(a, str) for a in c) for c in plan))
p("plan_no_openfilepath", not any("OpenFilePath" in " ".join(c) for c in plan))

# 6) 空配置枚举不得判目标缺席（缺 GlobalSettings 必须报错）
try:
    assert_box_absent("", "UsEnv_x")
    p("absent_needs_globalsettings", False)
except Exception:
    p("absent_needs_globalsettings", True)

# 7) PID 解析边界：单条合法通过，畸形/重复/越界拒绝
cases = [("12345\n", 1, False), ("12345\nabc\n", 0, True), ("12345\n12345\n", 0, True),
         ("0\n", 0, True), ("999999\n", 0, True)]
for out, want, should_raise in cases:
    try:
        pids = parse_pid_list(out)
        ok = (not should_raise) and len(pids) == want
    except Exception:
        ok = should_raise
    p("pid_" + repr(out)[:16], ok)

fails = [n for n, ok in probes if not ok]
print("PROBES", len(probes), "FAILS", len(fails))
for n, ok in probes:
    print(("PASS" if ok else "FAIL"), n)
sys.exit(1 if fails else 0)
