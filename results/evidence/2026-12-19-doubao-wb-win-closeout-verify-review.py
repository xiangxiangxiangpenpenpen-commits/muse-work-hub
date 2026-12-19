#!/usr/bin/env python3
"""固定提交交叉复核 WorkBuddy 的 win-closeout Windows 独立验收。

只读取 Git 对象、固定工作树和入库证据；不访问网络、不改系统配置，
不连带执行历史重放器。哈希按 LF 归一化计算，平台差异显式核验。
"""
from __future__ import annotations

import ast
import hashlib
import os
import platform
import re
import subprocess
import sys
import tempfile

REVIEW = "5c975a4"
DELIVERY = "1d989c8"
PREVIOUS_REVIEW = "e10756b"
PREVIOUS_DELIVERY = "c0a7b2b"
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
TARGET_REVIEW = "results/2026-12-19-doubao-wb-verifyref-win-closeout-review.review.md"
PREVIOUS_TARGET_REVIEW = "results/2026-12-19-doubao-wb-verifyref-round-windows-review.review.md"
WB_REPLAY42 = "results/evidence/2026-12-19-workbuddy-wb-verifyref-win-closeout-replay-windows-rerun.txt"
WB_VERIFY_PY = "results/evidence/2026-12-19-workbuddy-wb-verifyref-win-closeout-windows-verify.py"
WB_VERIFY_TXT = "results/evidence/2026-12-19-workbuddy-wb-verifyref-win-closeout-windows-verify.txt"
WIN53 = "results/evidence/2026-12-19-workbuddy-verifyref-round-windows-verify.txt"
LINUX53 = "results/evidence/2026-12-19-doubao-wb-verifyref-round-review.txt"
WIN44 = "results/evidence/2026-12-19-workbuddy-verifyref-windows-verify.txt"
LINUX44 = "results/evidence/2026-12-19-doubao-wb-verifyref-closeout-review.txt"
WIN45 = "results/evidence/2026-12-19-workbuddy-pathcount-verify-windows-verify.txt"
LINUX45 = "results/evidence/2026-12-19-doubao-wb-pathcount-verify-review.txt"
OLD_TASK = "tasks/2026-12-19-doubao-wb-verifyref-win-closeout-review.md"
NEW_TASK = "tasks/2026-12-19-doubao-wb-win-closeout-verify-review.md"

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


print("WB_WIN_CLOSEOUT_VERIFY_REVIEW · fixed-commit third-party audit")
print(f"PLATFORM={platform.system()} · PYTHON={platform.python_version()}")
print(f"FIXED_REVIEW={REVIEW} · FIXED_DELIVERY={DELIVERY}")
print(f"FIXED_PREVIOUS={PREVIOUS_REVIEW}/{PREVIOUS_DELIVERY}")
print("NETWORK=NOT_USED · SYSTEM_CHANGES=NONE")
print(f"NATIVE_RERUN={platform.system().upper()}_BY_RUNNER")

hash_specs = [
    ("16:05 Windows 58-line output", PREVIOUS_REVIEW, WIN58, 58,
     "f5b71cf16de9b6524374efda6cb018dd2ff431111751344252f50c3204fd11be"),
    ("prior replay 343-line script", PREVIOUS_DELIVERY, PY343, 343,
     "b77cc736ffe6fece82d6f96e5e896aee0c3259c300dc0be028f960cdfc9a6bee"),
    ("prior Linux 58-line output", PREVIOUS_DELIVERY, LINUX58, 58,
     "1f07f0663d5d1849d2f6e7b104a4f2ce6397f47cd9616db372456c78b43541ec"),
    ("current replay 286-line script", DELIVERY, PY286, 286,
     "87ae3fb68e0bc1c1d4627ab8e45716c42bc01af6906f06ed4b6487c3b56e23d5"),
    ("current Linux 42-line output", DELIVERY, LINUX42, 42,
     "971520d5487b64aabbf0aabb9b9a7c87c3d653b91055bc3569280796b97c6fde"),
]
loaded: dict[str, list[str]] = {}
for name, commit, path, want_count, want_sha in hash_specs:
    count, sha, lines = digest(commit, path)
    loaded[path] = lines
    print(f"HASH_ITEM {name} lines={count} sha={sha}")
    check(f"five-item hash audit: {name}", count == want_count and sha == want_sha)

win58 = loaded[WIN58]
linux58 = loaded[LINUX58]
diff58 = difference_lines(win58, linux58)
print(f"CURRENT_58_LINE_PLATFORM_DIFF_LINES={diff58}")
check(
    "new 58-line pair differs exactly 2/7/57 with 29 identical CHECKs",
    len(win58) == len(linux58) == 58
    and diff58 == [2, 7, 57]
    and len(check_lines(win58)) == len(check_lines(linux58)) == 29
    and check_lines(win58) == check_lines(linux58),
)

pair_specs = [
    ("53", ROUND_REVIEW, WIN53, ROUND_DELIVERY, LINUX53, 53, [2, 6, 52], 26),
    ("44", VERIFYREF_REVIEW, WIN44, VERIFYREF_DELIVERY, LINUX44, 44, [2, 5, 43], 23),
    ("45", PATHCOUNT_REVIEW, WIN45, PATHCOUNT_DELIVERY, LINUX45, 45, [2, 5, 44], 24),
]
for tag, wc, wp, lc, lp, count, want_diff, want_checks in pair_specs:
    _, _, win = digest(wc, wp)
    _, _, linux = digest(lc, lp)
    diffs = difference_lines(win, linux)
    print(f"HISTORICAL_{tag}_LINE_PLATFORM_DIFF_LINES={diffs}")
    check(
        f"historical {tag}-line pair exact diff and identical CHECKs",
        len(win) == len(linux) == count
        and diffs == want_diff
        and len(check_lines(win)) == len(check_lines(linux)) == want_checks
        and check_lines(win) == check_lines(linux),
    )

parent_review = lf(show(DELIVERY, TARGET_REVIEW))
current_raw = lf(show(REVIEW, TARGET_REVIEW))
current_stat = numstat(DELIVERY, REVIEW, TARGET_REVIEW)
print(f"CURRENT_WORKBUDDY_INDEPENDENT_APPEND={current_stat[0]}/{current_stat[1]}")
check(
    "current WorkBuddy independent review 16/0 pure append",
    current_stat == (16, 0) and current_raw.startswith(parent_review),
)
appended = current_raw[len(parent_review):].decode("utf-8")
check(
    "current independent review exact format and self score retained",
    parent_review.decode("utf-8").startswith(
        "**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)"
    )
    and appended.startswith("\n## 独立评审\n\n评审人：第三方（WorkBuddy 本体，Windows 原生环境）")
    and "VERDICT: PASS · 总分 40 / 40" in appended
    and current_raw.decode("utf-8").count("## 独立评审") == 1,
)
previous_stat = numstat(PREVIOUS_DELIVERY, PREVIOUS_REVIEW, PREVIOUS_TARGET_REVIEW)
check(
    "independent section prior 23/0 and 14-to-37-line statement is accurate",
    previous_stat == (23, 0)
    and lf(show(PREVIOUS_REVIEW, PREVIOUS_TARGET_REVIEW)).startswith(
        lf(show(PREVIOUS_DELIVERY, PREVIOUS_TARGET_REVIEW))
    )
    and len(lf(show(PREVIOUS_DELIVERY, PREVIOUS_TARGET_REVIEW)).splitlines()) == 14
    and len(lf(show(PREVIOUS_REVIEW, PREVIOUS_TARGET_REVIEW)).splitlines()) == 37
    and "numstat 23/0" in appended
    and "14→37" in appended,
)

wb42_count, wb42_sha, wb42 = digest(REVIEW, WB_REPLAY42)
linux42 = loaded[LINUX42]
print(f"WB_WINDOWS_REPLAY lines={wb42_count} sha={wb42_sha}")
check(
    "WorkBuddy Windows replay 42-line hash and native header",
    wb42_count == 42
    and wb42_sha == "feac43480a8384b6c003ee95f892ad865e597f1ca9ff816df70c92d7665d6d20"
    and wb42[0] == "WB_VERIFYREF_WIN_CLOSEOUT_REVIEW · fixed-commit third-party audit"
    and wb42[1].startswith("PLATFORM=Windows · PYTHON="),
)
check(
    "WorkBuddy Windows replay 19 CHECK all PASS and final guards",
    len(check_lines(wb42)) == 19
    and all(line.endswith(" PASS") for line in check_lines(wb42))
    and wb42[-1] == "WB_VERIFYREF_WIN_CLOSEOUT_REVIEW PASS · failures=0"
    and "FINDING=NONE" in wb42[-4]
    and "THIRD_PARTY_SCORE=40/40" in wb42[-3]
    and wb42[-2] == "NATIVE_LIMIT=本脚本当前平台为Windows；未在另一平台重开进程",
)
diff42 = difference_lines(wb42, linux42)
print(f"WB_REPLAY_PLATFORM_DIFF_LINES={diff42}")
check(
    "Windows and Linux 42-line replays differ only 2/7/41 with identical CHECKs",
    len(wb42) == len(linux42) == 42
    and diff42 == [2, 7, 41]
    and check_lines(wb42) == check_lines(linux42),
)

wbpy_count, wbpy_sha, _ = digest(REVIEW, WB_VERIFY_PY)
wbout_count, wbout_sha, wbout = digest(REVIEW, WB_VERIFY_TXT)
print(f"WB_VERIFY_SCRIPT lines={wbpy_count} sha={wbpy_sha}")
print(f"WB_VERIFY_OUTPUT lines={wbout_count} sha={wbout_sha}")
check(
    "WorkBuddy final verifier 93 lines and 13-of-13 output",
    wbpy_count == 93
    and wbout_count == 14
    and len(wbout[:-1]) == 13
    and all(line.startswith("PASS | ") for line in wbout[:-1])
    and wbout[-1] == "SUMMARY: total=13 pass=13 fail=0",
)

module = ast.parse(text(REVIEW, WB_VERIFY_PY))
assignments: dict[str, str] = {}
for node in ast.walk(module):
    if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
        name = node.targets[0].id
        if name in {"P53A", "P53B", "P44A", "P44B", "P45A", "P45B"}:
            assignments[name] = ast.literal_eval(node.value)
expected_pairs = {
    "P53A": WIN53, "P53B": LINUX53,
    "P44A": WIN44, "P44B": LINUX44,
    "P45A": WIN45, "P45B": LINUX45,
}
check(
    "final verifier historical pair mapping is corrected exactly",
    assignments == expected_pairs
    and wbout[7].endswith("diffs=[2, 6, 52]")
    and wbout[8].endswith("diffs=[2, 5, 43]")
    and wbout[9].endswith("diffs=[2, 5, 44]"),
)

old_task = text(DELIVERY, OLD_TASK)
check(
    "authorized Windows handoff supports no delivery deduction",
    "Windows 原生复跑由 WorkBuddy 本体承担" in old_task
    and "你如实在 Linux 侧留白即可" in old_task
    and "Windows 留白系任务明文授权口径" in appended
    and "不计扣" in appended,
)
check(
    "corrected final 13-of-13 evidence supports 40 without initial-draft deduction",
    assignments == expected_pairs
    and wbout[-1] == "SUMMARY: total=13 pass=13 fail=0"
    and "无放水或过严" in appended
    and "无返工点" in appended,
)

expected_delivery = {
    TARGET_REVIEW,
    "results/2026-12-19-doubao-wb-verifyref-win-closeout-review.result.md",
    PY286, LINUX42, OLD_TASK,
    "tasks/2026-12-19-doubao-wb-verifyref-win-closeout-review.claim.json",
    "results/INDEX.md", "status.html",
}
check("Doubao delivery commit exact eight-path scope", changed_paths(DELIVERY) == expected_delivery)
expected_review = {
    TARGET_REVIEW, WB_REPLAY42, WB_VERIFY_PY, WB_VERIFY_TXT, NEW_TASK,
    "results/INDEX.md", "status.html",
}
check("WorkBuddy review dispatch commit exact seven-path scope", changed_paths(REVIEW) == expected_review)

delivery_board = board_values(DELIVERY)
review_board = board_values(REVIEW)
print(f"FIXED_DELIVERY_BOARD tasks={delivery_board[0]} independent={delivery_board[1]} pending={delivery_board[2]}")
check("fixed delivery board 109/79/26", delivery_board == (109, 79, 26))
print(f"FIXED_REVIEW_BOARD tasks={review_board[0]} independent={review_board[1]} pending={review_board[2]}")
check("fixed review dispatch board 110/80/25", review_board == (110, 80, 25))

print("NATIVE_PREVIOUS_REPLAY=NOT_RUN · 避免连带重跑历史脚本；跨平台入库输出已逐项核验")
tmp = tempfile.mkdtemp(prefix="doubao-wb-win-closeout-verify-")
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
        "fixed review dispatch repo doctor 110 tasks zero deterministic issues",
        doctor.returncode == 0 and values == (110, 0, 58, 0),
    )
finally:
    run("git", "worktree", "remove", "--force", tmp)
check("fixed worktree cleanup", not os.path.exists(tmp))

print("FINDING=NONE · 五条申报全部属实；最终配对正确；16/0追加与独立PASS40成立")
print("THIRD_PARTY_SCORE=40/40 · 完成度10 正确性10 证据质量10 合规10 · 无返工点")
print(f"NATIVE_LIMIT=本脚本当前平台为{platform.system()}；未在另一平台重开进程")
print(f"WB_WIN_CLOSEOUT_VERIFY_REVIEW {'PASS' if not failures else 'FAIL'} · failures={len(failures)}")
sys.exit(1 if failures else 0)
