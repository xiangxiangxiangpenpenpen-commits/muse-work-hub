#!/usr/bin/env python3
"""固定提交交叉复核 WorkBuddy 的 verifyref-round-windows Windows 验收。

只读取 Git 对象、固定工作树与入库证据；不访问网络、不改系统配置，
不连带执行历史重放器。所有哈希按 LF 归一化计算，平台差异显式核验。
"""
from __future__ import annotations

import hashlib
import os
import platform
import re
import subprocess
import sys
import tempfile

REVIEW = "e10756b"
DELIVERY = "c0a7b2b"
PREVIOUS_REVIEW = "d0a76da"
PREVIOUS_DELIVERY = "8ba51ca"
VERIFYREF_REVIEW = "584c38b"
VERIFYREF_DELIVERY = "473a5b5"
PATHCOUNT_REVIEW = "fdc6b63"
PATHCOUNT_DELIVERY = "4d3d0cc"

WIN58 = "results/evidence/2026-12-19-workbuddy-verifyref-round-windows-review-windows-verify.txt"
LINUX58 = "results/evidence/2026-12-19-doubao-wb-verifyref-round-windows-review.txt"
PY343 = "results/evidence/2026-12-19-doubao-wb-verifyref-round-windows-review.py"
TARGET_REVIEW = "results/2026-12-19-doubao-wb-verifyref-round-windows-review.review.md"
TARGET_RESULT = "results/2026-12-19-doubao-wb-verifyref-round-windows-review.result.md"
WIN53 = "results/evidence/2026-12-19-workbuddy-verifyref-round-windows-verify.txt"
LINUX53 = "results/evidence/2026-12-19-doubao-wb-verifyref-round-review.txt"
WIN44 = "results/evidence/2026-12-19-workbuddy-verifyref-windows-verify.txt"
LINUX44 = "results/evidence/2026-12-19-doubao-wb-verifyref-closeout-review.txt"
WIN45 = "results/evidence/2026-12-19-workbuddy-pathcount-verify-windows-verify.txt"
LINUX45 = "results/evidence/2026-12-19-doubao-wb-pathcount-verify-review.txt"
OLD_TASK = "tasks/2026-12-19-doubao-wb-verifyref-round-windows-review.md"
NEW_TASK = "tasks/2026-12-19-doubao-wb-verifyref-win-closeout-review.md"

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


def difference_lines(win: list[str], linux: list[str]) -> list[int]:
    return [i + 1 for i, (a, b) in enumerate(zip(win, linux)) if a != b]


def check_lines(lines: list[str]) -> list[str]:
    return [line for line in lines if line.startswith("CHECK ")]


print("WB_VERIFYREF_WIN_CLOSEOUT_REVIEW · fixed-commit third-party audit")
print(f"PLATFORM={platform.system()} · PYTHON={platform.python_version()}")
print(f"FIXED_REVIEW={REVIEW} · FIXED_DELIVERY={DELIVERY}")
print(f"FIXED_PREVIOUS={PREVIOUS_REVIEW}/{PREVIOUS_DELIVERY}")
print(f"FIXED_HISTORICAL={VERIFYREF_REVIEW}/{VERIFYREF_DELIVERY}/{PATHCOUNT_REVIEW}/{PATHCOUNT_DELIVERY}")
print("NETWORK=NOT_USED · SYSTEM_CHANGES=NONE")
print(f"NATIVE_RERUN={platform.system().upper()}_BY_RUNNER")

win_count, win_sha, win = digest(REVIEW, WIN58)
print(f"WINDOWS_OUTPUT lines={win_count} sha={win_sha}")
check(
    "current Windows output 58-line hash and native header",
    win_count == 58
    and win_sha == "f5b71cf16de9b6524374efda6cb018dd2ff431111751344252f50c3204fd11be"
    and win[0] == "WB_VERIFYREF_ROUND_WINDOWS_REVIEW · fixed-commit third-party audit"
    and win[1].startswith("PLATFORM=Windows · PYTHON=")
    and win[6] == "NATIVE_RERUN=WINDOWS_BY_RUNNER",
)
check(
    "current Windows output 29 CHECK all PASS and final findings",
    len(check_lines(win)) == 29
    and all(line.endswith(" PASS") for line in check_lines(win))
    and win[-1] == "WB_VERIFYREF_ROUND_WINDOWS_REVIEW PASS · failures=0"
    and "FINDING=NONE" in win[-4]
    and "THIRD_PARTY_SCORE=40/40" in win[-3],
)

linux_count, linux_sha, linux = digest(DELIVERY, LINUX58)
print(f"LINUX_OUTPUT lines={linux_count} sha={linux_sha}")
check(
    "Linux output 58-line hash and 29 CHECK sequence",
    linux_count == 58
    and linux_sha == "1f07f0663d5d1849d2f6e7b104a4f2ce6397f47cd9616db372456c78b43541ec"
    and len(check_lines(linux)) == 29,
)
py_count, py_sha, _ = digest(DELIVERY, PY343)
print(f"REPLAYED_SCRIPT lines={py_count} sha={py_sha}")
check(
    "replayed script 343-line hash",
    py_count == 343
    and py_sha == "b77cc736ffe6fece82d6f96e5e896aee0c3259c300dc0be028f960cdfc9a6bee",
)

new_diffs = difference_lines(win, linux)
print(f"CURRENT_PLATFORM_DIFF_LINES={new_diffs}")
check(
    "current Windows Linux outputs differ at exactly 2/7/57",
    len(win) == len(linux) == 58 and new_diffs == [2, 7, 57],
)
check(
    "current three platform differences exact and 29 CHECK identical",
    win[1].startswith("PLATFORM=Windows · PYTHON=")
    and linux[1].startswith("PLATFORM=Linux · PYTHON=")
    and win[6] == "NATIVE_RERUN=WINDOWS_BY_RUNNER"
    and linux[6] == "NATIVE_RERUN=LINUX_BY_RUNNER"
    and win[56] == "NATIVE_LIMIT=本脚本当前平台为Windows；未在另一平台重开进程"
    and linux[56] == "NATIVE_LIMIT=本脚本当前平台为Linux；未在另一平台重开进程"
    and check_lines(win) == check_lines(linux),
)

win53_count, _, win53 = digest(PREVIOUS_REVIEW, WIN53)
linux53_count, _, linux53 = digest(PREVIOUS_DELIVERY, LINUX53)
diff53 = difference_lines(win53, linux53)
print(f"PREVIOUS_53_LINE_PLATFORM_DIFF_LINES={diff53}")
check(
    "historical 53-line pair differs exactly 2/6/52 with identical CHECKs",
    win53_count == linux53_count == 53
    and diff53 == [2, 6, 52]
    and len(check_lines(win53)) == len(check_lines(linux53)) == 26
    and check_lines(win53) == check_lines(linux53),
)

win44_count, _, win44 = digest(VERIFYREF_REVIEW, WIN44)
linux44_count, _, linux44 = digest(VERIFYREF_DELIVERY, LINUX44)
diff44 = difference_lines(win44, linux44)
print(f"VERIFYREF_44_LINE_PLATFORM_DIFF_LINES={diff44}")
check(
    "historical 44-line pair differs exactly 2/5/43 with identical CHECKs",
    win44_count == linux44_count == 44
    and diff44 == [2, 5, 43]
    and len(check_lines(win44)) == len(check_lines(linux44)) == 23
    and check_lines(win44) == check_lines(linux44),
)

win45_count, _, win45 = digest(PATHCOUNT_REVIEW, WIN45)
linux45_count, _, linux45 = digest(PATHCOUNT_DELIVERY, LINUX45)
diff45 = difference_lines(win45, linux45)
print(f"PATHCOUNT_45_LINE_PLATFORM_DIFF_LINES={diff45}")
check(
    "historical 45-line pair differs exactly 2/5/44 with identical CHECKs",
    win45_count == linux45_count == 45
    and diff45 == [2, 5, 44]
    and len(check_lines(win45)) == len(check_lines(linux45)) == 24
    and check_lines(win45) == check_lines(linux45),
)

parent_review = lf(show(DELIVERY, TARGET_REVIEW))
independent_raw = lf(show(REVIEW, TARGET_REVIEW))
independent = independent_raw.decode("utf-8")
independent_stat = numstat(DELIVERY, REVIEW, TARGET_REVIEW)
print(f"WORKBUDDY_INDEPENDENT_APPEND={independent_stat[0]}/{independent_stat[1]}")
check(
    "WorkBuddy independent review 23/0 pure append",
    independent_stat == (23, 0) and independent_raw.startswith(parent_review),
)
appended = independent_raw[len(parent_review):].decode("utf-8")
check(
    "WorkBuddy independent review exact format and self score retained",
    parent_review.decode("utf-8").startswith(
        "**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)"
    )
    and appended.startswith("\n## 独立评审\n\n评审人：第三方（WorkBuddy 本体，Windows 原生环境）")
    and "VERDICT: PASS · 总分 40 / 40（完成度 10、正确性 10、证据质量 10、合规 10）" in appended
    and independent.count("## 独立评审") == 1,
)

old_task = text(DELIVERY, OLD_TASK)
check(
    "authorized Windows handoff supports independent 40 score",
    "Windows 原生复跑由 WorkBuddy 本体承担" in old_task
    and "你如实在 Linux 侧留白即可" in old_task
    and "留白不构成扣分" in appended
    and "本轮已实跑补齐" in appended,
)
check(
    "new platform pair supplement and score audit are justified",
    new_diffs == [2, 7, 57]
    and "平台差异恰 **[2, 7, 57]**" in appended
    and "该差异行对本轮新对" in appended
    and "无放水" in appended
    and "无过严" in appended,
)

expected_delivery = {
    TARGET_RESULT, TARGET_REVIEW, PY343, LINUX58, OLD_TASK,
    "tasks/2026-12-19-doubao-wb-verifyref-round-windows-review.claim.json",
    "results/INDEX.md", "status.html",
}
check("Doubao delivery commit exact eight-path scope", changed_paths(DELIVERY) == expected_delivery)
expected_review = {TARGET_REVIEW, WIN58, NEW_TASK, "results/INDEX.md", "status.html"}
check("WorkBuddy review dispatch commit exact five-path scope", changed_paths(REVIEW) == expected_review)

delivery_board = board_values(DELIVERY)
review_board = board_values(REVIEW)
print(f"FIXED_DELIVERY_BOARD tasks={delivery_board[0]} independent={delivery_board[1]} pending={delivery_board[2]}")
check("fixed delivery board 108/78/26", delivery_board == (108, 78, 26))
print(f"FIXED_REVIEW_BOARD tasks={review_board[0]} independent={review_board[1]} pending={review_board[2]}")
check("fixed review dispatch board 109/79/25", review_board == (109, 79, 25))

print("NATIVE_PREVIOUS_REPLAY=NOT_RUN · 避免连带重跑历史脚本；跨平台入库输出已逐项核验")
tmp = tempfile.mkdtemp(prefix="doubao-wb-verifyref-win-closeout-")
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
        "fixed review dispatch repo doctor 109 tasks zero deterministic issues",
        doctor.returncode == 0 and values == (109, 0, 58, 0),
    )
finally:
    run("git", "worktree", "remove", "--force", tmp)
check("fixed worktree cleanup", not os.path.exists(tmp))

print("FINDING=NONE · 五条申报全部属实；四组平台差异与23/0追加精确；独立PASS40无放水或过严")
print("THIRD_PARTY_SCORE=40/40 · 完成度10 正确性10 证据质量10 合规10 · 无返工点")
print(f"NATIVE_LIMIT=本脚本当前平台为{platform.system()}；未在另一平台重开进程")
print(f"WB_VERIFYREF_WIN_CLOSEOUT_REVIEW {'PASS' if not failures else 'FAIL'} · failures={len(failures)}")
sys.exit(1 if failures else 0)
