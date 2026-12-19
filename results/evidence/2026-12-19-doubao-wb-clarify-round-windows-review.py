#!/usr/bin/env python3
"""固定提交交叉复核 WorkBuddy 对 clarify-round 交付的 Windows 独立验收。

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

REVIEW = "3759e77"
DELIVERY = "99824ad"
PREVIOUS_REVIEW = "46c9742"
PREVIOUS_DELIVERY = "eac6908"
ROUND_REVIEW_COMMIT = "28bc138"
ROUND_DELIVERY_COMMIT = "786205f"
CORRECTION_BASE = "136b26a"

PY312 = "results/evidence/2026-12-19-doubao-wb-clarify-round-review.py"
LINUX66 = "results/evidence/2026-12-19-doubao-wb-clarify-round-review.txt"
WIN66 = "results/evidence/2026-12-19-workbuddy-clarify-round-windows-verify.txt"
WB_VERIFY_PY = "results/evidence/2026-12-19-workbuddy-clarify-round-verify.py"
WB_VERIFY_TXT = "results/evidence/2026-12-19-workbuddy-clarify-round-verify.txt"
CURRENT_REVIEW = "results/2026-12-19-doubao-wb-clarify-round-review.review.md"
CURRENT_RESULT = "results/2026-12-19-doubao-wb-clarify-round-review.result.md"
CURRENT_TASK = "tasks/2026-12-19-doubao-wb-clarify-round-review.md"
PREVIOUS_REVIEW_PATH = "results/2026-12-19-doubao-wb-round-clarify-closeout-review.review.md"
ROUND_REVIEW_PATH = "results/2026-12-19-doubao-wb-win-closeout-verify-round-review.review.md"
CORRECTED_REVIEW_PATH = "results/2026-12-19-doubao-wb-win-closeout-verify-review.review.md"
NEW_TASK = "tasks/2026-12-19-doubao-wb-clarify-round-windows-review.md"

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


def exists(commit: str, path: str) -> bool:
    return subprocess.run(
        ["git", "cat-file", "-e", f"{commit}:{path}"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    ).returncode == 0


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


print("WB_CLARIFY_ROUND_WINDOWS_REVIEW · fixed-commit third-party audit")
print(f"PLATFORM={platform.system()} · PYTHON={platform.python_version()}")
print(f"FIXED_REVIEW={REVIEW} · FIXED_DELIVERY={DELIVERY}")
print(f"FIXED_BASE={PREVIOUS_REVIEW}/{PREVIOUS_DELIVERY}")
print("NETWORK=NOT_USED · SYSTEM_CHANGES=NONE")
print(f"NATIVE_RERUN={platform.system().upper()}_BY_RUNNER")

new_hash_specs = [
    ("new replay 312-line script", DELIVERY, PY312, 312,
     "61331df9518c152c79cb2f49998e73dc7a171008afc2f58ee48b8c0af8cb0606"),
    ("new Linux 66-line output", DELIVERY, LINUX66, 66,
     "8a7a3cd0a676cf0e04bd1323edf25c3d981a67332155bc7afcdfc6d65ebe4dff"),
]
for name, commit, path, want_count, want_sha in new_hash_specs:
    count, sha, _ = digest(commit, path)
    print(f"HASH_ITEM {name} lines={count} sha={sha}")
    check(f"new delivery hash audit: {name}", count == want_count and sha == want_sha)

expected_previous_review = {
    PREVIOUS_REVIEW_PATH,
    "results/evidence/2026-12-19-workbuddy-round-clarify-windows-verify.txt",
    "tasks/2026-12-19-doubao-wb-clarify-round-review.md",
    "results/INDEX.md", "status.html",
}
expected_delivery = {
    CURRENT_REVIEW, CURRENT_RESULT, PY312, LINUX66, CURRENT_TASK,
    "tasks/2026-12-19-doubao-wb-clarify-round-review.claim.json",
    "results/INDEX.md", "status.html",
}
print(f"PATH_COUNTS 46c9742={len(changed_paths(PREVIOUS_REVIEW))} 99824ad={len(changed_paths(DELIVERY))}")
check("WorkBuddy 46c9742 exact five-path scope", changed_paths(PREVIOUS_REVIEW) == expected_previous_review)
check("Doubao 99824ad exact eight-path scope", changed_paths(DELIVERY) == expected_delivery)
lock = "tasks/2026-12-19-doubao-wb-clarify-round-review.claim.json"
task_at_delivery = text(DELIVERY, CURRENT_TASK)
check(
    "delivery task single front matter done and lock absent",
    task_at_delivery.startswith("---\nstatus: done\nassignee: doubao\nclaimed_by: null\n")
    and len(re.findall(r"(?m)^---$", task_at_delivery)) == 2
    and not exists(DELIVERY, lock),
)

parent_previous = lf(show(PREVIOUS_DELIVERY, PREVIOUS_REVIEW_PATH))
previous_raw = lf(show(PREVIOUS_REVIEW, PREVIOUS_REVIEW_PATH))
previous_stat = numstat(PREVIOUS_DELIVERY, PREVIOUS_REVIEW, PREVIOUS_REVIEW_PATH)
print(f"PREVIOUS_INDEPENDENT_APPEND={previous_stat[0]}/{previous_stat[1]}")
check(
    "eac6908-to-46c9742 independent review is 18/0 pure append",
    previous_stat == (18, 0) and previous_raw.startswith(parent_previous),
)
round_parent = lf(show(ROUND_DELIVERY_COMMIT, ROUND_REVIEW_PATH))
round_raw = lf(show(ROUND_REVIEW_COMMIT, ROUND_REVIEW_PATH))
round_stat = numstat(ROUND_DELIVERY_COMMIT, ROUND_REVIEW_COMMIT, ROUND_REVIEW_PATH)
print(f"ROUND_REVIEW_APPEND={round_stat[0]}/{round_stat[1]}")
check(
    "786205f-to-28bc138 round review is 16/0 pure append",
    round_stat == (16, 0) and round_raw.startswith(round_parent),
)
correction_parent = lf(show(CORRECTION_BASE, CORRECTED_REVIEW_PATH))
correction_raw = lf(show(ROUND_REVIEW_COMMIT, CORRECTED_REVIEW_PATH))
correction_stat = numstat(CORRECTION_BASE, ROUND_REVIEW_COMMIT, CORRECTED_REVIEW_PATH)
print(f"CORRECTION_APPEND={correction_stat[0]}/{correction_stat[1]}")
check(
    "136b26a-to-28bc138 correction is 4/0 pure append",
    correction_stat == (4, 0) and correction_raw.startswith(correction_parent),
)

win_count, win_sha, win = digest(REVIEW, WIN66)
_, _, linux = digest(DELIVERY, LINUX66)
print(f"WB_WINDOWS_66_REPLAY lines={win_count} sha={win_sha}")
check(
    "Windows 66-line evidence hash header and final guards",
    win_count == 66
    and win_sha == "7f33890483c550881e479c1f7bcbb3dbf18c4c893c2da396701799c32630331c"
    and win[0] == "WB_CLARIFY_ROUND_REVIEW · fixed-commit third-party audit"
    and win[1].startswith("PLATFORM=Windows · PYTHON=")
    and win[-1] == "WB_CLARIFY_ROUND_REVIEW PASS · failures=0"
    and win[-2] == "NATIVE_LIMIT=本脚本当前平台为Windows；未在另一平台重开进程",
)
check(
    "Windows 66-line evidence has 31 CHECK all PASS",
    len(check_lines(win)) == 31 and all(line.endswith(" PASS") for line in check_lines(win)),
)
diff66 = difference_lines(win, linux)
print(f"WB_WINDOWS_66_PLATFORM_DIFF_LINES={diff66}")
check(
    "Windows and Linux 66-line outputs differ only 2/6/65 with identical CHECKs",
    len(win) == len(linux) == 66 and diff66 == [2, 6, 65] and check_lines(win) == check_lines(linux),
)
required_output_lines = {
    "WB_WINDOWS_64_PLATFORM_DIFF_LINES=[2, 6, 63]",
    "CURRENT_INDEPENDENT_APPEND=18/0",
    "PREVIOUS_ROUND_APPEND=16/0",
    "CORRECTION_APPEND=4/0",
    "FIXED_DELIVERY_BOARD tasks=112 independent=82 pending=26",
    "FIXED_REVIEW_BOARD tasks=113 independent=83 pending=25",
    "FIXED_DELIVERY_REPO_DOCTOR rc=0 · summary=(112, 0, 58, 0)",
}
check(
    "Windows replay retains old pair new bases append board doctor",
    required_output_lines.issubset(set(win))
    and any(line.startswith("FINDING=NONE") for line in win)
    and any(line.startswith("THIRD_PARTY_SCORE=40/40") for line in win),
)

wb_py_count, wb_py_sha, wb_py = digest(REVIEW, WB_VERIFY_PY)
wb_txt_count, wb_txt_sha, wb_txt = digest(REVIEW, WB_VERIFY_TXT)
wb_source = "\n".join(wb_py)
print(f"WB_SELF_VERIFY_PY lines={wb_py_count} sha={wb_py_sha}")
print(f"WB_SELF_VERIFY_TXT lines={wb_txt_count} sha={wb_txt_sha}")
check(
    "WorkBuddy self verifier and 9/9 output hashes",
    wb_py_count == 49 and wb_txt_count == 10
    and wb_py_sha == "9599d492bb07d4dd917802d7cb960e098dca232322879fd0ed591808fb914bb8"
    and wb_txt_sha == "86eadcb34df9ba5e8be6d66658a14f2039fa52b6f266cd38d7706cf3b1b9e084"
    and wb_txt[-1] == "SUMMARY: 9/9 PASS, rc=0"
    and sum(line.startswith("[PASS]") for line in wb_txt) == 9,
)
check(
    "self verifier platform and hash checks match recomputation",
    "[PASS] platform diff lines [2,6,65] [2, 6, 65]" in wb_txt
    and any("[PASS] 31 CHECK all PASS" in line for line in wb_txt)
    and "61331df9518c… lines=312" in wb_txt[0]
    and "8a7a3cd0a676… lines=66" in wb_txt[1],
)
path_assertions_hardcoded = wb_source.count('ck(f"paths {c}", True,') == 1
print(f"WB_SELF_VERIFY_PATH_ASSERTION_HARDCODED={path_assertions_hardcoded}")
check(
    "self verifier path counts are informational but Git recomputation closes gap",
    path_assertions_hardcoded
    and any("[PASS] paths 46c9742 5:" in line for line in wb_txt)
    and any("[PASS] paths 99824ad 8:" in line for line in wb_txt)
    and changed_paths(PREVIOUS_REVIEW) == expected_previous_review
    and changed_paths(DELIVERY) == expected_delivery,
)

parent_current = lf(show(DELIVERY, CURRENT_REVIEW))
current_raw = lf(show(REVIEW, CURRENT_REVIEW))
current_stat = numstat(DELIVERY, REVIEW, CURRENT_REVIEW)
print(f"CURRENT_INDEPENDENT_APPEND={current_stat[0]}/{current_stat[1]}")
check(
    "current independent review is 16/0 pure append",
    current_stat == (16, 0) and current_raw.startswith(parent_current),
)
appended_current = current_raw[len(parent_current):].decode("utf-8")
index_at_review = text(REVIEW, "results/INDEX.md")
check(
    "current independent format self score and board recognition retained",
    parent_current.decode("utf-8").startswith("**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)")
    and appended_current.startswith("\n## 独立评审\n\n评审人：第三方（WorkBuddy，Windows 本机独立核验，2026-12-19 21:05 轮）")
    and "**VERDICT: PASS** · 总分 40 / 40" in appended_current
    and current_raw.decode("utf-8").count("## 独立评审") == 1
    and "| 2026-12-19-doubao-wb-clarify-round-review | 已完成 | self · PASS · 39/40 | 第三方 · PASS · 40/40 |" in index_at_review,
)

old_result = text(DELIVERY, CURRENT_RESULT)
old_task = text(DELIVERY, CURRENT_TASK)
section_three = old_result.split("## 3. ", 1)[1].split("## 4.", 1)[0]
check(
    "new pair observation is accurate and reasonably non-deducting",
    "[2,6,63]" in section_three
    and "[2,6,65]" not in section_three
    and diff66 == [2, 6, 65]
    and "属留白范围" in appended_current
    and "观察项不计扣" in appended_current,
)
regression_claim = "四套业务回归 Windows 复跑 rc=0：apply 9/9、dns 9/9、realcheck 5/5、verify_v01 PASS 7/SKIP 1/FAIL 0" in appended_current
review_paths = changed_paths(REVIEW)
regression_files = [p for p in review_paths if any(x in p.lower() for x in ("apply", "dns", "realcheck", "verify_v01", "regression"))]
regression_in_self_verifier = any(x in wb_source for x in ("apply 9/9", "dns 9/9", "realcheck 5/5", "verify_v01 PASS 7"))
print(f"REGRESSION_CLAIM_PRESENT={regression_claim} · regression_files={regression_files} · in_self_verifier={regression_in_self_verifier}")
check(
    "four regression conclusion has no command output artifact in review commit",
    regression_claim and not regression_files and not regression_in_self_verifier
    and "Windows 原生重跑由 WorkBuddy 授权独立方执行" in old_task,
)

expected_review = {
    CURRENT_REVIEW, WB_VERIFY_PY, WB_VERIFY_TXT, WIN66, NEW_TASK,
    "results/INDEX.md", "status.html",
}
check("WorkBuddy 3759e77 review dispatch exact seven-path scope", changed_paths(REVIEW) == expected_review)

delivery_board = board_values(DELIVERY)
review_board = board_values(REVIEW)
print(f"FIXED_DELIVERY_BOARD tasks={delivery_board[0]} independent={delivery_board[1]} pending={delivery_board[2]}")
check("fixed delivery board 113/83/26", delivery_board == (113, 83, 26))
print(f"FIXED_REVIEW_BOARD tasks={review_board[0]} independent={review_board[1]} pending={review_board[2]}")
check("fixed review dispatch board 114/84/25", review_board == (114, 84, 25))

print("NATIVE_PREVIOUS_REPLAY=NOT_RUN · 避免连带重跑历史脚本；跨平台入库输出已逐项核验")
tmp = tempfile.mkdtemp(prefix="doubao-wb-clarify-round-windows-")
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
        "fixed delivery repo doctor 113 tasks zero deterministic issues",
        doctor.returncode == 0 and values == (113, 0, 58, 0),
    )
finally:
    run("git", "worktree", "remove", "--force", tmp)
check("fixed worktree cleanup", not os.path.exists(tmp))

print("FINDING=REGRESSION_EVIDENCE_GAP · 核心哈希路径追加Windows均属实；四套回归缺命令输出")
print("THIRD_PARTY_SCORE=39/40 · 完成度9 正确性10 证据质量10 合规10 · 补四套命令与输出")
print(f"NATIVE_LIMIT=本脚本当前平台为{platform.system()}；未在另一平台重开进程")
print(f"WB_CLARIFY_ROUND_WINDOWS_REVIEW {'PASS' if not failures else 'FAIL'} · failures={len(failures)}")
sys.exit(1 if failures else 0)
