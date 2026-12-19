#!/usr/bin/env python3
"""交叉复核 WorkBuddy 的 failset Windows 独立验收及 10→9 更正闭环。"""

from __future__ import annotations

from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
FIXED_REVIEW = "9224fa1"
FIXED_DELIVERY = "3624cc1"
PRIOR_REVIEW = "702de2d"
PRIOR_DELIVERY = "0387b39"
CORRECTION_REVIEW = "results/2026-12-19-doubao-wb-failset-verify-review.review.md"
TARGET_REVIEW = "results/2026-12-19-doubao-wb-failset-windows-review.review.md"
NEW_TASK = "tasks/2026-12-19-doubao-wb-pathcount-closeout-review.md"
PREVIOUS_SCRIPT = "results/evidence/2026-12-19-doubao-wb-failset-windows-review.py"
PREVIOUS_LINUX = "results/evidence/2026-12-19-doubao-wb-failset-windows-review.txt"
WINDOWS_OUTPUT = "results/evidence/2026-12-19-workbuddy-wb-failset-windows-review-windows-verify.txt"
EXPECTED_HASHES = {
    PREVIOUS_SCRIPT: (238, "ac39c7ec165f031f620633ee0be5abd2d00f37ecbabb158030ec573ff3e400cd"),
    PREVIOUS_LINUX: (50, "ac98535eab4e8a599031a7382565501ccfc2c0db6b6df283d3184a03f98ff8c8"),
}
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
sys.dont_write_bytecode = True
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8", errors="replace")
failures: list[str] = []


def lf(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def sha(data: bytes) -> str:
    return hashlib.sha256(lf(data)).hexdigest()


def text(data: bytes) -> str:
    return lf(data).decode("utf-8")


def check(name: str, condition: bool) -> None:
    print(f"CHECK {name} {'PASS' if condition else 'FAIL'}")
    if not condition:
        failures.append(name)


def run(command: list[str], cwd: Path = ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, cwd=cwd, env=ENV, capture_output=True,
                          text=True, encoding="utf-8", errors="replace")


def blob(commit: str, path: str) -> bytes:
    return subprocess.run(["git", "show", f"{commit}:{path}"], cwd=ROOT,
                          capture_output=True, check=True).stdout


def numstat(old: str, new: str, path: str) -> tuple[int, int]:
    proc = run(["git", "diff", "--numstat", old, new, "--", path])
    assert proc.returncode == 0, proc.stderr
    fields = proc.stdout.strip().split("\t")
    assert len(fields) == 3 and fields[2] == path, proc.stdout
    return int(fields[0]), int(fields[1])


def changed_files(commit: str) -> set[str]:
    proc = run(["git", "diff-tree", "--no-commit-id", "--name-only", "-r", commit])
    assert proc.returncode == 0, proc.stderr
    return {line for line in proc.stdout.splitlines() if line}


def check_lines(data: bytes) -> list[str]:
    return [line for line in text(data).splitlines() if line.startswith("CHECK ")]


@contextmanager
def fixed_worktree(commit: str):
    with tempfile.TemporaryDirectory(prefix="wb-pathcount-closeout-") as temp:
        path = Path(temp) / "fixed"
        add = run(["git", "worktree", "add", "--detach", str(path), commit])
        if add.returncode != 0:
            raise RuntimeError(f"worktree add failed: {add.stderr.strip()}")
        cleanup = {"rc": 1}
        try:
            yield path, cleanup
        finally:
            remove = run(["git", "worktree", "remove", "--force", str(path)])
            prune = run(["git", "worktree", "prune"])
            cleanup["rc"] = 0 if remove.returncode == 0 and prune.returncode == 0 else 1


system = platform.system()
print("WB_PATHCOUNT_CLOSEOUT_REVIEW · fixed-commit third-party audit")
print(f"PLATFORM={system} · PYTHON={platform.python_version()}")
print(f"FIXED_REVIEW={FIXED_REVIEW} · FIXED_DELIVERY={FIXED_DELIVERY}")
print("NETWORK=NOT_USED · SYSTEM_CHANGES=NONE")
print("NATIVE_RERUN=" + ("LINUX_BY_DOUBAO" if system == "Linux" else
                       "WINDOWS_BY_RUNNER" if system == "Windows" else "UNSUPPORTED"))

windows = blob(FIXED_REVIEW, WINDOWS_OUTPUT)
linux = blob(FIXED_REVIEW, PREVIOUS_LINUX)
print(f"WINDOWS_OUTPUT lines={len(lf(windows).splitlines())} sha={sha(windows)}")
check("Windows output 50-line hash and native header",
      len(lf(windows).splitlines()) == 50
      and sha(windows) == "e9508b6344a4e8f79175555cedf3aebae78a6a868c6a58172f3f4febdf151220"
      and "PLATFORM=Windows · PYTHON=3.13.14" in text(windows))
windows_checks = check_lines(windows)
check("Windows output 27 CHECK all PASS and failures zero",
      len(windows_checks) == 27 and all(line.endswith(" PASS") for line in windows_checks)
      and "WB_FAILSET_WINDOWS_REVIEW PASS · failures=0" in text(windows))
linux_checks = check_lines(linux)
check("Linux output hash and 27 CHECK sequence identical",
      sha(linux) == EXPECTED_HASHES[PREVIOUS_LINUX][1]
      and len(linux_checks) == 27 and linux_checks == windows_checks)
linux_lines = text(linux).splitlines()
windows_lines = text(windows).splitlines()
differences = [index + 1 for index, (left, right) in enumerate(zip(linux_lines, windows_lines)) if left != right]
print(f"PLATFORM_DIFF_LINES={differences}")
check("Windows Linux outputs differ at exactly 2/5/49",
      len(linux_lines) == len(windows_lines) == 50 and differences == [2, 5, 49])
check("three platform differences have exact expected content",
      windows_lines[1] == "PLATFORM=Windows · PYTHON=3.13.14"
      and windows_lines[4] == "NATIVE_RERUN=WINDOWS_BY_RUNNER"
      and "本脚本当前平台为Windows" in windows_lines[48]
      and "本脚本当前平台为Linux" in linux_lines[48])

for index, (path, (line_count, digest)) in enumerate(EXPECTED_HASHES.items(), start=1):
    data = blob(FIXED_REVIEW, path)
    print(f"LF_SHA256 {path} {sha(data)} · lines={len(lf(data).splitlines())}")
    check(f"two-file hash and lines {index}/2",
          len(lf(data).splitlines()) == line_count and sha(data) == digest)

correction_at_parent = blob(FIXED_DELIVERY, CORRECTION_REVIEW)
correction_at_prior = blob(PRIOR_REVIEW, CORRECTION_REVIEW)
correction_now = blob(FIXED_REVIEW, CORRECTION_REVIEW)
parent_stat = numstat(FIXED_DELIVERY, FIXED_REVIEW, CORRECTION_REVIEW)
prior_stat = numstat(PRIOR_REVIEW, FIXED_REVIEW, CORRECTION_REVIEW)
print(f"CORRECTION_NUMSTAT from_{FIXED_DELIVERY}={parent_stat[0]}/{parent_stat[1]} from_{PRIOR_REVIEW}={prior_stat[0]}/{prior_stat[1]}")
check("correction is 4/0 from actual parent and pure append",
      parent_stat == (4, 0) and lf(correction_now).startswith(lf(correction_at_parent)))
check("correction is 17/0 from 702de2d and still pure append",
      prior_stat == (17, 0) and lf(correction_now).startswith(lf(correction_at_prior)))
correction_text = text(correction_now)
correction_note = correction_text.split("### 更正注记（2026-12-19，WorkBuddy）", 1)[-1]
check("10-to-9 correction score and lesson are faithful",
      all(token in correction_note for token in ("10→9", "9 路径", "PASS 39/40", "不倒改", "教训"))
      and "VERDICT: PASS · 总分 40 / 40" in correction_text
      and "VERDICT: PASS · 总分 39 / 40" in correction_text)

expected_delivery = {
    "results/2026-12-19-doubao-recount-guard-failset.review.md",
    CORRECTION_REVIEW,
    "results/2026-12-19-doubao-wb-failset-verify-review.result.md",
    "results/evidence/2026-12-19-doubao-wb-failset-verify-review.py",
    "results/evidence/2026-12-19-doubao-wb-failset-verify-review.txt",
    "tasks/2026-12-19-doubao-wb-failset-verify-review.md",
    "tasks/2026-12-19-doubao-wb-failset-verify-review.claim.json",
    "results/INDEX.md", "status.html",
}
actual_delivery = changed_files(PRIOR_DELIVERY)
full_list_present = all(path in correction_note for path in expected_delivery)
print(f"DELIVERY_PATHS actual={len(actual_delivery)} · CORRECTION_FULL_NINE_PATH_LIST={full_list_present}")
check("0387b39 exact nine authorized paths confirmed",
      len(actual_delivery) == 9 and actual_delivery == expected_delivery
      and not any(path.startswith(("agent-hub/", "design/", "us-env/")) for path in actual_delivery))
new_task_text = text(blob(FIXED_REVIEW, NEW_TASK))
check("incorrect 4/0-from-702de2d reporting basis detected",
      "相对 702de2d 为 **4/0**" in new_task_text and prior_stat == (17, 0) and parent_stat == (4, 0))
check("full-nine-path-list overstatement detected without functional impact",
      "注记含 9 路径清单" in new_task_text and not full_list_present)

independent_old = blob(FIXED_DELIVERY, TARGET_REVIEW)
independent_now = blob(FIXED_REVIEW, TARGET_REVIEW)
independent_stat = numstat(FIXED_DELIVERY, FIXED_REVIEW, TARGET_REVIEW)
print(f"WORKBUDDY_INDEPENDENT_APPEND={independent_stat[0]}/{independent_stat[1]}")
check("WorkBuddy independent review 16/0 pure append",
      independent_stat == (16, 0) and lf(independent_now).startswith(lf(independent_old)))
independent_text = text(independent_now)
check("independent review format self score and verdict retained",
      "## 独立评审\n\n评审人：第三方\n\nVERDICT: PASS 40/40" in independent_text
      and independent_text.startswith("**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)"))
check("independent PASS 40 verdict remains evidence-based",
      "10→9 指控独立复算属实" in independent_text
      and "27/27 CHECK 全 PASS" in independent_text
      and "恰 9 路径全部授权" in independent_text)

expected_review_files = {
    CORRECTION_REVIEW, TARGET_REVIEW, "results/INDEX.md", "status.html", WINDOWS_OUTPUT, NEW_TASK,
}
check("WorkBuddy review commit exact six-path scope",
      changed_files(FIXED_REVIEW) == expected_review_files)
board = text(blob(FIXED_REVIEW, "status.html"))
def card(label: str) -> int:
    match = re.search(rf"{re.escape(label)}</div><div class=\"v\">(\d+)", board)
    return int(match.group(1)) if match else -1
print(f"FIXED_BOARD tasks={card('任务总数')} independent={card('独立评审完成')} pending={card('待独立评审')}")
check("fixed review board 104/74/25",
      (card("任务总数"), card("独立评审完成"), card("待独立评审")) == (104, 74, 25))

cleanup_state = {"rc": 1}
print("NATIVE_PREVIOUS_REPLAY=NOT_RUN · 避免连带重跑多层历史脚本；跨平台入库输出已逐项核验")
with fixed_worktree(FIXED_REVIEW) as (worktree, cleanup_state):
    doctor = run([sys.executable, "tools/repo_doctor.py"], cwd=worktree)
    doctor_ok = (doctor.returncode == 0 and "确定问题 0" in doctor.stdout
                 and "工具限制 0" in doctor.stdout)
    print(f"FIXED_REPO_DOCTOR rc={doctor.returncode} · deterministic_zero={doctor_ok}")
    check("fixed review repo doctor zero deterministic issues", doctor_ok)

check("fixed worktree cleanup", cleanup_state["rc"] == 0)
print("FINDING=4/0基准应为3624cc1；相对702de2d为17/0；更正注记未逐项列出完整九路径")
print("THIRD_PARTY_SCORE=39/40 · 证据质量扣1 · 原独立PASS40保留 · 仅需纯追加口径说明")
print(f"WINDOWS_NATIVE_LIMIT=本脚本当前平台为{system}；未在另一平台重开进程")
print(f"WB_PATHCOUNT_CLOSEOUT_REVIEW {'PASS' if not failures else 'FAIL'} · failures={len(failures)}")
sys.exit(1 if failures else 0)
