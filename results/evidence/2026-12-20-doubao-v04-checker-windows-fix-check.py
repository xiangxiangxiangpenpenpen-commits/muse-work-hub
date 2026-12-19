#!/usr/bin/env python3
"""五项计数校验器跨平台路径修复证据；仅在临时工作树复跑，不修改系统。"""
from pathlib import Path, PureWindowsPath
import difflib
import hashlib
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
REL = "results/evidence/2026-12-20-doubao-v04-count-fix-check.py"
TARGET = ROOT / REL
BASE = "cd07e79"
PRIOR_REL = "results/2026-12-20-doubao-design-v04-r1-r2.result.md"
OLD_SHOW = 'f"{TASK_BASE}:{prior_result.relative_to(ROOT)}"'
NEW_SHOW = 'f"{TASK_BASE}:{prior_result.relative_to(ROOT).as_posix()}"'
OLD_DIFF = 'str(prior_result.relative_to(ROOT))'
NEW_DIFF = 'prior_result.relative_to(ROOT).as_posix()'
checks = []


def run(args, cwd=ROOT, check=True):
    return subprocess.run(args, cwd=cwd, capture_output=True, check=check)


def check(name, condition):
    checks.append((name, bool(condition)))


base = run(["git", "show", f"{BASE}:{REL}"]).stdout.decode("utf-8").replace("\r\n", "\n")
current_bytes = TARGET.read_bytes()
current = current_bytes.decode("utf-8").replace("\r\n", "\n")
expected = base.replace(OLD_SHOW, NEW_SHOW).replace(OLD_DIFF, NEW_DIFF)
check("BASE_HAS_BOTH_ORIGINAL_EXPRESSIONS", base.count(OLD_SHOW) == 1 and base.count(OLD_DIFF) == 1)
check("ONLY_TWO_PATH_EXPRESSIONS_CHANGED", current == expected)
check("CHECK_CALL_COUNT_UNCHANGED", current.count("check(") == base.count("check("))
check("NAMED_ASSERTION_LIST_UNCHANGED", re.findall(r'check\("([^"]+)"', current) == re.findall(r'check\("([^"]+)"', base))
check("LOCKED_BASELINES_UNCHANGED", 'BASE = "21d950e"' in current and 'TASK_BASE = "ccce157"' in current)
check("GIT_SHOW_PATH_IS_POSIX", NEW_SHOW in current and OLD_SHOW not in current)
check("GIT_DIFF_PATH_IS_POSIX", NEW_DIFF in current and OLD_DIFF not in current)
check("WINDOWS_PATH_NORMALIZATION", PureWindowsPath(PRIOR_REL.replace("/", "\\")).as_posix() == PRIOR_REL)
check("GIT_OBJECT_WITH_POSIX_PATH_RESOLVES", run(["git", "cat-file", "-e", f"ccce157:{PRIOR_REL}"], check=False).returncode == 0)
try:
    compile(current, REL, "exec")
    compiles = True
except SyntaxError:
    compiles = False
check("SOURCE_COMPILES", compiles)
check("LF_ONLY", b"\r\n" not in run(["git", "show", f"HEAD:{REL}"]).stdout)

print("STATIC_DIFF_BEGIN")
print("".join(difflib.unified_diff(base.splitlines(True), current.splitlines(True), fromfile=BASE + ":" + REL, tofile=REL)), end="")
print("STATIC_DIFF_END")
print("CHECKER_LF_SHA256=" + hashlib.sha256(current_bytes.replace(b"\r\n", b"\n")).hexdigest())
print("CHECKER_LINES=" + str(len(current.splitlines())))

with tempfile.TemporaryDirectory(prefix="v04-checker-replay-") as temporary:
    worktree = Path(temporary) / "snapshot"
    try:
        run(["git", "worktree", "add", "--detach", str(worktree), BASE])
        shutil.copyfile(TARGET, worktree / REL)
        replay = subprocess.run([sys.executable, str(worktree / REL)], cwd=worktree,
                                capture_output=True, text=True, check=False)
        print("HISTORICAL_SNAPSHOT_REPLAY_BEGIN")
        print(replay.stdout, end="")
        if replay.stderr:
            print(replay.stderr, end="")
        print("HISTORICAL_SNAPSHOT_REPLAY_END")
        check("LINUX_DELIVERY_SNAPSHOT_REPLAY_RC0", replay.returncode == 0)
        check("LINUX_DELIVERY_SNAPSHOT_43_OF_43", "SUMMARY=43/43 PASS · failures=0" in replay.stdout)
    finally:
        run(["git", "worktree", "remove", "--force", str(worktree)], check=False)

for name, passed in checks:
    print(f"CHECK {name}={'PASS' if passed else 'FAIL'}")
print(f"SUMMARY={sum(p for _, p in checks)}/{len(checks)} PASS · failures={sum(not p for _, p in checks)}")
print("PLATFORM=Linux static+historical-snapshot replay · Windows replay pending independent reviewer · no network · no system mutation")
if not all(p for _, p in checks):
    raise SystemExit(1)
