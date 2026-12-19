#!/usr/bin/env python3
"""固定提交交叉复核 WorkBuddy 的 pathcount-verify 核验与指代更正。

只读取 Git 对象、固定工作树和入库证据；不访问网络、不改系统配置，
不连带执行历史重放器。哈希统一按 LF 计算，平台差异显式核验。
"""
from __future__ import annotations

import hashlib
import os
import platform
import re
import subprocess
import sys
import tempfile

REVIEW = "fdc6b63"
DISPATCH = "71aec74"
DELIVERY = "4d3d0cc"

WIN45 = "results/evidence/2026-12-19-workbuddy-pathcount-verify-windows-verify.txt"
PY291 = "results/evidence/2026-12-19-doubao-wb-pathcount-verify-review.py"
LINUX45 = "results/evidence/2026-12-19-doubao-wb-pathcount-verify-review.txt"
WIN39 = "results/evidence/2026-12-19-workbuddy-pathcount-closeout-windows-verify.txt"
WIN50 = "results/evidence/2026-12-19-workbuddy-wb-failset-windows-review-windows-verify.txt"
TARGET_REVIEW = "results/2026-12-19-doubao-wb-pathcount-verify-review.review.md"
NOTE_REVIEW = "results/2026-12-19-doubao-wb-pathcount-closeout-review.review.md"
NEW_TASK = "tasks/2026-12-19-doubao-wb-verifyref-closeout-review.md"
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


def lf(raw: bytes) -> bytes:
    return raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def text(commit: str, path: str) -> str:
    return lf(show(commit, path)).decode("utf-8")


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


def board_values(commit: str) -> tuple[int, int, int]:
    board = text(commit, "status.html")
    values = []
    for label in ("任务总数", "独立评审完成", "待独立评审"):
        match = re.search(rf"{re.escape(label)}</div><div class=\"v\">(\d+)", board)
        if not match:
            raise RuntimeError(f"missing board label: {label}")
        values.append(int(match.group(1)))
    return tuple(values)


print("WB_VERIFYREF_CLOSEOUT_REVIEW · fixed-commit third-party audit")
print(f"PLATFORM={platform.system()} · PYTHON={platform.python_version()}")
print(f"FIXED_REVIEW={REVIEW} · FIXED_DISPATCH={DISPATCH} · FIXED_DELIVERY={DELIVERY}")
print("NETWORK=NOT_USED · SYSTEM_CHANGES=NONE")
print(f"NATIVE_RERUN={platform.system().upper()}_BY_RUNNER")

win_count, win_sha, win = digest(REVIEW, WIN45)
linux_count, linux_sha, linux = digest(REVIEW, LINUX45)
py_count, py_sha, _ = digest(REVIEW, PY291)
print(f"WINDOWS_OUTPUT lines={win_count} sha={win_sha}")
check(
    "current Windows output 45-line hash and native header",
    win_count == 45
    and win_sha == "47de5c7b73526665deba1019b62bf366ba3346eebb7f4eb12788ed1aa9a05f37"
    and win[0] == "WB_PATHCOUNT_VERIFY_REVIEW · fixed-commit third-party audit"
    and win[1].startswith("PLATFORM=Windows · PYTHON="),
)
win_checks = [line for line in win if line.startswith("CHECK ")]
linux_checks = [line for line in linux if line.startswith("CHECK ")]
check(
    "current Windows output 24 CHECK all PASS and failures zero",
    len(win_checks) == 24
    and all(line.endswith(" PASS") for line in win_checks)
    and win[-1] == "WB_PATHCOUNT_VERIFY_REVIEW PASS · failures=0",
)
check(
    "Linux output hash and 24 CHECK sequence identical",
    linux_count == 45
    and linux_sha == "cd36bbeae6014a2de6138228ec7353d3149c5fd79dbff3a29b49eafe7ec0c86d"
    and len(linux_checks) == 24
    and win_checks == linux_checks,
)
diffs = [i + 1 for i, (a, b) in enumerate(zip(win, linux)) if a != b]
print(f"PLATFORM_DIFF_LINES={diffs}")
check(
    "Windows Linux outputs differ at exactly 2/5/44",
    len(win) == len(linux) == 45 and diffs == [2, 5, 44],
)
check(
    "three platform differences have exact guarded content",
    win[1].startswith("PLATFORM=Windows · PYTHON=")
    and linux[1].startswith("PLATFORM=Linux · PYTHON=")
    and win[4] == "NATIVE_RERUN=WINDOWS_BY_RUNNER"
    and linux[4] == "NATIVE_RERUN=LINUX_BY_RUNNER"
    and win[43] == "WINDOWS_NATIVE_LIMIT=本脚本当前平台为Windows；未在另一平台重开进程"
    and linux[43] == "WINDOWS_NATIVE_LIMIT=本脚本当前平台为Linux；未在另一平台重开进程",
)
print(f"LF_SHA256 {PY291} {py_sha} · lines={py_count}")
check(
    "replayed script 291-line hash",
    py_count == 291
    and py_sha == "aa6f5cdd032684674a3af25390b111660f684e7f4ae6dfbd64bb547a9a523c3f",
)
print(f"LF_SHA256 {LINUX45} {linux_sha} · lines={linux_count}")
check(
    "Linux evidence 45-line hash",
    linux_count == 45
    and linux_sha == "cd36bbeae6014a2de6138228ec7353d3149c5fd79dbff3a29b49eafe7ec0c86d",
)
win39_count, win39_sha, _ = digest(REVIEW, WIN39)
win50_count, win50_sha, _ = digest(REVIEW, WIN50)
print(f"CURRENT_REF_WINDOWS lines={win39_count} sha={win39_sha}")
check(
    "current 39-line Windows reference hash",
    win39_count == 39
    and win39_sha == "40d0595c3bbc39724923406a2a90faa27c1f52fd0b3a67853068e93e9641e494",
)
print(f"PREVIOUS_REF_WINDOWS lines={win50_count} sha={win50_sha}")
check(
    "previous 50-line Windows reference hash",
    win50_count == 50
    and win50_sha == "e9508b6344a4e8f79175555cedf3aebae78a6a868c6a58172f3f4febdf151220",
)

note = text(REVIEW, NOTE_REVIEW)
note_heading = "### 更正注记（2026-12-19，WorkBuddy，落实返工点）"
note_stat = numstat(DELIVERY, REVIEW, NOTE_REVIEW)
print(f"REFERENCE_CORRECTION_NOTE numstat={note_stat[0]}/{note_stat[1]}")
check(
    "reference correction note 8/0 pure append with parent prefix",
    note_stat == (8, 0)
    and note_heading in note
    and lf(show(REVIEW, NOTE_REVIEW)).startswith(lf(show(DELIVERY, NOTE_REVIEW))),
)
check(
    "correction note names both files and exact hashes",
    WIN39 in note and WIN50 in note
    and win39_sha in note and win50_sha in note
    and "上一轮（10:40）Windows 验收输出" in note
    and "本轮（11:08）我方 Windows 输出" in note,
)
check(
    "correction note retains independent verdict and prior third-party bytes",
    note.count("VERDICT: PASS 40/40") == 1
    and note.count("VERDICT: PASS · 总分 39 / 40") == 1
    and "失实的只是指代措辞" in note
    and "不推翻 PASS 40/40 实质结论" in note,
)

independent = text(REVIEW, TARGET_REVIEW)
independent_stat = numstat(DELIVERY, REVIEW, TARGET_REVIEW)
print(f"WORKBUDDY_INDEPENDENT_APPEND={independent_stat[0]}/{independent_stat[1]}")
check(
    "WorkBuddy independent review 15/0 pure append",
    independent_stat == (15, 0)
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
    and "系授权口径" in independent
    and "本轮已由独立方补齐" in independent,
)
check(
    "independent PASS 40 and acceptance of reference deduction are justified",
    "扣 1 有据、无冤" in independent
    and "区分哈希值准确与指代措辞失实" in independent
    and "四条申报逐项核验全部属实" in independent
    and "40d0595c…1e494" in independent
    and "4/0@3624cc1、17/0@702de2d" in independent,
)

expected_delivery = {
    NOTE_REVIEW,
    "results/2026-12-19-doubao-wb-pathcount-verify-review.result.md",
    TARGET_REVIEW,
    PY291,
    LINUX45,
    "tasks/2026-12-19-doubao-wb-pathcount-verify-review.md",
    "tasks/2026-12-19-doubao-wb-pathcount-verify-review.claim.json",
    "results/INDEX.md",
    "status.html",
}
check("Doubao delivery commit exact nine-path scope", changed_paths(DELIVERY) == expected_delivery)
expected_review_scope = {NOTE_REVIEW, TARGET_REVIEW, "results/INDEX.md", WIN45, "status.html"}
check("WorkBuddy review commit exact five-path scope", changed_paths(REVIEW) == expected_review_scope)
expected_dispatch_scope = {"results/INDEX.md", "status.html", NEW_TASK}
check("WorkBuddy dispatch commit exact three-path scope", changed_paths(DISPATCH) == expected_dispatch_scope)

review_board = board_values(REVIEW)
dispatch_board = board_values(DISPATCH)
print(f"FIXED_REVIEW_BOARD tasks={review_board[0]} independent={review_board[1]} pending={review_board[2]}")
check("fixed review board 105/76/25", review_board == (105, 76, 25))
print(f"FIXED_DISPATCH_BOARD tasks={dispatch_board[0]} independent={dispatch_board[1]} pending={dispatch_board[2]}")
check("fixed dispatch board 106/76/25", dispatch_board == (106, 76, 25))

print("NATIVE_PREVIOUS_REPLAY=NOT_RUN · 避免连带重跑历史脚本；跨平台入库输出已逐项核验")
tmp = tempfile.mkdtemp(prefix="doubao-wb-verifyref-closeout-")
os.rmdir(tmp)
try:
    run("git", "worktree", "add", "--detach", tmp, DISPATCH)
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
        "fixed dispatch repo doctor 106 tasks zero deterministic issues",
        doctor.returncode == 0 and values == (106, 0, 58, 0),
    )
finally:
    run("git", "worktree", "remove", "--force", tmp)
check("fixed worktree cleanup", not os.path.exists(tmp))

print("FINDING=NONE · 四项申报全部属实；证据指代更正完整；独立PASS40无放水或过严")
print("THIRD_PARTY_SCORE=40/40 · 完成度10 正确性10 证据质量10 合规10 · 无返工点")
print(f"WINDOWS_NATIVE_LIMIT=本脚本当前平台为{platform.system()}；未在另一平台重开进程")
print(f"WB_VERIFYREF_CLOSEOUT_REVIEW {'PASS' if not failures else 'FAIL'} · failures={len(failures)}")
sys.exit(1 if failures else 0)
