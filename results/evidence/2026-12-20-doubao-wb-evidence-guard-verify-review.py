#!/usr/bin/env python3
"""交叉复核 WorkBuddy Windows 双绿验收；固定 Git blob，只读且平台 fail-closed。"""
from pathlib import Path
import hashlib
import platform
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
DELIVERY = "6395df4"
WINDOWS_ROUND = "76b8580"
PRE_DELIVERY = "9af0a28"
PATH_FIX = "8744d08"
SCRIPT_REL = "results/evidence/2026-12-20-doubao-v04-checker-windows-fix-check.py"
CHECKER_REL = "results/evidence/2026-12-20-doubao-v04-count-fix-check.py"
LINUX_REL = "results/evidence/2026-12-20-doubao-v04-evidence-guard-check.txt"
CRLF_REL = "results/evidence/2026-12-20-doubao-v04-evidence-guard-crlf-check.txt"
OLD_WINDOWS_REL = "results/evidence/2026-12-20-workbuddy-v04-checker-windows-fix-windows-verify.txt"
WINDOWS_REL = "results/evidence/2026-12-20-workbuddy-v04-evidence-guard-windows-verify.txt"
REVIEW_REL = "results/2026-12-20-doubao-v04-evidence-guard.review.md"
PATH_REVIEW_REL = "results/2026-12-20-doubao-v04-checker-windows-fix.review.md"
HOME_REVIEW_REL = "results/2026-12-20-doubao-home-isolation-design.review.md"
checks = []


def git_bytes(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True).stdout


def blob(commit, rel):
    return git_bytes("show", f"{commit}:{rel}")


def text(commit, rel):
    return blob(commit, rel).decode("utf-8").replace("\r\n", "\n")


def lf_sha(data):
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def check(name, condition):
    checks.append((name, bool(condition)))


expected_scope = {
    "results/2026-12-20-doubao-home-isolation-design.review.md",
    "results/2026-12-20-doubao-v04-checker-windows-fix.review.md",
    "results/2026-12-20-doubao-v04-evidence-guard.result.md",
    "results/2026-12-20-doubao-v04-evidence-guard.review.md",
    "results/INDEX.md",
    SCRIPT_REL,
    LINUX_REL,
    CRLF_REL,
    "status.html",
    "tasks/2026-12-20-doubao-v04-evidence-guard.md",
}
actual_scope = git_bytes("diff-tree", "--no-commit-id", "--name-only", "-r", DELIVERY).decode().splitlines()
check("DELIVERY_SCOPE_EXACT_10", len(actual_scope) == 10 and set(actual_scope) == expected_scope)
check("DELIVERY_NO_PRODUCT_OR_DESIGN", not any(p.startswith(("us-env/", "agent-hub/")) for p in actual_scope))

old_script = text(PATH_FIX, SCRIPT_REL)
new_script = text(DELIVERY, SCRIPT_REL)
replacements = [
    ('base = run(["git", "show", f"{BASE}:{REL}"]).stdout.decode("utf-8")',
     'base = run(["git", "show", f"{BASE}:{REL}"]).stdout.decode("utf-8").replace("\\r\\n", "\\n")'),
    ('current = current_bytes.decode("utf-8")',
     'current = current_bytes.decode("utf-8").replace("\\r\\n", "\\n")'),
    ('check("LF_ONLY", b"\\r\\n" not in current_bytes)',
     'check("LF_ONLY", b"\\r\\n" not in run(["git", "show", f"HEAD:{REL}"]).stdout)'),
    ('print("CHECKER_LF_SHA256=" + hashlib.sha256(current_bytes).hexdigest())',
     'print("CHECKER_LF_SHA256=" + hashlib.sha256(current_bytes.replace(b"\\r\\n", b"\\n")).hexdigest())'),
]
expected_script = old_script
replacements_present = True
for old, new in replacements:
    replacements_present = replacements_present and old_script.count(old) == 1
    expected_script = expected_script.replace(old, new, 1)
check("THREE_FIX_CLASSES_EXACT", replacements_present and new_script == expected_script)
check("REPLAY_GUARDS_AND_BASELINE_UNCHANGED", all(anchor in new_script for anchor in (
    'BASE = "cd07e79"',
    'check("LINUX_DELIVERY_SNAPSHOT_REPLAY_RC0", replay.returncode == 0)',
    'check("LINUX_DELIVERY_SNAPSHOT_43_OF_43", "SUMMARY=43/43 PASS · failures=0" in replay.stdout)',
)))
numstat = git_bytes("diff", "--numstat", PATH_FIX, DELIVERY, "--", SCRIPT_REL).decode().split()
check("SCRIPT_NUMSTAT_4_4", numstat[:2] == ["4", "4"])

hash_expectations = [
    ("CHECKER", DELIVERY, CHECKER_REL, 94, "4ffafa339257641ab81f918aa07cb96774087446e47add501fcd5865855eb2f4"),
    ("SCRIPT", DELIVERY, SCRIPT_REL, 81, "5bf739104bd82b3e230a778a31c408315051ea71fa1b74b6a577ef5298a4c7fa"),
    ("LINUX_ARCHIVE", DELIVERY, LINUX_REL, 82, "ec8efd7cadf3c4ba31dd6e7303d2cd5832d79a6351dccbd1738a41ebf9d20f1b"),
    ("CRLF_ARCHIVE", DELIVERY, CRLF_REL, 83, "0fb93c3e73d69f58a3ba519421ee46d082c9dca88ca97122ee67bfd29e972453"),
    ("OLD_WINDOWS", DELIVERY, OLD_WINDOWS_REL, 257, "25ae693da3366dc11dcdf12068a562f0ab83b5eb7266e567947a25928b0c33ae"),
]
for name, commit, rel, lines, digest in hash_expectations:
    raw_data = blob(commit, rel)
    data = raw_data.replace(b"\r\n", b"\n")
    check("HASH_" + name, len(data.decode("utf-8").splitlines()) == lines and lf_sha(raw_data) == digest)

windows_raw = blob(WINDOWS_ROUND, WINDOWS_REL)
windows_bytes = windows_raw.replace(b"\r\n", b"\n")
windows = windows_bytes.decode("utf-8")
check("WINDOWS_EVIDENCE_HASH_82", len(windows.splitlines()) == 82 and lf_sha(windows_raw) == "ec8efd7cadf3c4ba31dd6e7303d2cd5832d79a6351dccbd1738a41ebf9d20f1b")
check("WINDOWS_OUTER_13_OF_13", "SUMMARY=13/13 PASS · failures=0" in windows)
check("WINDOWS_SNAPSHOT_43_OF_43", "SUMMARY=43/43 PASS · failures=0" in windows)
check("WINDOWS_NO_FAILED_CHECK", not re.search(r"^CHECK .*?=FAIL$", windows, re.MULTILINE))
check("WINDOWS_LOCKED_HASH_AND_RC0", "CHECKER_LF_SHA256=4ffafa339257641ab81f918aa07cb96774087446e47add501fcd5865855eb2f4" in windows and "CHECK LINUX_DELIVERY_SNAPSHOT_REPLAY_RC0=PASS" in windows)
review = text(WINDOWS_ROUND, REVIEW_REL)
check("WORKBUDDY_REVIEW_FORMAT_AND_RC0", "## 独立评审" in review and "评审人：第三方" in review and "**VERDICT: PASS** · 总分 40 / 40" in review and "RC=0" in review)

system = platform.system()
if system == "Linux":
    check("LINUX_WINDOWS_ARCHIVES_IDENTICAL", blob(DELIVERY, LINUX_REL) == blob(WINDOWS_ROUND, WINDOWS_REL))
elif system == "Windows":
    check("WINDOWS_ARCHIVE_USED_WITHOUT_LINUX_REPLAY", "SUMMARY=13/13 PASS · failures=0" in windows and "SUMMARY=43/43 PASS · failures=0" in windows)
else:
    check("UNSUPPORTED_PLATFORM_FAIL_CLOSED", False)

path_review = text(DELIVERY, PATH_REVIEW_REL)
path_review_base = text(PRE_DELIVERY, PATH_REVIEW_REL)
cross = path_review[path_review.find("### 交叉独立评审（doubao）"):]
check("CROSS_REVIEW_APPEND_ONLY_SIX", path_review.startswith(path_review_base) and all(f"\n{i}. " in cross for i in range(1, 7)))
check("CROSS_REVIEW_DUAL_VERDICTS", "**VERDICT: PASS 40/40**" in cross and "PASS 39/40" in cross)
old_windows = text(DELIVERY, OLD_WINDOWS_REL)
failed = [line for line in old_windows.splitlines() if line.startswith("CHECK ") and line.endswith("=FAIL")]
check("OLD_WINDOWS_TWO_PLATFORM_FAILS", "SUMMARY=11/13 PASS · failures=2" in old_windows and set(failed) == {
    "CHECK ONLY_TWO_PATH_EXPRESSIONS_CHANGED=FAIL", "CHECK LF_ONLY=FAIL"})
check("OLD_RAW_ASSERTIONS_ROOT_CAUSE", all(anchor in old_script for anchor in (
    'current = current_bytes.decode("utf-8")',
    'check("LF_ONLY", b"\\r\\n" not in current_bytes)',
    'hashlib.sha256(current_bytes).hexdigest()',
)))
check("ORIGINAL_PATH_FIX_NUMSTAT_2_2", git_bytes("diff", "--numstat", "cd07e79", PATH_FIX, "--", CHECKER_REL).decode().split()[:2] == ["2", "2"])

home_old = text(PRE_DELIVERY, HOME_REVIEW_REL)
home_new = text(DELIVERY, HOME_REVIEW_REL)
wrong = "results/2026-12-20-workbuddy-home-isolation-design.review.md"
correct = "results/2026-12-20-workbuddy-home-isolation-design-review.review.md"
check("REFERENCE_FIX_SINGLE_LINE_EXACT", home_old.count(wrong) == 1 and home_new == home_old.replace(wrong, correct, 1))
check("REFERENCE_TARGET_EXISTS", bool(blob(DELIVERY, correct)))

for name, passed in checks:
    print(f"CHECK {name}={'PASS' if passed else 'FAIL'}")
print(f"SUMMARY={sum(p for _, p in checks)}/{len(checks)} PASS · failures={sum(not p for _, p in checks)}")
print(f"PLATFORM={system} · fixed-blob review · Windows native execution not rerun here · no network · no system mutation")
if not all(p for _, p in checks):
    raise SystemExit(1)
