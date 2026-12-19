#!/usr/bin/env python3
"""固定提交交叉复核 WorkBuddy 的 win-closeout-verify Windows 独立验收。

只读取 Git 对象、固定工作树和入库证据；不访问网络、不改系统配置，
不连带执行历史重放器。哈希按 LF 归一化计算，轮次与追加基准分别核验。
"""
from __future__ import annotations

import hashlib
import os
import platform
import re
import subprocess
import sys
import tempfile

REVIEW = "136b26a"
DELIVERY = "e14323e"
PREVIOUS_REVIEW = "5c975a4"
PREVIOUS_DELIVERY = "1d989c8"
WIN58_REVIEW = "e10756b"
WIN58_DELIVERY = "c0a7b2b"
ROUND_REVIEW = "d0a76da"
ROUND_DELIVERY = "8ba51ca"
VERIFYREF_REVIEW = "584c38b"
VERIFYREF_DELIVERY = "473a5b5"
PATHCOUNT_REVIEW = "fdc6b63"
PATHCOUNT_DELIVERY = "4d3d0cc"

WIN58 = "results/evidence/2026-12-19-workbuddy-verifyref-round-windows-review-windows-verify.txt"
PY343 = "results/evidence/2026-12-19-doubao-wb-verifyref-round-windows-review.py"
LINUX58 = "results/evidence/2026-12-19-doubao-wb-verifyref-round-windows-review.txt"
PY286 = "results/evidence/2026-12-19-doubao-wb-verifyref-win-closeout-review.py"
LINUX42 = "results/evidence/2026-12-19-doubao-wb-verifyref-win-closeout-review.txt"
PY330 = "results/evidence/2026-12-19-doubao-wb-win-closeout-verify-review.py"
LINUX53 = "results/evidence/2026-12-19-doubao-wb-win-closeout-verify-review.txt"
WB_REPLAY42 = "results/evidence/2026-12-19-workbuddy-wb-verifyref-win-closeout-replay-windows-rerun.txt"
WIN53 = "results/evidence/2026-12-19-workbuddy-verifyref-round-windows-verify.txt"
LINUX53_OLD = "results/evidence/2026-12-19-doubao-wb-verifyref-round-review.txt"
WIN44 = "results/evidence/2026-12-19-workbuddy-verifyref-windows-verify.txt"
LINUX44 = "results/evidence/2026-12-19-doubao-wb-verifyref-closeout-review.txt"
WIN45 = "results/evidence/2026-12-19-workbuddy-pathcount-verify-windows-verify.txt"
LINUX45 = "results/evidence/2026-12-19-doubao-wb-pathcount-verify-review.txt"
TARGET_REVIEW = "results/2026-12-19-doubao-wb-win-closeout-verify-review.review.md"
PREVIOUS_TARGET_REVIEW = "results/2026-12-19-doubao-wb-verifyref-win-closeout-review.review.md"
OLD_RESULT = "results/2026-12-19-doubao-wb-win-closeout-verify-review.result.md"
OLD_TASK = "tasks/2026-12-19-doubao-wb-win-closeout-verify-review.md"
NEW_TASK = "tasks/2026-12-19-doubao-wb-win-closeout-verify-round-review.md"
WIN53_NEW = "results/evidence/2026-12-19-workbuddy-wb-win-closeout-verify-review-windows-verify.txt"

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


print("WB_WIN_CLOSEOUT_VERIFY_ROUND_REVIEW · fixed-commit third-party audit")
print(f"PLATFORM={platform.system()} · PYTHON={platform.python_version()}")
print(f"FIXED_REVIEW={REVIEW} · FIXED_DELIVERY={DELIVERY}")
print(f"FIXED_PREVIOUS={PREVIOUS_REVIEW}/{PREVIOUS_DELIVERY}")
print("NETWORK=NOT_USED · SYSTEM_CHANGES=NONE")
print(f"NATIVE_RERUN={platform.system().upper()}_BY_RUNNER")

hash_specs = [
    ("16:05 Windows 58-line output", WIN58_REVIEW, WIN58, 58,
     "f5b71cf16de9b6524374efda6cb018dd2ff431111751344252f50c3204fd11be"),
    ("prior replay 343-line script", WIN58_DELIVERY, PY343, 343,
     "b77cc736ffe6fece82d6f96e5e896aee0c3259c300dc0be028f960cdfc9a6bee"),
    ("prior Linux 58-line output", WIN58_DELIVERY, LINUX58, 58,
     "1f07f0663d5d1849d2f6e7b104a4f2ce6397f47cd9616db372456c78b43541ec"),
    ("previous replay 286-line script", PREVIOUS_DELIVERY, PY286, 286,
     "87ae3fb68e0bc1c1d4627ab8e45716c42bc01af6906f06ed4b6487c3b56e23d5"),
    ("previous Linux 42-line output", PREVIOUS_DELIVERY, LINUX42, 42,
     "971520d5487b64aabbf0aabb9b9a7c87c3d653b91055bc3569280796b97c6fde"),
    ("new replay 330-line script", DELIVERY, PY330, 330,
     "2d2bda2b5aae83ce654116756edc6ad53de68b043cc77eb56b210e1d38d78357"),
    ("new Linux 53-line output", DELIVERY, LINUX53, 53,
     "ffa1a7caf6315432e2fe0e6262183192b1fef32459e048d48c08a1bd8f6ba59e"),
    ("WorkBuddy Windows 42-line replay", PREVIOUS_REVIEW, WB_REPLAY42, 42,
     "feac43480a8384b6c003ee95f892ad865e597f1ca9ff816df70c92d7665d6d20"),
]
for name, commit, path, want_count, want_sha in hash_specs:
    count, sha, _ = digest(commit, path)
    print(f"HASH_ITEM {name} lines={count} sha={sha}")
    check(f"eight-item hash audit: {name}", count == want_count and sha == want_sha)

pair_specs = [
    ("58", WIN58_REVIEW, WIN58, WIN58_DELIVERY, LINUX58, 58, [2, 7, 57], 29),
    ("53", ROUND_REVIEW, WIN53, ROUND_DELIVERY, LINUX53_OLD, 53, [2, 6, 52], 26),
    ("44", VERIFYREF_REVIEW, WIN44, VERIFYREF_DELIVERY, LINUX44, 44, [2, 5, 43], 23),
    ("45", PATHCOUNT_REVIEW, WIN45, PATHCOUNT_DELIVERY, LINUX45, 45, [2, 5, 44], 24),
    ("42", PREVIOUS_REVIEW, WB_REPLAY42, PREVIOUS_DELIVERY, LINUX42, 42, [2, 7, 41], 19),
]
for tag, wc, wp, lc, lp, count, want_diff, want_checks in pair_specs:
    _, _, win = digest(wc, wp)
    _, _, linux = digest(lc, lp)
    diffs = difference_lines(win, linux)
    print(f"PAIR_{tag}_LINE_PLATFORM_DIFF_LINES={diffs}")
    check(
        f"{tag}-line pair exact diff and identical CHECKs",
        len(win) == len(linux) == count
        and diffs == want_diff
        and len(check_lines(win)) == len(check_lines(linux)) == want_checks
        and check_lines(win) == check_lines(linux),
    )

parent_review = lf(show(DELIVERY, TARGET_REVIEW))
current_raw = lf(show(REVIEW, TARGET_REVIEW))
current_stat = numstat(DELIVERY, REVIEW, TARGET_REVIEW)
print(f"CURRENT_ROUND_INDEPENDENT_APPEND={current_stat[0]}/{current_stat[1]}")
check(
    "current round e14323e-to-136b26a independent review is 16/0 pure append",
    current_stat == (16, 0) and current_raw.startswith(parent_review),
)
appended = current_raw[len(parent_review):].decode("utf-8")
index_at_review = text(REVIEW, "results/INDEX.md")
check(
    "current independent format self score and board recognition retained",
    parent_review.decode("utf-8").startswith(
        "**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)"
    )
    and appended.startswith("\n## 独立评审\n\n评审人：第三方（WorkBuddy 本体，Windows 原生环境）")
    and "VERDICT: PASS · 总分 40 / 40" in appended
    and current_raw.decode("utf-8").count("## 独立评审") == 1
    and "| 2026-12-19-doubao-wb-win-closeout-verify-review | 已完成 | self · PASS · 39/40 | 第三方 · PASS · 40/40 |" in index_at_review,
)

previous_parent = lf(show(PREVIOUS_DELIVERY, PREVIOUS_TARGET_REVIEW))
previous_current = lf(show(PREVIOUS_REVIEW, PREVIOUS_TARGET_REVIEW))
previous_stat = numstat(PREVIOUS_DELIVERY, PREVIOUS_REVIEW, PREVIOUS_TARGET_REVIEW)
print(f"HISTORICAL_ROUND_INDEPENDENT_APPEND={previous_stat[0]}/{previous_stat[1]}")
check(
    "historical 1d989c8-to-5c975a4 review is a separate 16/0 pure append",
    previous_stat == (16, 0) and previous_current.startswith(previous_parent),
)
base_exists = subprocess.run(
    ["git", "cat-file", "-e", f"{PREVIOUS_DELIVERY}:{TARGET_REVIEW}"],
    stdout=subprocess.PIPE, stderr=subprocess.PIPE,
).returncode == 0
wrong_base_stat = numstat(PREVIOUS_DELIVERY, REVIEW, TARGET_REVIEW)
print(
    f"MIXED_BASE_CURRENT_REVIEW exists_at_1d989c8={base_exists} "
    f"numstat_1d989c8_to_136b26a={wrong_base_stat[0]}/{wrong_base_stat[1]}"
)
check(
    "round-mixed baseline is not the claimed current 16/0 append",
    not base_exists and wrong_base_stat == (30, 0)
    and "相对 1d989c8" in appended and "5c975a4 恰 7" in appended,
)

expected_delivery = {
    TARGET_REVIEW, OLD_RESULT, PY330, LINUX53, OLD_TASK,
    "tasks/2026-12-19-doubao-wb-win-closeout-verify-review.claim.json",
    "results/INDEX.md", "status.html",
}
expected_review = {TARGET_REVIEW, WIN53_NEW, NEW_TASK, "results/INDEX.md", "status.html"}
expected_previous_review = {
    PREVIOUS_TARGET_REVIEW, WB_REPLAY42,
    "results/evidence/2026-12-19-workbuddy-wb-verifyref-win-closeout-windows-verify.py",
    "results/evidence/2026-12-19-workbuddy-wb-verifyref-win-closeout-windows-verify.txt",
    OLD_TASK, "results/INDEX.md", "status.html",
}
print(f"CURRENT_DELIVERY_PATHS={len(changed_paths(DELIVERY))}")
check("current Doubao e14323e delivery exact eight-path scope", changed_paths(DELIVERY) == expected_delivery)
print(f"CURRENT_REVIEW_PATHS={len(changed_paths(REVIEW))}")
check("current WorkBuddy 136b26a acceptance exact five-path scope", changed_paths(REVIEW) == expected_review)
print(f"HISTORICAL_REVIEW_PATHS={len(changed_paths(PREVIOUS_REVIEW))}")
check("historical WorkBuddy 5c975a4 acceptance exact seven-path scope", changed_paths(PREVIOUS_REVIEW) == expected_previous_review)

win53_count, win53_sha, win53 = digest(REVIEW, WIN53_NEW)
_, _, linux53 = digest(DELIVERY, LINUX53)
print(f"WB_WINDOWS_53_REPLAY lines={win53_count} sha={win53_sha}")
check(
    "WorkBuddy Windows 53-line hash native header and final guards",
    win53_count == 53
    and win53_sha == "1cf031e726612d4ee98a2b11dbe09ed4caedb0ebe1fbbe51a7037d89eed0e23f"
    and win53[0] == "WB_WIN_CLOSEOUT_VERIFY_REVIEW · fixed-commit third-party audit"
    and win53[1].startswith("PLATFORM=Windows · PYTHON=")
    and win53[-1] == "WB_WIN_CLOSEOUT_VERIFY_REVIEW PASS · failures=0"
    and "FINDING=NONE" in win53[-4]
    and "THIRD_PARTY_SCORE=40/40" in win53[-3]
    and win53[-2] == "NATIVE_LIMIT=本脚本当前平台为Windows；未在另一平台重开进程",
)
check(
    "WorkBuddy Windows 53-line replay has 25 CHECK all PASS",
    len(check_lines(win53)) == 25
    and all(line.endswith(" PASS") for line in check_lines(win53)),
)
diff53 = difference_lines(win53, linux53)
print(f"WB_WINDOWS_53_PLATFORM_DIFF_LINES={diff53}")
check(
    "Windows and Linux 53-line outputs differ only 2/6/52 with identical CHECKs",
    len(win53) == len(linux53) == 53
    and diff53 == [2, 6, 52]
    and check_lines(win53) == check_lines(linux53),
)

old_task = text(DELIVERY, OLD_TASK)
old_result = text(DELIVERY, OLD_RESULT)
check(
    "Doubao independent 40 score remains supported by authorized Windows handoff",
    "Windows 原生复跑由 WorkBuddy 本体承担" in old_task
    and "你如实在 Linux 侧留白即可" in old_task
    and diff53 == [2, 6, 52]
    and len(check_lines(win53)) == 25
    and "无扣分项" in appended,
)
check(
    "extra Windows regression statement was prudently excluded from scoring",
    "四套 Windows 业务回归" in old_result
    and "本结果不将其作为评分证据" in old_result
    and "不对其实跑状态作超出证据的确认" in old_result
    and "观察项不计扣" in appended,
)

delivery_board = board_values(DELIVERY)
review_board = board_values(REVIEW)
print(f"FIXED_DELIVERY_BOARD tasks={delivery_board[0]} independent={delivery_board[1]} pending={delivery_board[2]}")
check("fixed delivery board 110/80/26", delivery_board == (110, 80, 26))
print(f"FIXED_REVIEW_BOARD tasks={review_board[0]} independent={review_board[1]} pending={review_board[2]}")
check("fixed review dispatch board 111/81/25", review_board == (111, 81, 25))

print("NATIVE_PREVIOUS_REPLAY=NOT_RUN · 避免连带重跑历史脚本；跨平台入库输出已逐项核验")
tmp = tempfile.mkdtemp(prefix="doubao-wb-win-closeout-verify-round-")
os.rmdir(tmp)
try:
    run("git", "worktree", "add", "--detach", tmp, DELIVERY)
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
    print(f"FIXED_DELIVERY_REPO_DOCTOR rc={doctor.returncode} · summary={values}")
    check(
        "fixed delivery repo doctor 110 tasks zero deterministic issues",
        doctor.returncode == 0 and values == (110, 0, 58, 0),
    )
finally:
    run("git", "worktree", "remove", "--force", tmp)
check("fixed worktree cleanup", not os.path.exists(tmp))

print("FINDING=ROUND_BASE_MIXUP · 第3条混用上一轮与本轮；其余申报属实")
print("DOUBAO_DELIVERY_INDEPENDENT_SCORE=40/40_UPHELD · Windows留白已补齐，观察项划界审慎")
print("THIRD_PARTY_SCORE=39/40 · 完成度10 正确性9 证据质量10 合规10 · 轮次/基准指代扣1")
print("REWORK=纯追加澄清e14323e→136b26a为16/0且136b26a为5路径；历史1d989c8→5c975a4另列；无需重跑Windows")
print(f"NATIVE_LIMIT=本脚本当前平台为{platform.system()}；未在另一平台重开进程")
print(f"WB_WIN_CLOSEOUT_VERIFY_ROUND_REVIEW {'PASS' if not failures else 'FAIL'} · failures={len(failures)}")
sys.exit(1 if failures else 0)
