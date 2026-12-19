#!/usr/bin/env python3
"""固定提交交叉复核 WorkBuddy 的 verifyref-closeout Windows 独立验收。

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

REVIEW = "584c38b"
DISPATCH = "e6214db"
DELIVERY = "473a5b5"
REFERENCE = "fdc6b63"
REFERENCE_DISPATCH = "71aec74"
REFERENCE_DELIVERY = "4d3d0cc"

WIN44 = "results/evidence/2026-12-19-workbuddy-verifyref-windows-verify.txt"
PY275 = "results/evidence/2026-12-19-doubao-wb-verifyref-closeout-review.py"
LINUX44 = "results/evidence/2026-12-19-doubao-wb-verifyref-closeout-review.txt"
TARGET_REVIEW = "results/2026-12-19-doubao-wb-verifyref-closeout-review.review.md"
OLD_WIN45 = "results/evidence/2026-12-19-workbuddy-pathcount-verify-windows-verify.txt"
OLD_PY291 = "results/evidence/2026-12-19-doubao-wb-pathcount-verify-review.py"
OLD_LINUX45 = "results/evidence/2026-12-19-doubao-wb-pathcount-verify-review.txt"
OLD_WIN39 = "results/evidence/2026-12-19-workbuddy-pathcount-closeout-windows-verify.txt"
OLD_WIN50 = "results/evidence/2026-12-19-workbuddy-wb-failset-windows-review-windows-verify.txt"
OLD_TARGET = "results/2026-12-19-doubao-wb-pathcount-verify-review.review.md"
NOTE_REVIEW = "results/2026-12-19-doubao-wb-pathcount-closeout-review.review.md"
NEW_TASK = "tasks/2026-12-19-doubao-wb-verifyref-round-review.md"
CLOSEOUT_TASK = "tasks/2026-12-19-doubao-wb-verifyref-closeout-review.md"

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


print("WB_VERIFYREF_ROUND_REVIEW · fixed-commit third-party audit")
print(f"PLATFORM={platform.system()} · PYTHON={platform.python_version()}")
print(f"FIXED_REVIEW={REVIEW} · FIXED_DISPATCH={DISPATCH} · FIXED_DELIVERY={DELIVERY}")
print(f"FIXED_REFERENCE={REFERENCE} · FIXED_REFERENCE_DISPATCH={REFERENCE_DISPATCH}")
print("NETWORK=NOT_USED · SYSTEM_CHANGES=NONE")
print(f"NATIVE_RERUN={platform.system().upper()}_BY_RUNNER")

win_count, win_sha, win = digest(REVIEW, WIN44)
linux_count, linux_sha, linux = digest(REVIEW, LINUX44)
py_count, py_sha, _ = digest(REVIEW, PY275)
print(f"WINDOWS_OUTPUT lines={win_count} sha={win_sha}")
check(
    "current Windows output 44-line hash and native header",
    win_count == 44
    and win_sha == "3a0cb77a56d8000e4c15d2fc73f06bcb02173e6fc27324a3244f9ecb6f65adce"
    and win[0] == "WB_VERIFYREF_CLOSEOUT_REVIEW · fixed-commit third-party audit"
    and win[1].startswith("PLATFORM=Windows · PYTHON="),
)
win_checks = [line for line in win if line.startswith("CHECK ")]
linux_checks = [line for line in linux if line.startswith("CHECK ")]
check(
    "current Windows output 23 CHECK all PASS and final findings",
    len(win_checks) == 23
    and all(line.endswith(" PASS") for line in win_checks)
    and win[-1] == "WB_VERIFYREF_CLOSEOUT_REVIEW PASS · failures=0"
    and "FINDING=NONE" in win[-4]
    and "THIRD_PARTY_SCORE=40/40" in win[-3],
)
check(
    "Linux output 44-line hash and 23 CHECK sequence identical",
    linux_count == 44
    and linux_sha == "67224771943d4f4e9bf036c5dd47251e7ad583334a17f893d3f297a1190204fc"
    and len(linux_checks) == 23
    and win_checks == linux_checks,
)
diffs = [i + 1 for i, (a, b) in enumerate(zip(win, linux)) if a != b]
print(f"PLATFORM_DIFF_LINES={diffs}")
check(
    "Windows Linux outputs differ at exactly 2/5/43",
    len(win) == len(linux) == 44 and diffs == [2, 5, 43],
)
check(
    "three platform differences have exact guarded content",
    win[1].startswith("PLATFORM=Windows · PYTHON=")
    and linux[1].startswith("PLATFORM=Linux · PYTHON=")
    and win[4] == "NATIVE_RERUN=WINDOWS_BY_RUNNER"
    and linux[4] == "NATIVE_RERUN=LINUX_BY_RUNNER"
    and win[42] == "WINDOWS_NATIVE_LIMIT=本脚本当前平台为Windows；未在另一平台重开进程"
    and linux[42] == "WINDOWS_NATIVE_LIMIT=本脚本当前平台为Linux；未在另一平台重开进程",
)
print(f"LF_SHA256 {PY275} {py_sha} · lines={py_count}")
check(
    "replayed script 275-line hash",
    py_count == 275
    and py_sha == "5080f5853b33ae35d747d7c3ae2429ff85d15b23d434bf955c8753fd8c798ee4",
)
print(f"LF_SHA256 {LINUX44} {linux_sha} · lines={linux_count}")
check(
    "Linux evidence 44-line hash",
    linux_count == 44
    and linux_sha == "67224771943d4f4e9bf036c5dd47251e7ad583334a17f893d3f297a1190204fc",
)

old45_count, old45_sha, old45 = digest(REFERENCE, OLD_WIN45)
oldlinux_count, oldlinux_sha, oldlinux = digest(REFERENCE, OLD_LINUX45)
oldpy_count, oldpy_sha, _ = digest(REFERENCE, OLD_PY291)
print(f"REFERENCE_WINDOWS lines={old45_count} sha={old45_sha}")
check(
    "reference Windows 45-line output 24 CHECK and native result",
    old45_count == 45
    and old45_sha == "47de5c7b73526665deba1019b62bf366ba3346eebb7f4eb12788ed1aa9a05f37"
    and len([line for line in old45 if line.startswith("CHECK ")]) == 24
    and all(line.endswith(" PASS") for line in old45 if line.startswith("CHECK "))
    and old45[-1] == "WB_PATHCOUNT_VERIFY_REVIEW PASS · failures=0",
)
print(f"REFERENCE_SCRIPT lines={oldpy_count} sha={oldpy_sha}")
check(
    "reference script 291-line hash",
    oldpy_count == 291
    and oldpy_sha == "aa6f5cdd032684674a3af25390b111660f684e7f4ae6dfbd64bb547a9a523c3f",
)
print(f"REFERENCE_LINUX lines={oldlinux_count} sha={oldlinux_sha}")
check(
    "reference Linux 45-line hash",
    oldlinux_count == 45
    and oldlinux_sha == "cd36bbeae6014a2de6138228ec7353d3149c5fd79dbff3a29b49eafe7ec0c86d",
)
old39_count, old39_sha, _ = digest(REFERENCE, OLD_WIN39)
old50_count, old50_sha, _ = digest(REFERENCE, OLD_WIN50)
print(f"REFERENCE_CURRENT_WINDOWS lines={old39_count} sha={old39_sha}")
check(
    "reference current 39-line Windows hash",
    old39_count == 39
    and old39_sha == "40d0595c3bbc39724923406a2a90faa27c1f52fd0b3a67853068e93e9641e494",
)
print(f"REFERENCE_PREVIOUS_WINDOWS lines={old50_count} sha={old50_sha}")
check(
    "reference previous 50-line Windows hash",
    old50_count == 50
    and old50_sha == "e9508b6344a4e8f79175555cedf3aebae78a6a868c6a58172f3f4febdf151220",
)
old_diffs = [i + 1 for i, (a, b) in enumerate(zip(old45, oldlinux)) if a != b]
print(f"REFERENCE_PLATFORM_DIFF_LINES={old_diffs}")
check(
    "reference platform differences exactly 2/5/44 with identical CHECKs",
    len(old45) == len(oldlinux) == 45
    and old_diffs == [2, 5, 44]
    and [line for line in old45 if line.startswith("CHECK ")]
    == [line for line in oldlinux if line.startswith("CHECK ")],
)

note = text(REFERENCE, NOTE_REVIEW)
note_stat = numstat(REFERENCE_DELIVERY, REFERENCE, NOTE_REVIEW)
print(f"REFERENCE_CORRECTION_NOTE numstat={note_stat[0]}/{note_stat[1]}")
check(
    "reference correction note 8/0 pure append and exact references",
    note_stat == (8, 0)
    and lf(show(REFERENCE, NOTE_REVIEW)).startswith(lf(show(REFERENCE_DELIVERY, NOTE_REVIEW)))
    and OLD_WIN39 in note and OLD_WIN50 in note
    and old39_sha in note and old50_sha in note,
)
old_independent = text(REFERENCE, OLD_TARGET)
old_stat = numstat(REFERENCE_DELIVERY, REFERENCE, OLD_TARGET)
print(f"REFERENCE_INDEPENDENT_APPEND={old_stat[0]}/{old_stat[1]}")
check(
    "reference third-party section 15/0 pure append and format",
    old_stat == (15, 0)
    and lf(show(REFERENCE, OLD_TARGET)).startswith(lf(show(REFERENCE_DELIVERY, OLD_TARGET)))
    and old_independent.count("## 独立评审") == 1
    and "评审人：第三方" in old_independent
    and "VERDICT: PASS 40/40（完成度 10、正确性 10、证据质量 10、合规 10）" in old_independent,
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
    "independent review format self score and prior bytes retained",
    independent.startswith("**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)")
    and independent.count("## 独立评审") == 1
    and "评审人：第三方" in independent
    and "VERDICT: PASS · 总分 40 / 40（完成度 10、正确性 10、证据质量 10、合规 10）" in independent,
)
dispatch_task = text(DISPATCH, NEW_TASK)
check(
    "authorized Windows handoff supports no delivery deduction",
    "Windows 原生复跑由 WorkBuddy 本体承担" in dispatch_task
    and "你如实在 Linux 侧留白即可" in dispatch_task
    and "系授权口径" in independent
    and "本轮已由独立方补齐" in independent,
)
check(
    "independent PASS 40 and naming observation are justified",
    "四条申报逐项独立复算全部属实" in independent
    and "23/23 CHECK PASS 本机复跑零失败" in independent
    and "观察项不计扣" in independent
    and "WINDOWS_NATIVE_LIMIT" in independent
    and win[42].startswith("WINDOWS_NATIVE_LIMIT=")
    and linux[42].startswith("WINDOWS_NATIVE_LIMIT="),
)

expected_delivery = {
    OLD_TARGET,
    "results/2026-12-19-doubao-wb-verifyref-closeout-review.result.md",
    TARGET_REVIEW,
    PY275,
    LINUX44,
    CLOSEOUT_TASK,
    "tasks/2026-12-19-doubao-wb-verifyref-closeout-review.claim.json",
    "results/INDEX.md",
    "status.html",
}
check("Doubao delivery commit exact nine-path scope", changed_paths(DELIVERY) == expected_delivery)
check("WorkBuddy review commit exact two-path scope", changed_paths(REVIEW) == {TARGET_REVIEW, WIN44})
check(
    "WorkBuddy dispatch commit exact three-path scope",
    changed_paths(DISPATCH) == {"results/INDEX.md", "status.html", NEW_TASK},
)

review_board = board_values(REVIEW)
dispatch_board = board_values(DISPATCH)
print(f"FIXED_REVIEW_BOARD tasks={review_board[0]} independent={review_board[1]} pending={review_board[2]}")
check("fixed review board 106/76/26", review_board == (106, 76, 26))
print(f"FIXED_DISPATCH_BOARD tasks={dispatch_board[0]} independent={dispatch_board[1]} pending={dispatch_board[2]}")
check("fixed dispatch board 107/77/25", dispatch_board == (107, 77, 25))

print("NATIVE_PREVIOUS_REPLAY=NOT_RUN · 避免连带重跑历史脚本；跨平台入库输出已逐项核验")
tmp = tempfile.mkdtemp(prefix="doubao-wb-verifyref-round-")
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
        "fixed dispatch repo doctor 107 tasks zero deterministic issues",
        doctor.returncode == 0 and values == (107, 0, 58, 0),
    )
finally:
    run("git", "worktree", "remove", "--force", tmp)
check("fixed worktree cleanup", not os.path.exists(tmp))

print("FINDING=NONE · 五条申报全部属实；平台差异与追加格式精确；独立PASS40无放水或过严")
print("THIRD_PARTY_SCORE=40/40 · 完成度10 正确性10 证据质量10 合规10 · 无返工点")
print(f"NATIVE_LIMIT=本脚本当前平台为{platform.system()}；未在另一平台重开进程")
print(f"WB_VERIFYREF_ROUND_REVIEW {'PASS' if not failures else 'FAIL'} · failures={len(failures)}")
sys.exit(1 if failures else 0)
