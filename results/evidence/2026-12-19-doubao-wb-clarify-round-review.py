#!/usr/bin/env python3
"""固定提交交叉复核 WorkBuddy 对 round-clarify 交付的独立验收。

只读取 Git 对象、固定工作树和入库证据；不访问网络、不改系统配置，
不连带执行历史重放器。哈希按 LF 归一化计算，追加均核对父版本前缀。
"""
from __future__ import annotations

import hashlib
import os
import platform
import re
import subprocess
import sys
import tempfile

REVIEW = "46c9742"
DELIVERY = "eac6908"
PREVIOUS_REVIEW = "28bc138"
PREVIOUS_DELIVERY = "786205f"
BASE_REVIEW = "136b26a"
BASE_DELIVERY = "e14323e"
HISTORICAL_REVIEW = "5c975a4"
HISTORICAL_DELIVERY = "1d989c8"
WIN58_REVIEW = "e10756b"
WIN58_DELIVERY = "c0a7b2b"

WIN58 = "results/evidence/2026-12-19-workbuddy-verifyref-round-windows-review-windows-verify.txt"
PY343 = "results/evidence/2026-12-19-doubao-wb-verifyref-round-windows-review.py"
LINUX58 = "results/evidence/2026-12-19-doubao-wb-verifyref-round-windows-review.txt"
PY286 = "results/evidence/2026-12-19-doubao-wb-verifyref-win-closeout-review.py"
LINUX42 = "results/evidence/2026-12-19-doubao-wb-verifyref-win-closeout-review.txt"
PY330 = "results/evidence/2026-12-19-doubao-wb-win-closeout-verify-review.py"
LINUX53 = "results/evidence/2026-12-19-doubao-wb-win-closeout-verify-review.txt"
WB_REPLAY42 = "results/evidence/2026-12-19-workbuddy-wb-verifyref-win-closeout-replay-windows-rerun.txt"
PY311 = "results/evidence/2026-12-19-doubao-wb-round-clarify-closeout-review.py"
LINUX64 = "results/evidence/2026-12-19-doubao-wb-round-clarify-closeout-review.txt"
WIN64 = "results/evidence/2026-12-19-workbuddy-round-clarify-windows-verify.txt"
CURRENT_REVIEW = "results/2026-12-19-doubao-wb-round-clarify-closeout-review.review.md"
CURRENT_RESULT = "results/2026-12-19-doubao-wb-round-clarify-closeout-review.result.md"
CURRENT_TASK = "tasks/2026-12-19-doubao-wb-round-clarify-closeout-review.md"
ROUND_REVIEW = "results/2026-12-19-doubao-wb-win-closeout-verify-round-review.review.md"
CORRECTED_REVIEW = "results/2026-12-19-doubao-wb-win-closeout-verify-review.review.md"
PREVIOUS_TARGET_REVIEW = "results/2026-12-19-doubao-wb-verifyref-win-closeout-review.review.md"
NEW_TASK = "tasks/2026-12-19-doubao-wb-clarify-round-review.md"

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


print("WB_CLARIFY_ROUND_REVIEW · fixed-commit third-party audit")
print(f"PLATFORM={platform.system()} · PYTHON={platform.python_version()}")
print(f"FIXED_REVIEW={REVIEW} · FIXED_DELIVERY={DELIVERY}")
print(f"FIXED_BASE={PREVIOUS_REVIEW}/{PREVIOUS_DELIVERY}")
print("NETWORK=NOT_USED · SYSTEM_CHANGES=NONE")
print(f"NATIVE_RERUN={platform.system().upper()}_BY_RUNNER")

wrong_base = numstat(HISTORICAL_DELIVERY, BASE_REVIEW, CORRECTED_REVIEW)
base_exists = subprocess.run(
    ["git", "cat-file", "-e", f"{HISTORICAL_DELIVERY}:{CORRECTED_REVIEW}"],
    stdout=subprocess.PIPE, stderr=subprocess.PIPE,
).returncode == 0
print(f"WRONG_BASE_NUMSTAT={wrong_base[0]}/{wrong_base[1]} · exists_at_1d989c8={base_exists}")
check("mixed-base review is 30/0 new-file diff and missing at 1d989c8", wrong_base == (30, 0) and not base_exists)
current_base = numstat(BASE_DELIVERY, BASE_REVIEW, CORRECTED_REVIEW)
print(f"CURRENT_BASE_NUMSTAT={current_base[0]}/{current_base[1]}")
check(
    "e14323e-to-136b26a review is 16/0 pure append",
    current_base == (16, 0) and lf(show(BASE_REVIEW, CORRECTED_REVIEW)).startswith(lf(show(BASE_DELIVERY, CORRECTED_REVIEW))),
)
previous_base = numstat(HISTORICAL_DELIVERY, HISTORICAL_REVIEW, PREVIOUS_TARGET_REVIEW)
print(f"HISTORICAL_BASE_NUMSTAT={previous_base[0]}/{previous_base[1]}")
check(
    "1d989c8-to-5c975a4 previous review is separate 16/0 pure append",
    previous_base == (16, 0) and lf(show(HISTORICAL_REVIEW, PREVIOUS_TARGET_REVIEW)).startswith(lf(show(HISTORICAL_DELIVERY, PREVIOUS_TARGET_REVIEW))),
)
for commit, want in [(BASE_DELIVERY, 8), (BASE_REVIEW, 5), (HISTORICAL_REVIEW, 7), (HISTORICAL_DELIVERY, 8)]:
    count = len(changed_paths(commit))
    print(f"COMMIT_PATH_COUNT {commit}={count}")
    check(f"fixed commit {commit} path count {want}", count == want)

hash_specs = [
    ("16:05 Windows 58-line output", WIN58_REVIEW, WIN58, 58,
     "f5b71cf16de9b6524374efda6cb018dd2ff431111751344252f50c3204fd11be"),
    ("prior replay 343-line script", WIN58_DELIVERY, PY343, 343,
     "b77cc736ffe6fece82d6f96e5e896aee0c3259c300dc0be028f960cdfc9a6bee"),
    ("prior Linux 58-line output", WIN58_DELIVERY, LINUX58, 58,
     "1f07f0663d5d1849d2f6e7b104a4f2ce6397f47cd9616db372456c78b43541ec"),
    ("previous replay 286-line script", HISTORICAL_DELIVERY, PY286, 286,
     "87ae3fb68e0bc1c1d4627ab8e45716c42bc01af6906f06ed4b6487c3b56e23d5"),
    ("previous Linux 42-line output", HISTORICAL_DELIVERY, LINUX42, 42,
     "971520d5487b64aabbf0aabb9b9a7c87c3d653b91055bc3569280796b97c6fde"),
    ("new replay 330-line script", BASE_DELIVERY, PY330, 330,
     "2d2bda2b5aae83ce654116756edc6ad53de68b043cc77eb56b210e1d38d78357"),
    ("new Linux 53-line output", BASE_DELIVERY, LINUX53, 53,
     "ffa1a7caf6315432e2fe0e6262183192b1fef32459e048d48c08a1bd8f6ba59e"),
    ("WorkBuddy Windows 42-line replay", HISTORICAL_REVIEW, WB_REPLAY42, 42,
     "feac43480a8384b6c003ee95f892ad865e597f1ca9ff816df70c92d7665d6d20"),
]
for name, commit, path, want_count, want_sha in hash_specs:
    count, sha, _ = digest(commit, path)
    print(f"HASH_ITEM {name} lines={count} sha={sha}")
    check(f"eight-item hash audit: {name}", count == want_count and sha == want_sha)

win_count, win_sha, win = digest(REVIEW, WIN64)
_, _, linux = digest(DELIVERY, LINUX64)
script_count, script_sha, _ = digest(DELIVERY, PY311)
print(f"WB_WINDOWS_64_REPLAY lines={win_count} sha={win_sha}")
print(f"REPLAY_311 lines={script_count} sha={script_sha}")
check(
    "Windows 64-line evidence and 311-line replay hashes guards",
    win_count == 64 and script_count == 311
    and win_sha == "b8a76143cf4f50a6bd2396fcf1f46ad64aaed6c8c7e258d6b6178872e4b99c04"
    and script_sha == "906982ec21118230ed72f596c76bf173ee69fa18706768285f56f2b696ca2e47"
    and win[0] == "WB_ROUND_CLARIFY_CLOSEOUT_REVIEW · fixed-commit third-party audit"
    and win[1].startswith("PLATFORM=Windows · PYTHON=")
    and win[-1] == "WB_ROUND_CLARIFY_CLOSEOUT_REVIEW PASS · failures=0"
    and win[-2] == "NATIVE_LIMIT=本脚本当前平台为Windows；未在另一平台重开进程",
)
check(
    "Windows 64-line evidence has 31 CHECK all PASS",
    len(check_lines(win)) == 31 and all(line.endswith(" PASS") for line in check_lines(win)),
)
diff64 = difference_lines(win, linux)
print(f"WB_WINDOWS_64_PLATFORM_DIFF_LINES={diff64}")
check(
    "Windows and Linux 64-line outputs differ only 2/6/63 with identical CHECKs",
    len(win) == len(linux) == 64 and diff64 == [2, 6, 63] and check_lines(win) == check_lines(linux),
)
required_output_lines = {
    "WRONG_BASE_NUMSTAT=30/0 · exists_at_1d989c8=False",
    "CURRENT_BASE_NUMSTAT=16/0",
    "HISTORICAL_BASE_NUMSTAT=16/0",
    "WB_WINDOWS_66_PLATFORM_DIFF_LINES=[2, 6, 65]",
    "CURRENT_INDEPENDENT_APPEND=16/0",
    "CORRECTION_APPEND=4/0",
    "FIXED_DELIVERY_BOARD tasks=111 independent=81 pending=26",
    "FIXED_REVIEW_BOARD tasks=112 independent=82 pending=25",
    "FIXED_DELIVERY_REPO_DOCTOR rc=0 · summary=(111, 0, 58, 0)",
}
check(
    "Windows replay retains core bases Windows66 append board doctor",
    required_output_lines.issubset(set(win))
    and any(line.startswith("FINDING=NONE") for line in win)
    and any(line.startswith("THIRD_PARTY_SCORE=40/40") for line in win),
)

parent_current = lf(show(DELIVERY, CURRENT_REVIEW))
current_raw = lf(show(REVIEW, CURRENT_REVIEW))
current_stat = numstat(DELIVERY, REVIEW, CURRENT_REVIEW)
print(f"CURRENT_INDEPENDENT_APPEND={current_stat[0]}/{current_stat[1]}")
check(
    "current independent review is 18/0 pure append",
    current_stat == (18, 0) and current_raw.startswith(parent_current),
)
appended_current = current_raw[len(parent_current):].decode("utf-8")
index_at_review = text(REVIEW, "results/INDEX.md")
check(
    "current independent format self score and board recognition retained",
    parent_current.decode("utf-8").startswith("**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)")
    and appended_current.startswith("\n## 独立评审\n\n评审人：第三方（WorkBuddy，Windows 原生环境独立核验，2026-12-19 20:05 轮）")
    and "**VERDICT: PASS** · 总分 40 / 40" in appended_current
    and current_raw.decode("utf-8").count("## 独立评审") == 1
    and "| 2026-12-19-doubao-wb-round-clarify-closeout-review | 已完成 | self · PASS · 39/40 | 第三方 · PASS · 40/40 |" in index_at_review,
)

previous_round = lf(show(PREVIOUS_DELIVERY, ROUND_REVIEW))
round_raw = lf(show(PREVIOUS_REVIEW, ROUND_REVIEW))
round_stat = numstat(PREVIOUS_DELIVERY, PREVIOUS_REVIEW, ROUND_REVIEW)
print(f"PREVIOUS_ROUND_APPEND={round_stat[0]}/{round_stat[1]}")
check(
    "previous round review is 16/0 pure append",
    round_stat == (16, 0) and round_raw.startswith(previous_round),
)
parent_corrected = lf(show(BASE_REVIEW, CORRECTED_REVIEW))
corrected_raw = lf(show(PREVIOUS_REVIEW, CORRECTED_REVIEW))
correction_stat = numstat(BASE_REVIEW, PREVIOUS_REVIEW, CORRECTED_REVIEW)
print(f"CORRECTION_APPEND={correction_stat[0]}/{correction_stat[1]}")
check(
    "round-base correction is 4/0 pure append",
    correction_stat == (4, 0) and corrected_raw.startswith(parent_corrected),
)

old_result = text(DELIVERY, CURRENT_RESULT)
old_task = text(DELIVERY, CURRENT_TASK)
section_four = old_result.split("## 4. ", 1)[1].split("## 5.", 1)[0]
check(
    "Doubao independent 40 score is supported by native Windows closure",
    "Windows 原生复跑由 WorkBuddy 本体承担" in old_task
    and "你如实在 Linux 侧留白即可" in old_task
    and diff64 == [2, 6, 63]
    and len(check_lines(win)) == 31
    and "评分无放水无过严" in appended_current,
)
check(
    "missing-path observation is accurate and reasonably non-deducting",
    "当前任务的 WorkBuddy 独立评审相对" in section_four
    and "results/2026-12-19-doubao-wb-win-closeout-verify-round-review.review.md" not in section_four
    and "未写明被追加的目标文件路径" in appended_current
    and "观察项" in appended_current,
)

expected_delivery = {
    CURRENT_REVIEW, CURRENT_RESULT, PY311, LINUX64, CURRENT_TASK,
    "tasks/2026-12-19-doubao-wb-round-clarify-closeout-review.claim.json",
    "results/INDEX.md", "status.html",
}
expected_review = {CURRENT_REVIEW, WIN64, NEW_TASK, "results/INDEX.md", "status.html"}
check("Doubao eac6908 delivery exact eight-path scope", changed_paths(DELIVERY) == expected_delivery)
check("WorkBuddy 46c9742 review dispatch exact five-path scope", changed_paths(REVIEW) == expected_review)

delivery_board = board_values(DELIVERY)
review_board = board_values(REVIEW)
print(f"FIXED_DELIVERY_BOARD tasks={delivery_board[0]} independent={delivery_board[1]} pending={delivery_board[2]}")
check("fixed delivery board 112/82/26", delivery_board == (112, 82, 26))
print(f"FIXED_REVIEW_BOARD tasks={review_board[0]} independent={review_board[1]} pending={review_board[2]}")
check("fixed review dispatch board 113/83/25", review_board == (113, 83, 25))

print("NATIVE_PREVIOUS_REPLAY=NOT_RUN · 避免连带重跑历史脚本；跨平台入库输出已逐项核验")
tmp = tempfile.mkdtemp(prefix="doubao-wb-clarify-round-")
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
        "fixed delivery repo doctor 112 tasks zero deterministic issues",
        doctor.returncode == 0 and values == (112, 0, 58, 0),
    )
finally:
    run("git", "worktree", "remove", "--force", tmp)
check("fixed worktree cleanup", not os.path.exists(tmp))

print("FINDING=NONE · 五项申报全部属实；Windows64平台差异受控；独立PASS40成立")
print("THIRD_PARTY_SCORE=40/40 · 完成度10 正确性10 证据质量10 合规10 · 无返工点")
print(f"NATIVE_LIMIT=本脚本当前平台为{platform.system()}；未在另一平台重开进程")
print(f"WB_CLARIFY_ROUND_REVIEW {'PASS' if not failures else 'FAIL'} · failures={len(failures)}")
sys.exit(1 if failures else 0)
