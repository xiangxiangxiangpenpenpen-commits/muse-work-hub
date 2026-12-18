#!/usr/bin/env python3
"""独立复核 WorkBuddy sandbox-feasibility-review；固定历史提交，全程只读/离线。"""

from __future__ import annotations

import difflib
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
USENV = ROOT / "us-env"
REVIEW_COMMIT = "3cbfb37"
ORIGINAL_COMMIT = "85084db"
CLAIM_COMMIT = "7862067"
WORDING_COMMIT = "22822ea"
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
sys.dont_write_bytecode = True
failures: list[str] = []


def lf(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def sha(data: bytes) -> str:
    return hashlib.sha256(lf(data)).hexdigest()


def git_bytes(commit: str, path: str) -> bytes:
    return subprocess.run(
        ["git", "show", f"{commit}:{path}"], cwd=ROOT,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True,
    ).stdout


def git_text(commit: str, path: str) -> str:
    return lf(git_bytes(commit, path)).decode("utf-8")


def current_text(path: str) -> str:
    return lf((ROOT / path).read_bytes()).decode("utf-8")


def changed_files(commit: str) -> set[str]:
    proc = subprocess.run(
        ["git", "diff-tree", "--no-commit-id", "--name-only", "-r", commit],
        cwd=ROOT, env=ENV, capture_output=True, text=True, check=True,
    )
    return {line for line in proc.stdout.splitlines() if line}


def check(name: str, condition: bool, detail: str = "") -> None:
    suffix = f" · {detail}" if detail else ""
    print(f"CHECK {name} {'PASS' if condition else 'FAIL'}{suffix}")
    if not condition:
        failures.append(name)


def run(command: list[str], cwd: Path = ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, cwd=cwd, env=ENV, capture_output=True, text=True)


def print_process(label: str, proc: subprocess.CompletedProcess[str]) -> None:
    print(f"\n$ {label}\nRC={proc.returncode}")
    if proc.stdout:
        print("STDOUT:")
        print(proc.stdout, end="" if proc.stdout.endswith("\n") else "\n")
    if proc.stderr:
        print("STDERR:")
        print(proc.stderr, end="" if proc.stderr.endswith("\n") else "\n")


def print_hash(label: str, data: bytes) -> None:
    normalized = lf(data)
    print(f"LF_SHA256 {label} {sha(data)} · bytes={len(normalized)} · lines={len(normalized.splitlines())}")


print("SANDBOX_FEAS_REVIEW_REPLAY · third-party review of WorkBuddy review")
print(f"ROOT={ROOT}")
print(f"PLATFORM={sys.platform} · OS_NAME={os.name} · PYTHON={sys.version.split()[0]}")
print("WINDOWS_REPLAY=NOT_RUN · Linux 仅做固定提交、静态证据和离线自测；不冒充 Windows 实跑")
print("NETWORK=NOT_USED · SYSTEM_CHANGES=NONE · REVIEWED_FILES=READ_ONLY")

print("\n== 1. 原豆包交付两笔提交的禁改范围 ==")
expected_claim = {
    "tasks/2026-12-18-doubao-sandbox-edition-feasibility.claim.json",
    "tasks/2026-12-18-doubao-sandbox-edition-feasibility.md",
}
expected_delivery = {
    "results/2026-12-18-doubao-sandbox-edition-feasibility.md",
    "results/2026-12-18-doubao-sandbox-edition-feasibility.result.md",
    "results/2026-12-18-doubao-sandbox-edition-feasibility.review.md",
    "results/INDEX.md",
    "results/evidence/2026-12-18-doubao-sandbox-edition-feasibility-scope-check.txt",
    "status.html",
    "tasks/2026-12-18-doubao-sandbox-edition-feasibility.claim.json",
    "tasks/2026-12-18-doubao-sandbox-edition-feasibility.md",
}
for commit, expected in ((CLAIM_COMMIT, expected_claim), (ORIGINAL_COMMIT, expected_delivery)):
    actual = changed_files(commit)
    print(f"COMMIT={commit} FILES={len(actual)}")
    for path in sorted(actual):
        print(f"  {path}")
    check(f"{commit} exact delivery scope", actual == expected)

def forbidden(path: str) -> bool:
    PureName = path.rsplit("/", 1)[-1]
    return (
        path.startswith("agent-hub/")
        or PureName.startswith("DESIGN_V02") and PureName.endswith(".md")
        or PureName == "REQUIREMENTS_V01.md"
        or PureName in {"preflight.py", "sandbox_spec.py", "apply.py"}
    )

all_original_paths = changed_files(CLAIM_COMMIT) | changed_files(ORIGINAL_COMMIT)
violations = sorted(path for path in all_original_paths if forbidden(path))
print(f"FORBIDDEN_SCOPE_DIFF={violations or 'NONE'}")
check("WorkBuddy 零禁改声明", not violations)

print("\n== 2. 被评 WorkBuddy 文件及独立评审段保持原样 ==")
wb_files = {
    "results/2026-12-18-workbuddy-sandbox-feasibility-review.result.md":
        "926046bc69e275b7111a07be60e1828ea7c3dd93cc709715bf7684d9d0acc6b7",
    "results/2026-12-18-workbuddy-sandbox-feasibility-review.review.md":
        "1bf51c262d25bcfabaaa5140b67f44a249de1528382371cc7f5172e1a56c28c2",
}
for path, expected_hash in wb_files.items():
    historical = git_bytes(REVIEW_COMMIT, path)
    current = (ROOT / path).read_bytes()
    print_hash(f"{REVIEW_COMMIT}:{path}", historical)
    check(f"{path} 当前仍等于评审时版本", lf(historical) == lf(current))
    check(f"{path} LF 哈希锁定", sha(historical) == expected_hash)

embedded_path = "results/2026-12-18-doubao-sandbox-edition-feasibility.review.md"
historical_embedded = git_text(REVIEW_COMMIT, embedded_path)
current_embedded = current_text(embedded_path)
heading_re = re.compile(r"^## 独立评审\s*$", re.MULTILINE)
historical_heading = heading_re.search(historical_embedded)
current_heading = heading_re.search(current_embedded)
check("评审时及当前均有精确独立评审标题", historical_heading is not None and current_heading is not None)
assert historical_heading is not None and current_heading is not None
historical_section = historical_embedded[historical_heading.end():]
current_section = current_embedded[current_heading.end():]
check("22822ea 未倒改 WorkBuddy 独立评审段", historical_section == current_section)
check("独立评审署名与 VERDICT 齐全",
      "评审人：第三方（WorkBuddy" in historical_section
      and "VERDICT: PASS · 总分 39 / 40" in historical_section)

print("\n== 3. 22822ea 措辞修订与当时 GUI 现状 ==")
body_path = "results/2026-12-18-doubao-sandbox-edition-feasibility.md"
original_body = git_text(ORIGINAL_COMMIT, body_path)
revised_body = git_text(WORDING_COMMIT, body_path)
old_lines = [
    "- **D 第一**：当前最大风险不是“没有沙箱”，而是真实代理、DNS 防泄漏和失败恢复尚未形成完整真机验收。先关闭/禁用未实现的 Sandbox 入口并收缩宣传口径，避免把隔离能力当成已交付。",
    "1. 不提供“敏感程序已进入隔离沙箱”的入口或文案；已有未实现入口应禁用并说明原因，不能点击后伪造成功。",
]
new_lines = [
    "- **D 第一**：当前最大风险不是“没有沙箱”，而是真实代理、DNS 防泄漏和失败恢复尚未形成完整真机验收。保持当前无 Sandbox 入口的交付范围；若后续加入未实现入口，必须默认禁用并说明原因，避免把隔离能力当成已交付。",
    "1. 不提供“敏感程序已进入隔离沙箱”的入口或文案；当前 GUI 没有 Sandbox 入口，若后续加入未实现的沙箱入口，必须默认禁用并说明原因，不能点击后伪造成功。",
]
diff = list(difflib.unified_diff(original_body.splitlines(), revised_body.splitlines(), lineterm=""))
removed = [line[1:] for line in diff if line.startswith("-") and not line.startswith("---")]
added = [line[1:] for line in diff if line.startswith("+") and not line.startswith("+++")]
print("WORDING_DIFF:")
for line in diff:
    if line.startswith(("-", "+")) and not line.startswith(("---", "+++")):
        print(line)
check("正文仅两处前瞻措辞替换", removed == old_lines and added == new_lines)
check("当前正文保持 22822ea 修订", current_text(body_path) == revised_body)
check("22822ea 只修改正文和原 review", changed_files(WORDING_COMMIT) == {body_path, embedded_path})
for path, expected in ((body_path, "2\t2\t"), (embedded_path, "4\t0\t")):
    proc = run(["git", "diff", "--numstat", REVIEW_COMMIT, WORDING_COMMIT, "--", path])
    check(f"22822ea {path} 变更量 {expected.strip()}", proc.returncode == 0 and proc.stdout.startswith(expected), proc.stdout.strip())

broad_re = re.compile(r"sandbox|沙箱|隔离", re.IGNORECASE)
literal_re = re.compile(r"sandbox|沙箱", re.IGNORECASE)
for commit in (REVIEW_COMMIT, WORDING_COMMIT):
    gui = git_text(commit, "us-env/us_env/gui.py")
    matches = [(number, line.strip()) for number, line in enumerate(gui.splitlines(), 1) if broad_re.search(line)]
    print(f"GUI_BROAD_GREP {commit} matches={len(matches)}")
    check(f"{commit} 时 WorkBuddy GUI 零命中声明属实", not matches)
current_gui = current_text("us-env/us_env/gui.py")
current_broad = [(n, l.strip()) for n, l in enumerate(current_gui.splitlines(), 1) if broad_re.search(l)]
current_literal = [(n, l.strip()) for n, l in enumerate(current_gui.splitlines(), 1) if literal_re.search(l)]
print(f"GUI_CURRENT_BROAD_MATCHES={len(current_broad)} · 后续版本已出现‘纯净隔离’等文案，不能倒推旧评审零命中为假")
print(f"GUI_CURRENT_LITERAL_SANDBOX_MATCHES={len(current_literal)}")
check("当前源码仍无 Sandbox/沙箱字面入口", not current_literal)

print("\n== 4. preflight 历史行号、SKU 闸门与 UNKNOWN 失败关闭 ==")
preflight_path = "us-env/us_env/preflight.py"
preflight_historical = git_text(REVIEW_COMMIT, preflight_path).splitlines()
line_expectations = {
    135: '"proxy_path": "UNKNOWN"',
    221: "SKU 4=Pro、6=Enterprise",
    222: "sku in {4, 6}",
    363: '_add_error(report, "UNSUPPORTED_EDITION")',
    652: 'report["proxy_path"] == forced["proxy_path"] == "UNKNOWN"',
    654: "[12/12] OK proxy_path 固定 UNKNOWN",
}
for number, fragment in line_expectations.items():
    actual = preflight_historical[number - 1]
    print(f"PREFLIGHT {REVIEW_COMMIT}:{number}: {actual.strip()}")
    check(f"preflight 历史行 {number} 引用准确", fragment in actual)
sys.path.insert(0, str(USENV))
from us_env import preflight as pf  # noqa: E402

supported_cases = [
    ("Microsoft Windows 11 Pro", "26200", 4, True),
    ("Microsoft Windows 11 Enterprise", "26200", 6, True),
    ("Microsoft Windows 11 Home", "26200", 101, False),
    ("Microsoft Windows 11 Pro N", "26200", 49, False),
    ("Microsoft Windows 11 Pro for Workstations", "26200", 161, False),
    ("Windows Server 2025", "26200", 7, False),
    ("Microsoft Windows 11 Pro", "21999", 4, False),
    ("Microsoft Windows 10 Pro", "19045", 4, False),
]
for caption, build, sku, expected in supported_cases:
    actual = pf._supported_os(caption, build, sku)
    print(f"SUPPORTED_OS caption={caption!r} build={build} sku={sku} => {actual}")
    check(f"SKU 闸门 {caption}/{build}/{sku}", actual is expected)
previous_dry_run = os.environ.get("USENV_DRY_RUN")
os.environ["USENV_DRY_RUN"] = "1"
try:
    forced = pf.preflight(None, platform="nt")
finally:
    if previous_dry_run is None:
        os.environ.pop("USENV_DRY_RUN", None)
    else:
        os.environ["USENV_DRY_RUN"] = previous_dry_run
print(f"FORCED_DRY_RUN ok={forced['ok']} proxy_path={forced['proxy_path']} errors={forced['errors']}")
check("UNKNOWN 在 networking=True 下失败关闭",
      forced["ok"] is False and forced["proxy_path"] == "UNKNOWN"
      and forced["errors"] == ["PROXY_PATH_UNKNOWN", "DRY_RUN"])
preflight_test = run([sys.executable, "us_env/preflight.py"], cwd=USENV)
print_process("offline preflight selftest", preflight_test)
check("preflight 12/12 离线自测", preflight_test.returncode == 0
      and "preflight 自测通过 12/12" in preflight_test.stdout)

print("\n== 5. sandbox_spec 能力对应及离线自测 ==")
sandbox_path = "us-env/us_env/sandbox_spec.py"
sandbox_source = git_text(REVIEW_COMMIT, sandbox_path)
for fragment in (
    "def validate_spec(", "def _xml_text(", "def _check_roundtrip(",
    "def _rename_noreplace(", "def _link_noreplace(", "原子改名且绝不覆盖",
    "def generate_wsb(", "PROXY_PATH_NOT_VERIFIED",
):
    check(f"sandbox_spec 能力 {fragment}", fragment in sandbox_source)
sandbox_test = run([sys.executable, "us_env/sandbox_spec.py"], cwd=USENV)
print_process("offline sandbox_spec selftest", sandbox_test)
check("sandbox_spec 12/12 离线自测", sandbox_test.returncode == 0
      and "sandbox_spec 自测通过 12/12" in sandbox_test.stdout)

print("\n== 6. 七项清单：语义对应属实，‘逐字一致’不属实 ==")
checklist_path = "us-env/REAL_MACHINE_CHECKLIST.md"
checklist = git_text(REVIEW_COMMIT, checklist_path)
actual_titles = [match.group(2) for match in re.finditer(r"^## ([1-7])\. (.+)$", checklist, re.MULTILINE)]
expected_titles = [
    "管理员 apply / restore",
    "断网 / 命令失败回滚",
    "重启后恢复",
    "Clash TUN 联调",
    "TCP / UDP 53 实测",
    "DoH 443 实测",
    "独立 DNS 归属探针",
]
short_titles = [
    "管理员 apply/restore",
    "失败回滚",
    "重启恢复",
    "Clash TUN",
    "TCP/UDP 53",
    "DoH 443",
    "独立 DNS 归属探针",
]
check("清单七项标题及顺序固定", actual_titles == expected_titles, repr(actual_titles))
check("豆包申报确为七个缩略标签", "、".join(short_titles) in original_body)
exact = [short == actual for short, actual in zip(short_titles, actual_titles)]
normalize_space = lambda value: re.sub(r"\s+", "", value)
space_normalized = [normalize_space(short) == normalize_space(actual)
                    for short, actual in zip(short_titles, actual_titles)]
for index, (short, actual, verbatim, space_same) in enumerate(
        zip(short_titles, actual_titles, exact, space_normalized), 1):
    print(f"ITEM {index} SHORT={short!r} · ACTUAL={actual!r} · VERBATIM={verbatim} · IGNORE_SPACE={space_same}")
check("七项语义与顺序一一对应", len(short_titles) == len(actual_titles) == 7)
check("WorkBuddy‘逐字一致’声明存在六处字面差异",
      exact == [False, False, False, False, False, False, True])
check("忽略空格后仍仅第 1、7 项相同",
      space_normalized == [True, False, False, False, False, False, True])
print("ADJUDICATION=部分不属实：七项语义/顺序对应完整，但不能称为标题逐字一致；属评审精确性误差，不是验收项缺失")

print("\n== 7. 诊断证据、设计章节与原范围检查实存 ==")
diagnosis_path = "results/evidence/2026-12-18-workbuddy-user-machine-diagnosis.md"
diagnosis = git_bytes(REVIEW_COMMIT, diagnosis_path)
diagnosis_text = lf(diagnosis).decode("utf-8")
print_hash(diagnosis_path, diagnosis)
for fragment in ("家庭版", "26200", "UNSUPPORTED_EDITION", "真实 DNS 泄漏存在"):
    check(f"诊断证据包含 {fragment}", fragment in diagnosis_text)
check("当前诊断证据未被后续改写", lf(diagnosis) == lf((ROOT / diagnosis_path).read_bytes()))
design = git_text(REVIEW_COMMIT, "us-env/DESIGN_V02_ROUND3.md")
design_sections = re.findall(r"^## ([1-7])\. ", design, re.MULTILINE)
check("DESIGN_V02_ROUND3 §1–§7 实存", design_sections == list("1234567"), repr(design_sections))
scope_path = "results/evidence/2026-12-18-doubao-sandbox-edition-feasibility-scope-check.txt"
scope = git_text(ORIGINAL_COMMIT, scope_path)
for fragment in ("FOUR_ROUTES=PASS", "FOUR_DIMENSIONS=PASS", "RECOMMENDATION=PASS",
                 "OWNER_DECISION=PASS", "PENDING_FACTS=PASS", "FORBIDDEN_SCOPE_DIFF=NONE"):
    check(f"原范围证据 {fragment}", fragment in scope)
print_hash(scope_path, git_bytes(ORIGINAL_COMMIT, scope_path))

print("\n== 8. 四套既有直接回归：gui / apply / dns / verify_v01 ==")
regressions = [
    ("gui", [sys.executable, "-m", "us_env.gui", "--selftest"], "自检通过：6/6"),
    ("apply", [sys.executable, "-m", "us_env.apply", "--selftest"], "自测通过 9/9"),
    ("dns", [sys.executable, "-m", "us_env.dns", "--selftest"], "自测通过 9/9"),
    ("verify_v01", [sys.executable, "tools/verify_v01.py"], "FAIL 0"),
]
for name, command, marker_text in regressions:
    proc = run(command, cwd=USENV)
    print_process(f"direct regression {name}", proc)
    check(f"direct {name} rc=0 and marker", proc.returncode == 0 and marker_text in proc.stdout, marker_text)

print(f"\nSANDBOX_FEAS_REVIEW_REPLAY {'PASS' if not failures else 'FAIL'} · failures={len(failures)}")
print("REPLAY_CONCLUSION=WorkBuddy 核心核验大体属实；七项标题‘逐字一致’为轻微过度声明；Windows 原生操作未在 Linux 复跑")
if failures:
    print("FAILED=" + ", ".join(failures))
    sys.exit(1)
