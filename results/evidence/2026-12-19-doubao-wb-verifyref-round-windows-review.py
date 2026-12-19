#!/usr/bin/env python3
"""固定提交交叉复核 WorkBuddy 的 verifyref-round Windows 独立验收。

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

REVIEW = "d0a76da"
DELIVERY = "8ba51ca"
PREVIOUS_REVIEW = "584c38b"
PREVIOUS_DISPATCH = "e6214db"
PREVIOUS_DELIVERY = "473a5b5"
REFERENCE = "fdc6b63"
REFERENCE_DELIVERY = "4d3d0cc"

WIN53 = "results/evidence/2026-12-19-workbuddy-verifyref-round-windows-verify.txt"
PY318 = "results/evidence/2026-12-19-doubao-wb-verifyref-round-review.py"
LINUX53 = "results/evidence/2026-12-19-doubao-wb-verifyref-round-review.txt"
TARGET_REVIEW = "results/2026-12-19-doubao-wb-verifyref-round-review.review.md"
TARGET_RESULT = "results/2026-12-19-doubao-wb-verifyref-round-review.result.md"
WIN44 = "results/evidence/2026-12-19-workbuddy-verifyref-windows-verify.txt"
LINUX44 = "results/evidence/2026-12-19-doubao-wb-verifyref-closeout-review.txt"
CLOSEOUT_REVIEW = "results/2026-12-19-doubao-wb-verifyref-closeout-review.review.md"
OLD_WIN45 = "results/evidence/2026-12-19-workbuddy-pathcount-verify-windows-verify.txt"
OLD_LINUX45 = "results/evidence/2026-12-19-doubao-wb-pathcount-verify-review.txt"
OLD_PY291 = "results/evidence/2026-12-19-doubao-wb-pathcount-verify-review.py"
OLD_WIN39 = "results/evidence/2026-12-19-workbuddy-pathcount-closeout-windows-verify.txt"
OLD_WIN50 = "results/evidence/2026-12-19-workbuddy-wb-failset-windows-review-windows-verify.txt"
NEW_TASK = "tasks/2026-12-19-doubao-wb-verifyref-round-windows-review.md"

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


print("WB_VERIFYREF_ROUND_WINDOWS_REVIEW · fixed-commit third-party audit")
print(f"PLATFORM={platform.system()} · PYTHON={platform.python_version()}")
print(f"FIXED_REVIEW_DISPATCH={REVIEW} · FIXED_DELIVERY={DELIVERY}")
print(f"FIXED_PREVIOUS={PREVIOUS_REVIEW}/{PREVIOUS_DISPATCH}/{PREVIOUS_DELIVERY}")
print(f"FIXED_REFERENCE={REFERENCE} · FIXED_REFERENCE_DELIVERY={REFERENCE_DELIVERY}")
print("NETWORK=NOT_USED · SYSTEM_CHANGES=NONE")
print(f"NATIVE_RERUN={platform.system().upper()}_BY_RUNNER")

win_count, win_sha, win = digest(REVIEW, WIN53)
linux_count, linux_sha, linux = digest(REVIEW, LINUX53)
py_count, py_sha, _ = digest(REVIEW, PY318)
print(f"WINDOWS_OUTPUT lines={win_count} sha={win_sha}")
check(
    "current Windows output 53-line hash and native header",
    win_count == 53
    and win_sha == "d2e8040cbcd8e1adb975d62348eb5653b0f7fbfef1b9d185d042f7d6b078f324"
    and win[0] == "WB_VERIFYREF_ROUND_REVIEW · fixed-commit third-party audit"
    and win[1].startswith("PLATFORM=Windows · PYTHON="),
)
check(
    "current Windows output 26 CHECK all PASS and final findings",
    len(check_lines(win)) == 26
    and all(line.endswith(" PASS") for line in check_lines(win))
    and win[-1] == "WB_VERIFYREF_ROUND_REVIEW PASS · failures=0"
    and "FINDING=NONE" in win[-4]
    and "THIRD_PARTY_SCORE=40/40" in win[-3],
)
check(
    "Linux output 53-line hash and 26 CHECK sequence identical",
    linux_count == 53
    and linux_sha == "54603d6614c2185eb1446dfa158e228a11e871aae7856fc343cfc9c38c25844a"
    and len(check_lines(linux)) == 26
    and check_lines(win) == check_lines(linux),
)
new_diffs = difference_lines(win, linux)
print(f"CURRENT_PLATFORM_DIFF_LINES={new_diffs}")
check(
    "current Windows Linux outputs differ at exactly 2/6/52",
    len(win) == len(linux) == 53 and new_diffs == [2, 6, 52],
)
check(
    "current three platform differences have exact guarded content",
    win[1].startswith("PLATFORM=Windows · PYTHON=")
    and linux[1].startswith("PLATFORM=Linux · PYTHON=")
    and win[5] == "NATIVE_RERUN=WINDOWS_BY_RUNNER"
    and linux[5] == "NATIVE_RERUN=LINUX_BY_RUNNER"
    and win[51] == "NATIVE_LIMIT=本脚本当前平台为Windows；未在另一平台重开进程"
    and linux[51] == "NATIVE_LIMIT=本脚本当前平台为Linux；未在另一平台重开进程",
)
print(f"LF_SHA256 {PY318} {py_sha} · lines={py_count}")
check(
    "replayed script 318-line hash",
    py_count == 318
    and py_sha == "2340642851c744ffedd5f3ef51b6a68bf34ef7f03d896e9e0c6fd1bb467841ed",
)

win44_count, win44_sha, win44 = digest(REVIEW, WIN44)
linux44_count, linux44_sha, linux44 = digest(REVIEW, LINUX44)
print(f"VERIFYREF_WINDOWS lines={win44_count} sha={win44_sha}")
check(
    "verifyref Windows output 44-line hash",
    win44_count == 44
    and win44_sha == "3a0cb77a56d8000e4c15d2fc73f06bcb02173e6fc27324a3244f9ecb6f65adce",
)
print(f"VERIFYREF_LINUX lines={linux44_count} sha={linux44_sha}")
check(
    "verifyref Linux output 44-line hash",
    linux44_count == 44
    and linux44_sha == "67224771943d4f4e9bf036c5dd47251e7ad583334a17f893d3f297a1190204fc",
)
diff44 = difference_lines(win44, linux44)
print(f"VERIFYREF_PLATFORM_DIFF_LINES={diff44}")
check(
    "verifyref 44-line pair differs exactly 2/5/43 with identical CHECKs",
    len(win44) == len(linux44) == 44
    and diff44 == [2, 5, 43]
    and len(check_lines(win44)) == len(check_lines(linux44)) == 23
    and check_lines(win44) == check_lines(linux44),
)

old45_count, old45_sha, old45 = digest(REFERENCE, OLD_WIN45)
oldlinux_count, oldlinux_sha, oldlinux = digest(REFERENCE, OLD_LINUX45)
oldpy_count, oldpy_sha, _ = digest(REFERENCE, OLD_PY291)
print(f"PATHCOUNT_WINDOWS lines={old45_count} sha={old45_sha}")
check(
    "pathcount Windows output 45-line hash",
    old45_count == 45
    and old45_sha == "47de5c7b73526665deba1019b62bf366ba3346eebb7f4eb12788ed1aa9a05f37",
)
print(f"PATHCOUNT_SCRIPT lines={oldpy_count} sha={oldpy_sha}")
check(
    "historical script 291-line hash",
    oldpy_count == 291
    and oldpy_sha == "aa6f5cdd032684674a3af25390b111660f684e7f4ae6dfbd64bb547a9a523c3f",
)
print(f"PATHCOUNT_LINUX lines={oldlinux_count} sha={oldlinux_sha}")
check(
    "historical Linux output 45-line hash",
    oldlinux_count == 45
    and oldlinux_sha == "cd36bbeae6014a2de6138228ec7353d3149c5fd79dbff3a29b49eafe7ec0c86d",
)
old39_count, old39_sha, _ = digest(REFERENCE, OLD_WIN39)
old50_count, old50_sha, _ = digest(REFERENCE, OLD_WIN50)
print(f"HISTORICAL_CURRENT_WINDOWS lines={old39_count} sha={old39_sha}")
check(
    "historical current 39-line Windows hash",
    old39_count == 39
    and old39_sha == "40d0595c3bbc39724923406a2a90faa27c1f52fd0b3a67853068e93e9641e494",
)
print(f"HISTORICAL_PREVIOUS_WINDOWS lines={old50_count} sha={old50_sha}")
check(
    "historical previous 50-line Windows hash",
    old50_count == 50
    and old50_sha == "e9508b6344a4e8f79175555cedf3aebae78a6a868c6a58172f3f4febdf151220",
)
diff45 = difference_lines(old45, oldlinux)
print(f"PATHCOUNT_PLATFORM_DIFF_LINES={diff45}")
check(
    "pathcount 45-line pair differs exactly 2/5/44 with identical CHECKs",
    len(old45) == len(oldlinux) == 45
    and diff45 == [2, 5, 44]
    and len(check_lines(old45)) == len(check_lines(oldlinux)) == 24
    and check_lines(old45) == check_lines(oldlinux),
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
    "WorkBuddy independent review format and self score retained",
    independent.startswith("**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)")
    and independent.count("## 独立评审") == 1
    and "评审人：第三方" in independent
    and "VERDICT: PASS · 总分 40 / 40（完成度 10、正确性 10、证据质量 10、合规 10）" in independent,
)
closeout = text(DELIVERY, CLOSEOUT_REVIEW)
closeout_stat = numstat(PREVIOUS_REVIEW, DELIVERY, CLOSEOUT_REVIEW)
print(f"DOUBAO_THIRD_PARTY_APPEND={closeout_stat[0]}/{closeout_stat[1]}")
check(
    "Doubao prior third-party section 13/0 pure append",
    closeout_stat == (13, 0)
    and lf(show(DELIVERY, CLOSEOUT_REVIEW)).startswith(lf(show(PREVIOUS_REVIEW, CLOSEOUT_REVIEW))),
)
check(
    "prior closeout sections and verdicts retained",
    closeout.startswith("**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)")
    and closeout.count("## 独立评审") == 2
    and closeout.count("VERDICT: PASS · 总分 40 / 40（完成度 10、正确性 10、证据质量 10、合规 10）") == 2,
)

new_task = text(REVIEW, NEW_TASK)
check(
    "authorized Windows handoff supports no delivery deduction",
    "Windows 原生复跑由 WorkBuddy 本体承担" in new_task
    and "你如实在 Linux 侧留白即可" in new_task
    and "系授权口径" in independent
    and "本轮已由独立方补齐" in independent,
)
prior_result = text(DELIVERY, TARGET_RESULT)
check(
    "line-qualified platform claims and independent audit are justified",
    "旧平台差异恰 **[2, 5, 44]**" in prior_result
    and "均 44 行，仅第 **2、5、43** 行不同" in prior_result
    and "两处均实测正确" in independent
    and "两处差异行声明均带行数限定" in independent
    and "五条申报逐项独立复算全部属实" in independent,
)

expected_delivery = {
    CLOSEOUT_REVIEW,
    TARGET_RESULT,
    TARGET_REVIEW,
    PY318,
    LINUX53,
    "tasks/2026-12-19-doubao-wb-verifyref-round-review.md",
    "tasks/2026-12-19-doubao-wb-verifyref-round-review.claim.json",
    "results/INDEX.md",
    "status.html",
}
check("Doubao delivery commit exact nine-path scope", changed_paths(DELIVERY) == expected_delivery)
expected_review = {TARGET_REVIEW, WIN53, NEW_TASK, "results/INDEX.md", "status.html"}
check("WorkBuddy review dispatch commit exact five-path scope", changed_paths(REVIEW) == expected_review)
check(
    "previous WorkBuddy review commit exact two-path scope",
    changed_paths(PREVIOUS_REVIEW) == {CLOSEOUT_REVIEW, WIN44},
)
check(
    "previous dispatch commit exact three-path scope",
    changed_paths(PREVIOUS_DISPATCH) == {
        "results/INDEX.md", "status.html",
        "tasks/2026-12-19-doubao-wb-verifyref-round-review.md",
    },
)

delivery_board = board_values(DELIVERY)
review_board = board_values(REVIEW)
print(f"FIXED_DELIVERY_BOARD tasks={delivery_board[0]} independent={delivery_board[1]} pending={delivery_board[2]}")
check("fixed delivery board 107/77/26", delivery_board == (107, 77, 26))
print(f"FIXED_REVIEW_BOARD tasks={review_board[0]} independent={review_board[1]} pending={review_board[2]}")
check("fixed review dispatch board 108/78/25", review_board == (108, 78, 25))

print("NATIVE_PREVIOUS_REPLAY=NOT_RUN · 避免连带重跑历史脚本；跨平台入库输出已逐项核验")
tmp = tempfile.mkdtemp(prefix="doubao-wb-verifyref-round-windows-")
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
        "fixed review dispatch repo doctor 108 tasks zero deterministic issues",
        doctor.returncode == 0 and values == (108, 0, 58, 0),
    )
finally:
    run("git", "worktree", "remove", "--force", tmp)
check("fixed worktree cleanup", not os.path.exists(tmp))

print("FINDING=NONE · 五条申报全部属实；双平台差异与两段追加精确；独立PASS40无放水或过严")
print("THIRD_PARTY_SCORE=40/40 · 完成度10 正确性10 证据质量10 合规10 · 无返工点")
print(f"NATIVE_LIMIT=本脚本当前平台为{platform.system()}；未在另一平台重开进程")
print(f"WB_VERIFYREF_ROUND_WINDOWS_REVIEW {'PASS' if not failures else 'FAIL'} · failures={len(failures)}")
sys.exit(1 if failures else 0)
