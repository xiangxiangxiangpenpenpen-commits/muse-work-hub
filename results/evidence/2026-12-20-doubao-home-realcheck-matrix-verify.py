#!/usr/bin/env python3
"""家庭版真机清单结构与只读预检扩展离线核验；不执行真机验收。"""
from __future__ import annotations

import os
from pathlib import Path
import platform
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
USENV = ROOT / "us-env"
DOC = USENV / "REAL_MACHINE_CHECKLIST_HOME.md"
TOOL = USENV / "tools" / "real_machine_check.py"
failures: list[str] = []
checks = 0


def check(name: str, condition: bool) -> None:
    global checks
    checks += 1
    ok = bool(condition)
    print(f"CHECK {name}={'PASS' if ok else 'FAIL'}")
    if not ok:
        failures.append(name)


text = DOC.read_text(encoding="utf-8")
source = TOOL.read_text(encoding="utf-8")
sections: dict[int, str] = {}
for number in range(1, 13):
    match = re.search(rf"(?ms)^## {number}\. .*?(?=^## {number + 1}\. |\Z)", text)
    section = match.group(0) if match else ""
    sections[number] = section
    check(f"SECTION_{number:02d}_SIX_FIELDS", all(label in section for label in (
        "**执行人**", "**目的**", "**前置条件**", "**受控操作步骤**",
        "**预期结果**", "**证据记录方式**", "**失败判定**",
    )))
    check(f"SECTION_{number:02d}_MANUAL_AND_EVIDENCE",
          "老大，在受控环境人工执行" in section and "home-<STAMP>-" in section)

required_tokens = {
    "INSTALL": ("稳定版", "Get-AuthenticodeSignature", "VersionInfo.ProductVersion", "卸载", "服务异常"),
    "PREFLIGHT_COMPARE": ("UNSUPPORTED_EDITION", "START_EXE_MISSING", "SBIEINI_EXE_MISSING",
                          "SANDBOXIE_VERSION_UNKNOWN", "deployment_record"),
    "ENGAGE": ("phase=isolated", "snapshot → switch_node → set_tun → set_dns → enable_kill_switch",
               "sandbox_config_readback", "browser_pid_readback", "LICENSE_UNKNOWN"),
    "BROWSER_BOUNDARY": ("ClosedFilePath", "ClosedKeyPath", "BrowserUserData", "file:///", "reg.exe QUERY"),
    "NETWORK": ("ipinfo.io/json", "edns.ip-api.com/json/", "DoH 443", "TCP/UDP 53", "代理核心"),
    "ROLLBACK": ("SANDBOX_CONTENT_DELETE_UNCONFIRMED", "delete_sandbox", "query *", "dns-state.json"),
    "REDACTION": ("raw/secret/password/uuid/restart_command", "命中计数", "订阅"),
    "UNDELIVERED": ("真机验收前未交付", "编排阶段完成（真机矩阵未验收，仍未交付）", "delivered=false"),
    "REAL_FAULTS": ("异常退出/重启", "核心故障点", "回滚中再失败", "dry-run 隔离"),
    "KNOWN_GAPS": ("映像路径/StartTime", "来宾出口 IP", "GUI 许可接线阻断"),
}
for name, tokens in required_tokens.items():
    check("COVERAGE_" + name, all(token in text for token in tokens))

check("EVIDENCE_DIR_AND_LF", "results/evidence/real-machine/" in text and
      "SHA-256、LF 归一化" in text and "RAW-BINARY" in text)
check("NO_DELIVERY_CLAIM", "不表示 Sandboxie、浏览器隔离、真实节点或出口 DNS 已经通过" in text and
      "本任务和本清单本身不修改 GUI，不开放一键入口" in text)
compile(source, str(TOOL), "exec")
check("TOOL_COMPILES", True)
check("TOOL_HOME_FIELDS", all(token in source for token in (
    "def collect_home_sandboxie", '"install_detected"', '"start_exe_present"',
    '"sbieini_exe_present"', '"sandboxie_version"', '"acceptance_passed": False',
)))
check("TOOL_SIMULATION_GUARD", "home_probe is not None or windows is None" in source and
      "sandboxie_backend.preflight" in source)

env = os.environ.copy()
env.update({"USENV_DRY_RUN": "1", "USENV_PROBE_LIVE": "0", "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"})
proc = subprocess.run([sys.executable, str(TOOL), "--selftest"], cwd=USENV, env=env,
                      capture_output=True, text=True, encoding="utf-8", errors="strict",
                      timeout=120, check=False)
output = (proc.stdout or "") + (proc.stderr or "")
print("SELFTEST_OUTPUT_BEGIN")
print(output, end="" if output.endswith("\n") else "\n")
print("SELFTEST_OUTPUT_END")
check("SELFTEST_RC_ZERO", proc.returncode == 0)
check("SELFTEST_EXTENDED_7_OF_7", all(token in output for token in (
    "[6/7] OK", "[7/7] OK", "家庭版扩展自测通过 2/2（累计 7/7；仅合成探针）",
)))
check("SELFTEST_LEGACY_COMPAT", "dry-run 自测通过 5/5" in output)

protected = [
    "us-env/us_env/apply.py", "us-env/us_env/home_isolation.py",
    "us-env/us_env/sandboxie_backend.py", "us-env/us_env/gui.py",
    "us-env/REAL_MACHINE_CHECKLIST.md", "us-env/DESIGN_V01.md", "us-env/DESIGN_V02.md",
    "us-env/DESIGN_V02_ROUND3.md", "us-env/DESIGN_V04_HOME_ISOLATION.md", "agent-hub",
]
diff = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", *protected], cwd=ROOT,
                      capture_output=True, check=False)
check("PROTECTED_PATHS_UNCHANGED", diff.returncode == 0)

print(f"SUMMARY={checks - len(failures)}/{checks} PASS · failures={len(failures)}")
print(f"REPLAY_PLATFORM={platform.system()}")
print("REAL_MACHINE_EXECUTED=False（仅文档静态核验、合成探针 selftest 与 git diff）")
if failures:
    print("FAILED=" + ",".join(failures))
    raise SystemExit(1)
print("CHECKLIST_VERIFY=PASS")
