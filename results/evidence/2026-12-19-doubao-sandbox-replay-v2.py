#!/usr/bin/env python3
"""沙箱可行性重放器 v2：合法纯追加兼容、verify_v01 平台守卫；全程只读/离线。"""

from __future__ import annotations

import difflib
import hashlib
import os
from pathlib import Path
import platform
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
USENV = ROOT / "us-env"
REVIEW_COMMIT = "3cbfb37"
ORIGINAL_COMMIT = "85084db"
CLAIM_COMMIT = "7862067"
WORDING_COMMIT = "22822ea"
ENV = dict(
    os.environ,
    PYTHONDONTWRITEBYTECODE="1",
    PYTHONIOENCODING="utf-8",
)
sys.dont_write_bytecode = True
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8", errors="replace")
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
        cwd=ROOT, env=ENV, capture_output=True, text=True,
        encoding="utf-8", errors="replace", check=True,
    )
    return {line for line in proc.stdout.splitlines() if line}


def check(name: str, condition: bool, detail: str = "") -> None:
    suffix = f" · {detail}" if detail else ""
    print(f"CHECK {name} {'PASS' if condition else 'FAIL'}{suffix}")
    if not condition:
        failures.append(name)


def run(command: list[str], cwd: Path = ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command, cwd=cwd, env=ENV, capture_output=True,
        text=True, encoding="utf-8", errors="replace",
    )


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


def is_lf_append_only(historical: str, current: str) -> bool:
    """严格行级追加：等值、空历史、换行开头追加或历史以 LF 结尾时通过。"""
    historical_lf = lf(historical.encode("utf-8"))
    current_lf = lf(current.encode("utf-8"))
    if not current_lf.startswith(historical_lf):
        return False
    remainder = current_lf[len(historical_lf):]
    return (not historical_lf or not remainder or remainder.startswith(b"\n")
            or historical_lf.endswith(b"\n"))


def expected_verify_v01(system: str) -> tuple[int, int, int] | None:
    """Windows 的 tkinter 为已知 SKIP；Linux 全通过；其它平台不显式放行。"""
    normalized = system.strip().lower()
    if normalized == "windows":
        return (7, 1, 0)
    if normalized == "linux":
        return (8, 0, 0)
    return None


def parse_verify_v01(stdout: str) -> tuple[int, int, int] | None:
    match = re.search(r"汇总：PASS\s+(\d+)\s+/\s+SKIP\s+(\d+)\s+/\s+FAIL\s+(\d+)", stdout)
    return tuple(int(value) for value in match.groups()) if match else None


def verify_v01_matches_platform(stdout: str, system: str) -> bool:
    actual = parse_verify_v01(stdout)
    expected = expected_verify_v01(system)
    return actual is not None and expected is not None and actual == expected and actual[2] == 0


print("SANDBOX_REPLAY_V2 · append-only history + platform-guarded verify_v01")
print(f"ROOT={ROOT}")
print(f"PLATFORM={platform.system()} · SYS_PLATFORM={sys.platform} · OS_NAME={os.name} · PYTHON={sys.version.split()[0]}")
print("WINDOWS_REPLAY=NOT_CLAIMED · 当前进程只申报实际平台；mock 平台夹具不冒充 Windows 实跑")
print("NETWORK=NOT_USED · SYSTEM_CHANGES=NONE · REVIEWED_FILES=READ_ONLY")
print("HASH_POLICY=所有 SHA-256 均先执行 CRLF/CR -> LF 归一化")

print("\n== 0. 十二项边界夹具：严格行级纯追加与平台守卫 ==")
base_section = "评审人：第三方（WorkBuddy）\nVERDICT: PASS · 总分 39 / 40\n结论：原评审段。\n"
correction_note = "\n### 更正注记\n接受评分 39→38，原段不变。\n"
legal_append_crlf = base_section.replace("\n", "\r\n") + correction_note
deleted_history = base_section.replace("结论：原评审段。\n", "") + correction_note
rewritten_history = base_section.replace("39 / 40", "38 / 40") + correction_note
check("FIXTURE 合法追加（含 CRLF/LF 混合）通过",
      is_lf_append_only(base_section, legal_append_crlf))
check("FIXTURE 删改原段 FAIL",
      not is_lf_append_only(base_section, deleted_history))
check("FIXTURE 倒写历史 VERDICT FAIL",
      not is_lf_append_only(base_section, rewritten_history))
windows_summary = "汇总：PASS 7 / SKIP 1 / FAIL 0（共 8 项）"
linux_summary = "汇总：PASS 8 / SKIP 0 / FAIL 0（共 8 项）"
windows_fail_summary = "汇总：PASS 7 / SKIP 0 / FAIL 1（共 8 项）"
linux_fail_summary = "汇总：PASS 7 / SKIP 0 / FAIL 1（共 8 项）"
check("FIXTURE Windows 口径守卫生效",
      verify_v01_matches_platform(windows_summary, "Windows")
      and not verify_v01_matches_platform(linux_summary, "Windows")
      and not verify_v01_matches_platform(windows_fail_summary, "Windows"))
check("FIXTURE Linux 口径守卫生效",
      verify_v01_matches_platform(linux_summary, "Linux")
      and not verify_v01_matches_platform(windows_summary, "Linux")
      and not verify_v01_matches_platform(linux_fail_summary, "Linux"))
inline_history = "VERDICT: PASS · 总分 39 / 40"
inline_current = inline_history + "，已复核下调为 38 / 40"
check("FIXTURE 06 末行行内续写拒绝",
      not is_lf_append_only(inline_history, inline_current))
check("FIXTURE 07 等值通过",
      is_lf_append_only(inline_history, inline_history))
newline_append = inline_history + "\n### 更正注记\n接受评分调整，原行不变。\n"
check("FIXTURE 08 换行开头合法追加通过",
      is_lf_append_only(inline_history, newline_append))
check("FIXTURE 09 历史段为空通过",
      is_lf_append_only("", "直接内容，不要求换行开头。"))
mixed_history = "评审人：第三方（WorkBuddy）\r\nVERDICT: PASS · 总分 39 / 40"
mixed_legal = "评审人：第三方（WorkBuddy）\nVERDICT: PASS · 总分 39 / 40\r\n### 更正注记\n"
mixed_inline = "评审人：第三方（WorkBuddy）\nVERDICT: PASS · 总分 39 / 40，行内续写"
check("FIXTURE 10 CRLF/LF 混合行为不回归",
      is_lf_append_only(mixed_history, mixed_legal)
      and not is_lf_append_only(mixed_history, mixed_inline))
trailing_lf_history = "评审人：第三方\nVERDICT: PASS · 总分 39 / 40\n"
trailing_lf_append = trailing_lf_history + "### 更正注记\n接受评分调整，原段不变。\n"
trailing_lf_inline = trailing_lf_history.replace(
    "总分 39 / 40\n", "总分 39 / 40，行内续写\n")
check("FIXTURE 11 历史带尾换行直接追加新行通过",
      is_lf_append_only(trailing_lf_history, trailing_lf_append))
check("FIXTURE 12 尾换行历史末行行内续写拒绝",
      not is_lf_append_only(trailing_lf_history, trailing_lf_inline))
print(f"EXPECTED_CURRENT_PLATFORM={expected_verify_v01(platform.system())}")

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
    pure_name = path.rsplit("/", 1)[-1]
    return (
        path.startswith("agent-hub/")
        or pure_name.startswith("DESIGN_V02") and pure_name.endswith(".md")
        or pure_name == "REQUIREMENTS_V01.md"
        or pure_name in {"preflight.py", "sandbox_spec.py", "apply.py"}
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
append_only = is_lf_append_only(historical_section, current_section)
check("22822ea 未倒改 WorkBuddy 独立评审段（LF 前缀比较）", append_only,
      f"historical_chars={len(historical_section)} current_chars={len(current_section)} appended_chars={len(current_section) - len(historical_section)}")
check("独立评审署名与 VERDICT 齐全",
      "评审人：第三方（WorkBuddy" in historical_section
      and "VERDICT: PASS · 总分 39 / 40" in historical_section)
print("HISTORY_POLICY=历史段须为当前段 LF 前缀；余量为空/以换行开头、历史为空或以换行结尾时合法，历史行内续写/删改/倒写均失败")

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
]
for name, command, marker_text in regressions:
    proc = run(command, cwd=USENV)
    print_process(f"direct regression {name}", proc)
    check(f"direct {name} rc=0 and marker", proc.returncode == 0 and marker_text in proc.stdout, marker_text)
verify = run([sys.executable, "tools/verify_v01.py"], cwd=USENV)
print_process("direct regression verify_v01", verify)
actual_summary = parse_verify_v01(verify.stdout)
expected_summary = expected_verify_v01(platform.system())
check("direct verify_v01 rc=0 and platform summary",
      verify.returncode == 0 and verify_v01_matches_platform(verify.stdout, platform.system()),
      f"actual={actual_summary} expected={expected_summary} platform={platform.system()}")

print(f"\nSANDBOX_REPLAY_V2 {'PASS' if not failures else 'FAIL'} · failures={len(failures)}")
print("REPLAY_CONCLUSION=旧断言已按同等强度重建；合法纯追加兼容、删改/倒写拒绝，verify_v01 平台口径显式且 FAIL 必须为零")
if failures:
    print("FAILED=" + ", ".join(failures))
    sys.exit(1)
