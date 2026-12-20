#!/usr/bin/env python3
"""WorkBuddy 独立边界探针：home-proc-identity 三要素核验的补充口径。"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "us-env"))
from us_env import sandboxie_backend as s  # noqa: E402

TID = "12345678-1234-5678-1234-567812345678"
START = r"C:\Program Files\Sandboxie-Plus\Start.exe"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
SPEC = s.make_transaction_spec(
    transaction_id=TID, browser="chrome", browser_path=CHROME,
    user_data_dir=r"C:\Users\Test\AppData\Local\UsEnv\home-isolation\txn\ChromeUserData",
    local_app_data=r"C:\Users\Test\AppData\Local", user_profile=r"C:\Users\Test",
)
BASE = "2026-12-20T10:00:00.900000+00:00"
results = []


def check(name, cond):
    results.append((name, bool(cond)))
    print(f"CHECK {name}={'PASS' if cond else 'FAIL'}")


def rep(observed_start, observed_path=CHROME, expected=None, observed_extra=None):
    exp = {100: {"image_path": CHROME, "start_time": BASE}} if expected is None else expected
    obs = {100: {"image_path": observed_path, "start_time": observed_start}}
    if observed_extra:
        obs.update(observed_extra)
    return s.process_identity_report(SPEC, START, "1\n100\n", [100], exp, obs)


# P1: 负偏移 CIM CreationDate（-330 分钟 → UTC-5:30；UTC 10:00 = 本地 04:30）应正确换算并通过
r = rep("20261220043000.900000-330")
check("P1_CIM_NEGATIVE_OFFSET_MATCH", r["ok"] and not r["errors"] and not r["unknowns"])

# P2: 无时区 ISO（T 分隔、无偏移）必须 UNKNOWN 失败关闭
r = rep("2026-12-20T10:00:00.900000")
check("P2_NAIVE_ISO_T_UNKNOWN", not r["ok"] and r["unknowns"] == ["PROCESS_START_TIME_UNKNOWN:100"])

# P3: bool 传入 StartTime（type(True) 非 int/float）应 UNKNOWN 而非当 1 秒
r = rep(True)
check("P3_BOOL_START_TIME_UNKNOWN", not r["ok"] and r["unknowns"] == ["PROCESS_START_TIME_UNKNOWN:100"])

# P4: NaN / inf 浮点应 UNKNOWN
r = rep(float("nan"))
r2 = rep(float("inf"))
check("P4_NAN_INF_UNKNOWN", not r["ok"] and r["unknowns"] == ["PROCESS_START_TIME_UNKNOWN:100"]
      and not r2["ok"] and r2["unknowns"] == ["PROCESS_START_TIME_UNKNOWN:100"])

# P5: 容差负方向（观测早 0.9 秒）应通过
r = rep("2026-12-20T10:00:00.000000+00:00")
check("P5_TOLERANCE_NEGATIVE_DIRECTION", r["ok"])

# P6: observed 含未预期额外 PID 记录不影响判定（与旧 PID 子集语义一致）
r = rep(BASE, observed_extra={999: {"image_path": r"C:\Windows\System32\notepad.exe", "start_time": BASE}})
check("P6_EXTRA_OBSERVED_PID_IGNORED", r["ok"])

# P7: expected_identities 传非 Mapping（list）应 EXPECTED_UNKNOWN 失败关闭
r = rep(BASE, expected=[{100: {"image_path": CHROME, "start_time": BASE}}])
check("P7_NON_MAPPING_EXPECTED_UNKNOWN", not r["ok"] and "PROCESS_IDENTITY_EXPECTED_UNKNOWN" in r["unknowns"])

# P8: >6 位小数 ISO 截断（非四舍五入）后仍应容差内通过
r = rep("2026-12-20T10:00:00.900000499999+00:00")
check("P8_FRACTION_TRUNCATION_WITHIN_TOLERANCE", r["ok"])

# P9: 纯数字串 Unix 秒路径双向（str→float）匹配
r = rep("1700000000.0", expected={100: {"image_path": CHROME, "start_time": 1700000000}})
check("P9_UNIX_SECONDS_STR_VS_FLOAT", r["ok"])

# P10: 14 位无时区尾缀 WMI 形态（yyyymmddHHMMSS.ffffff）应 UNKNOWN 失败关闭。
# 独立评审发现：当前被 [0-9]+(\.[0-9]+)? 分支当 Unix 秒（约公元 64 万年）接受，
# 同形基线+观测一致通过（ok=True）——违"无时区失败关闭"申报契约，此断言当前红=留证，
# 修复后应转绿（14 位数字串直接 UNKNOWN，与 Unix 秒以量级/位数区分）。
r = rep("20261220100000.900000")
check("P10_NAIVE_WMI_FORM_FAIL_CLOSED", not r["ok"] and r["unknowns"] == ["PROCESS_START_TIME_UNKNOWN:100"])

passed = sum(v for _, v in results)
print(f"WB_EDGE_SUMMARY={passed}/{len(results)} PASS · failures={len(results)-passed}")
if passed != len(results):
    raise SystemExit(1)
