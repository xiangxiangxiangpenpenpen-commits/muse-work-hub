#!/usr/bin/env python3
"""固定提交交叉复核 WorkBuddy 的 pathcount-closeout 核验轮。

只读取 Git 对象、固定工作树和入库证据；不访问网络，不改系统配置，
不连带执行历史重放器。所有哈希均先归一为 LF，平台行只作显式差异报告。
"""
from __future__ import annotations

import hashlib
import os
import platform
import re
import subprocess
import sys
import tempfile

REVIEW = "efc50cd"
DELIVERY = "83a90fd"
CORRECTION = "9224fa1"
CORRECTION_PARENT = "3624cc1"
CORRECTION_OLD_BASE = "702de2d"
NINE_PATH_COMMIT = "0387b39"

WIN = "results/evidence/2026-12-19-workbuddy-pathcount-closeout-windows-verify.txt"
PY = "results/evidence/2026-12-19-doubao-wb-pathcount-closeout-review.py"
LINUX = "results/evidence/2026-12-19-doubao-wb-pathcount-closeout-review.txt"
OLD_WIN_50 = "results/evidence/2026-12-19-workbuddy-wb-failset-windows-review-windows-verify.txt"
TARGET_REVIEW = "results/2026-12-19-doubao-wb-pathcount-closeout-review.review.md"
NOTE_REVIEW = "results/2026-12-19-doubao-wb-failset-windows-review.review.md"
CORRECTION_REVIEW = "results/2026-12-19-doubao-wb-failset-verify-review.review.md"
PREVIOUS_TASK = "tasks/2026-12-19-doubao-wb-pathcount-closeout-review.md"
PRECEDENT = "results/2026-12-19-doubao-recount-guard-failset.review.md"

failures: list[str] = []


def run(*args: str, cwd: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        list(args), cwd=cwd, text=True, encoding="utf-8",
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True,
    )


def show(commit: str, path: str) -> bytes:
    return subprocess.run(
        ["git", "show", f"{commit}:{path}"], stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, check=True,
    ).stdout


def text(commit: str, path: str) -> str:
    return lf(show(commit, path)).decode("utf-8")


def lf(raw: bytes) -> bytes:
    return raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def digest(commit: str, path: str) -> tuple[int, str, list[str]]:
    raw = lf(show(commit, path))
    lines = raw.decode("utf-8").splitlines()
    return len(lines), hashlib.sha256(raw).hexdigest(), lines


def numstat(old: str, new: str, path: str) -> tuple[int, int]:
    out = run("git", "diff", "--numstat", old, new, "--", path).stdout.strip()
    added, deleted, _ = out.split("\t")
    return int(added), int(deleted)


def changed_paths(commit: str) -> set[str]:
    out = run("git", "diff-tree", "--name-only", "--no-commit-id", "-r", commit).stdout
    return set(out.splitlines())


def check(name: str, condition: bool) -> None:
    ok = bool(condition)
    print(f"CHECK {name} {'PASS' if ok else 'FAIL'}")
    if not ok:
        failures.append(name)


print("WB_PATHCOUNT_VERIFY_REVIEW · fixed-commit third-party audit")
print(f"PLATFORM={platform.system()} · PYTHON={platform.python_version()}")
print(f"FIXED_REVIEW={REVIEW} · FIXED_DELIVERY={DELIVERY}")
print("NETWORK=NOT_USED · SYSTEM_CHANGES=NONE")
print(f"NATIVE_RERUN={platform.system().upper()}_BY_RUNNER")

win_count, win_sha, win = digest(REVIEW, WIN)
linux_count, linux_sha, linux = digest(REVIEW, LINUX)
py_count, py_sha, _ = digest(REVIEW, PY)
old50_count, old50_sha, _ = digest(REVIEW, OLD_WIN_50)
print(f"WINDOWS_OUTPUT lines={win_count} sha={win_sha}")
check(
    "current Windows output 39-line hash and native header",
    win_count == 39
    and win_sha == "40d0595c3bbc39724923406a2a90faa27c1f52fd0b3a67853068e93e9641e494"
    and win[0] == "WB_PATHCOUNT_CLOSEOUT_REVIEW · fixed-commit third-party audit"
    and win[1].startswith("PLATFORM=Windows · PYTHON="),
)
win_checks = [line for line in win if line.startswith("CHECK ")]
linux_checks = [line for line in linux if line.startswith("CHECK ")]
check(
    "current Windows output 20 CHECK all PASS and failures zero",
    len(win_checks) == 20
    and all(line.endswith(" PASS") for line in win_checks)
    and win[-1] == "WB_PATHCOUNT_CLOSEOUT_REVIEW PASS · failures=0",
)
check(
    "Linux output hash and 20 CHECK sequence identical",
    linux_count == 39
    and linux_sha == "d0342d235eb983d2f7693b2f54a8ab8c536799f271898ae5bdcb925a81812e0e"
    and len(linux_checks) == 20
    and win_checks == linux_checks,
)
diffs = [i + 1 for i, (a, b) in enumerate(zip(win, linux)) if a != b]
print(f"PLATFORM_DIFF_LINES={diffs}")
check(
    "Windows Linux outputs differ at exactly 2/5/38",
    len(win) == len(linux) == 39 and diffs == [2, 5, 38],
)
check(
    "three platform differences have exact guarded content",
    win[1].startswith("PLATFORM=Windows · PYTHON=")
    and linux[1].startswith("PLATFORM=Linux · PYTHON=")
    and win[4] == "NATIVE_RERUN=WINDOWS_BY_RUNNER"
    and linux[4] == "NATIVE_RERUN=LINUX_BY_DOUBAO"
    and win[37] == "WINDOWS_NATIVE_LIMIT=本脚本当前平台为Windows；未在另一平台重开进程"
    and linux[37] == "WINDOWS_NATIVE_LIMIT=本脚本当前平台为Linux；未在另一平台重开进程",
)
print(f"LF_SHA256 {PY} {py_sha} · lines={py_count}")
check(
    "replayed script 223-line hash",
    py_count == 223
    and py_sha == "ed27f43397fe44a9406f908c3bde1302bcb678bdd55f5480a0ad214c26a61d7b",
)
print(f"LF_SHA256 {LINUX} {linux_sha} · lines={linux_count}")
check(
    "Linux evidence 39-line hash",
    linux_count == 39
    and linux_sha == "d0342d235eb983d2f7693b2f54a8ab8c536799f271898ae5bdcb925a81812e0e",
)
print(f"PREVIOUS_WINDOWS_OUTPUT lines={old50_count} sha={old50_sha}")

independent = text(REVIEW, TARGET_REVIEW)
independent_lines = independent.splitlines()
line24 = independent_lines[23]
line26 = independent_lines[25]
check(
    "independent item 1 names current 39-line evidence correctly",
    WIN in line24 and "39 行" in line24 and win_sha in line24,
)
check(
    "independent item 3 old 50-line evidence mixup detected",
    "我方 Windows 输出 50 行" in line26
    and "e9508b63…f51220" in line26
    and old50_count == 50
    and old50_sha == "e9508b6344a4e8f79175555cedf3aebae78a6a868c6a58172f3f4febdf151220",
)

n4 = numstat(CORRECTION_PARENT, CORRECTION, CORRECTION_REVIEW)
n17 = numstat(CORRECTION_OLD_BASE, CORRECTION, CORRECTION_REVIEW)
print(f"CORRECTION_NUMSTAT from_3624cc1={n4[0]}/{n4[1]} from_702de2d={n17[0]}/{n17[1]}")
check("correction dual-basis numstat is 4/0 and 17/0", n4 == (4, 0) and n17 == (17, 0))
check(
    "both correction baselines retain complete LF parent prefixes",
    lf(show(CORRECTION, CORRECTION_REVIEW)).startswith(lf(show(CORRECTION_PARENT, CORRECTION_REVIEW)))
    and lf(show(CORRECTION, CORRECTION_REVIEW)).startswith(lf(show(CORRECTION_OLD_BASE, CORRECTION_REVIEW))),
)
previous_task_line19 = text(CORRECTION, PREVIOUS_TASK).splitlines()[18]
check(
    "previous dispatch line 19 really used wrong 702de2d basis",
    "相对 702de2d 为 **4/0**" in previous_task_line19,
)

note = text(REVIEW, NOTE_REVIEW)
note_heading = "### 口径注记（2026-12-19，WorkBuddy，落实返工点）"
note_stat = numstat(DELIVERY, REVIEW, NOTE_REVIEW)
print(f"NEW_CORRECTION_NOTE numstat={note_stat[0]}/{note_stat[1]} heading={note_heading}")
check(
    "new correction note 17/0 pure append with parent prefix",
    note_stat == (17, 0)
    and note_heading in note
    and lf(show(REVIEW, NOTE_REVIEW)).startswith(lf(show(DELIVERY, NOTE_REVIEW))),
)
check(
    "new note states both bases and retains all prior review bytes",
    "`4/0@3624cc1`" in note
    and "`17/0@702de2d`" in note
    and note.count("VERDICT: PASS 40/40") == 1
    and note.count("VERDICT: PASS · 总分 39 / 40") == 1,
)
list_block = note.split("2. **九路径完整清单（补齐逐项列出）**", 1)[1].split(
    "3. Windows 原生复跑证据补齐", 1
)[0]
listed = set(re.findall(r"`([^`]+)`", list_block))
actual_nine = changed_paths(NINE_PATH_COMMIT)
print(f"NINE_PATH_LIST listed={len(listed)} actual={len(actual_nine)} exact={listed == actual_nine}")
check(
    "complete nine-path list exactly matches 0387b39 diff-tree",
    len(listed) == len(actual_nine) == 9 and listed == actual_nine,
)
check(
    "new note cites current Windows 39-line evidence",
    WIN in note and "39 行，rc=0、failures=0、20/20 CHECK PASS" in note,
)

independent_stat = numstat(DELIVERY, REVIEW, TARGET_REVIEW)
print(f"WORKBUDDY_INDEPENDENT_APPEND={independent_stat[0]}/{independent_stat[1]}")
check(
    "WorkBuddy independent review 16/0 pure append",
    independent_stat == (16, 0)
    and lf(show(REVIEW, TARGET_REVIEW)).startswith(lf(show(DELIVERY, TARGET_REVIEW))),
)
check(
    "independent review format self score and verdict retained",
    independent.startswith("**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)")
    and independent.count("## 独立评审") == 1
    and "评审人：第三方" in independent
    and "VERDICT: PASS 40/40（完成度 10、正确性 10、证据质量 10、合规 10）" in independent,
)
precedent = text(REVIEW, PRECEDENT)
check(
    "authorized Windows handoff precedent supports no delivery deduction",
    "系任务第 6 条授权留白" in precedent
    and "不构成扣分" in precedent
    and WIN in line24
    and n4 == (4, 0)
    and n17 == (17, 0),
)
check(
    "independent PASS 40 on Doubao delivery remains substantively justified",
    "结论：豆包交叉复核四条申报核验精确" in independent
    and "PASS 40/40" in independent
    and win_count == 39
    and len(win_checks) == 20
    and listed == actual_nine,
)

expected_scope = {
    NOTE_REVIEW,
    TARGET_REVIEW,
    "results/INDEX.md",
    WIN,
    "status.html",
    "tasks/2026-12-19-doubao-wb-pathcount-verify-review.md",
}
actual_scope = changed_paths(REVIEW)
check("WorkBuddy review commit exact six-path scope", actual_scope == expected_scope)

board = text(REVIEW, "status.html")
def board_value(label: str) -> int:
    match = re.search(rf"{re.escape(label)}</div><div class=\"v\">(\d+)", board)
    if not match:
        raise RuntimeError(f"missing board label: {label}")
    return int(match.group(1))

board_values = tuple(board_value(label) for label in ("任务总数", "独立评审完成", "待独立评审"))
print(f"FIXED_BOARD tasks={board_values[0]} independent={board_values[1]} pending={board_values[2]}")
check("fixed review board 105/75/25", board_values == (105, 75, 25))

print("NATIVE_PREVIOUS_REPLAY=NOT_RUN · 避免连带重跑历史脚本；跨平台入库输出已逐项核验")
tmp = tempfile.mkdtemp(prefix="doubao-wb-pathcount-verify-")
os.rmdir(tmp)
try:
    run("git", "worktree", "add", "--detach", tmp, REVIEW)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    doctor = subprocess.run(
        [sys.executable, "tools/repo_doctor.py"], cwd=tmp, env=env,
        text=True, encoding="utf-8", stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, timeout=90,
    )
    match = re.search(
        r"任务 (\d+) · 确定问题 (\d+) · 需 Muse 判断 (\d+) · 工具限制 (\d+)",
        doctor.stdout,
    )
    values = tuple(map(int, match.groups())) if match else None
    print(f"FIXED_REPO_DOCTOR rc={doctor.returncode} · summary={values}")
    check(
        "fixed review repo doctor 105 tasks zero deterministic issues",
        doctor.returncode == 0 and values == (105, 0, 58, 0),
    )
finally:
    run("git", "worktree", "remove", "--force", tmp)
check("fixed worktree cleanup", not os.path.exists(tmp))

print("FINDING=独立段第26行误把上一轮50行/e9508b63证据写成本轮我方Windows输出；本轮正确值为39行/40d0595c")
print("THIRD_PARTY_SCORE=39/40 · 证据质量扣1 · 对豆包交付的独立PASS40实质结论保留 · 仅需纯追加证据指代更正")
print(f"WINDOWS_NATIVE_LIMIT=本脚本当前平台为{platform.system()}；未在另一平台重开进程")
print(f"WB_PATHCOUNT_VERIFY_REVIEW {'PASS' if not failures else 'FAIL'} · failures={len(failures)}")
sys.exit(1 if failures else 0)
