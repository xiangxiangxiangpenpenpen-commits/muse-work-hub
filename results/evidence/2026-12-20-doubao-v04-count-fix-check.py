#!/usr/bin/env python3
"""DESIGN_V04 R1/R2 与五项计数返工校验；不联网、不修改系统。"""
from pathlib import Path
import difflib
import subprocess

ROOT = Path(__file__).resolve().parents[2]
REL = "us-env/DESIGN_V04_HOME_ISOLATION.md"
DOC = ROOT / REL
BASE = "21d950e"
TASK_BASE = "ccce157"
checks = []


def check(name, condition):
    checks.append((name, bool(condition)))


def section(text, number):
    marker = f"## {number}."
    start = text.index(marker)
    end = text.find("\n## ", start + len(marker))
    return text[start:] if end < 0 else text[start:end + 1]


def git_lines(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                          check=True).stdout.splitlines()


current = DOC.read_text(encoding="utf-8")
base = subprocess.run(["git", "show", f"{BASE}:{REL}"], cwd=ROOT,
                      check=True, capture_output=True).stdout.decode("utf-8")
r2_start = current.index("**部署前人工只读核实清单（R2 门禁）**")
r2_end = current.index("### 1.2 日常唯一动作", r2_start)
r2 = current[r2_start:r2_end]
r1_start = current.index("**闭路径配置是必需实现项（R1）**")
r1_end = current.index("### 5.3 网络与来宾验证", r1_start)
r1 = current[r1_start:r1_end]
new_canary = "3. 日常浏览器目录与合成个人文件的拒绝读取；宿主不可写与沙箱虚拟化写入分别验证。验收前提是 §5.2 的 `ClosedFilePath` / `ClosedKeyPath` 闭路径配置已生效；配置缺失导致读取成功应判为实施缺陷，不是 Sandboxie 能力不足。"
old_canary = "3. 日常浏览器目录与合成个人文件的拒绝读取；宿主不可写与沙箱虚拟化写入分别验证。"
reconstructed = current[:r2_start] + current[r2_end:]
r1_start = reconstructed.index("**闭路径配置是必需实现项（R1）**")
r1_end = reconstructed.index("### 5.3 网络与来宾验证", r1_start)
reconstructed = reconstructed[:r1_start] + reconstructed[r1_end:]
reconstructed = reconstructed.replace(new_canary, old_canary, 1)
check("ONLY_THREE_INTENTED_EDITS", reconstructed == base)
check("R1_EXACT_OFFICIAL_QUOTE", "Sandboxie does not typically prevent the exfiltration of user data by processes running under its supervision without advanced configuration, as the default file and registry access scheme is Allow Read to anything except when the user specified a particular path to be closed. However, by careful configuration of the ClosedFilePath and ClosedKeyPath settings, you can achieve this goal as well." in r1)
check("R1_DEFAULT_ALLOW_READ", "默认并不是个人数据拒绝读取边界" in r1)
check("R1_CLOSED_FILE_REQUIRED", "显式配置 `ClosedFilePath`" in r1)
check("R1_CLOSED_KEY_REQUIRED", "`ClosedKeyPath`" in r1)
check("R1_BROWSER_USER_DATA", "日常 Chrome / Edge User Data" in r1)
check("R1_PERSONAL_DIRECTORIES", "个人目录" in r1)
check("R1_NO_GUESSED_KEYS", "不凭名称猜测" in r1)
check("R1_NOT_ABSOLUTE", "不是绝对防泄漏承诺" in r1 and "内核或驱动漏洞" in r1)
check("R1_CANARY_PREREQUISITE", new_canary in current)
check("R1_CANARY_IMPLEMENTATION_DEFECT", "配置缺失导致读取成功应判为实施缺陷" in current)
for number in (0, 2, 3, 4, 6, 7, 8, 10, 11, 12):
    check(f"SECTION_{number}_UNCHANGED", section(current, number) == section(base, number))
check("R2_IN_SECTION_1_1", section(current, 1).find("### 1.1") < section(current, 1).find("R2 门禁") < section(current, 1).find("### 1.2"))
check("R2_READ_ONLY", "人工只读核实清单" in r2 and "不安装、不联网下载、不修改系统" in r2)
fields = ("Windows build", "Sandboxie 版本与许可层级", "驱动签名", "服务与驱动状态", "Chrome / Edge 版本")
for field in fields:
    check("R2_FIELD_" + field.upper().replace(" ", "_").replace("/", "_"), field in r2)
check("R2_UNKNOWN_GATE", "任一必需项 UNKNOWN，一键入口保持未交付" in r2)
rows = [line for line in r2.splitlines() if line.startswith("| ")][1:]
check("R2_ALL_CONFIRM_REQUIRED", len(rows) == 5 and len(fields) == 5 and "五项均“可确认”后才允许" in r2)
check("R2_NO_SIX_ITEM_CLAIM", "六项" not in r2)
check("R2_MANUAL_NOT_DAILY", "部署前人工门禁，不是日常一键动作" in r2)
check("R2_NO_PRO_DEPENDENCY", "不重新引入专业版、Windows Sandbox 或 Hyper-V" in r2)
check("R2_NO_LICENSE_ASSUMPTION", "不预填未经本机核实的版本号或许可结论" in r2)
check("R2_STABLE_OFFICIAL_CANDIDATE", "官方稳定渠道候选" in r2)
check("R2_NO_DOWNLOAD_COMMAND", all(word not in r2 for word in ("curl ", "wget ", "Invoke-WebRequest", "Start-BitsTransfer")))
check("R2_NO_INSTALL_COMMAND", all(word not in r2 for word in ("msiexec", "winget install", "choco install")))
check("NO_PRODUCT_CODE_CHANGED_THIS_TASK", git_lines("diff", "--name-only", TASK_BASE, "--", "us-env/us_env", "us-env/tools") == [])
changed = git_lines("diff", "--name-only", TASK_BASE, "--", "us-env")
check("ONLY_DESIGN_CHANGED_THIS_TASK", changed == [REL])
prior_result = ROOT / "results/2026-12-20-doubao-design-v04-r1-r2.result.md"
prior_base = subprocess.run(["git", "show", f"{TASK_BASE}:{prior_result.relative_to(ROOT).as_posix()}"], cwd=ROOT,
                            check=True, capture_output=True).stdout.decode("utf-8")
prior_current = prior_result.read_text(encoding="utf-8")
check("PRIOR_RESULT_PREFIX_PRESERVED", prior_current.startswith(prior_base))
check("PRIOR_RESULT_APPEND_ONLY", subprocess.run(["git", "diff", "--numstat", TASK_BASE, "--", prior_result.relative_to(ROOT).as_posix()], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()[1] == "0")
check("NO_CONFLICT_MARKERS", not any(line.startswith(("<<<<<<<", "=======", ">>>>>>>")) for line in current.splitlines()))
check("SINGLE_H1", sum(line.startswith("# ") for line in current.splitlines()) == 1)
for name, passed in checks:
    print(f"CHECK {name}={'PASS' if passed else 'FAIL'}")
print(f"SUMMARY={sum(p for _, p in checks)}/{len(checks)} PASS · failures={sum(not p for _, p in checks)}")
print("PLATFORM=offline-documentation-check · no network · no system mutation")
if not all(p for _, p in checks):
    diff = "\n".join(difflib.unified_diff(base.splitlines(), reconstructed.splitlines(), lineterm=""))
    if diff:
        print(diff[:4000])
    raise SystemExit(1)
