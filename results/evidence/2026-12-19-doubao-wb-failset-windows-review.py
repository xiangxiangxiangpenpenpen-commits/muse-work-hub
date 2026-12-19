#!/usr/bin/env python3
"""交叉复核 WorkBuddy 对 failset-verify-review 的 Windows 独立验收。"""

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
FIXED_REVIEW = "702de2d"
FIXED_DELIVERY = "0387b39"
PRIOR_VERIFY = "723f1ed"
PRIOR_DELIVERY = "22cc023"
TARGET_REVIEW = "results/2026-12-19-doubao-wb-failset-verify-review.review.md"
PRIOR_REVIEW = "results/2026-12-19-doubao-recount-guard-failset.review.md"
PREVIOUS_RESULT = "results/2026-12-19-doubao-wb-failset-verify-review.result.md"
PREVIOUS_SCRIPT = "results/evidence/2026-12-19-doubao-wb-failset-verify-review.py"
PREVIOUS_LINUX = "results/evidence/2026-12-19-doubao-wb-failset-verify-review.txt"
WINDOWS_OUTPUT = "results/evidence/2026-12-19-workbuddy-wb-failset-verify-review-windows-verify.txt"
WINDOWS_MAIN = "results/evidence/2026-12-19-workbuddy-recount-guard-failset-windows-verify.txt"
WINDOWS_FIXTURE = "results/evidence/2026-12-19-workbuddy-failset-fixtures-windows-rerun.txt"
LINUX_MAIN = "results/evidence/2026-12-19-doubao-recount-guard-failset-linux.txt"
FIXTURE_SCRIPT = "results/evidence/2026-12-19-doubao-recount-guard-failset-fixtures.py"
MAIN_SCRIPT = "results/evidence/2026-12-19-doubao-wb-closeout-recount-review.py"
EXPECTED_HASHES = {
    WINDOWS_MAIN: (71, "0eccc8a11fee0b04a7f88f1602f076f3e5ac3b4e1423bd3d09a5ae9e1e76a0cf"),
    WINDOWS_FIXTURE: (17, "c799948cd0fc77d0faa90a769f4ef3fabd8862f70846636df30303908b718b57"),
    LINUX_MAIN: (66, "ea9cb01b913b6e0aff5b18d5b72de7dba0823984378021b669a48c4c30fb092c"),
    PREVIOUS_SCRIPT: (254, "6bcda55285705fd6fdeca02b6a0f175b93efa2ab3b7a19fbfb4008434aed0c93"),
    PREVIOUS_LINUX: (47, "9c30ac1d6cb4f845bb9c4b122eb31f29c5bb705160beab197120e36b1ebf729a"),
    FIXTURE_SCRIPT: (101, "52ec2f2ff8fcd08c1dee2312dc992b13e6da9dff77fc87ad541a8892c9397a23"),
    MAIN_SCRIPT: (348, "b83cb53155822eb6cb36549c884b85b081ea7b869c976f7874d98ec30e9466e3"),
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
    with tempfile.TemporaryDirectory(prefix="wb-failset-windows-") as temp:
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
print("WB_FAILSET_WINDOWS_REVIEW · fixed-commit third-party audit")
print(f"PLATFORM={system} · PYTHON={platform.python_version()}")
print(f"FIXED_REVIEW={FIXED_REVIEW} · FIXED_DELIVERY={FIXED_DELIVERY}")
print("NETWORK=NOT_USED · SYSTEM_CHANGES=NONE")
print("NATIVE_RERUN=" + ("LINUX_BY_DOUBAO" if system == "Linux" else
                       "WINDOWS_BY_RUNNER" if system == "Windows" else "UNSUPPORTED"))

windows = blob(FIXED_REVIEW, WINDOWS_OUTPUT)
linux = blob(FIXED_REVIEW, PREVIOUS_LINUX)
print(f"WINDOWS_OUTPUT lines={len(lf(windows).splitlines())} sha={sha(windows)}")
check("Windows output 47-line hash and platform",
      len(lf(windows).splitlines()) == 47
      and sha(windows) == "3b0deba4a300bd0a444e227aa91227421f34d692702a958ebea19c5b747d06ae"
      and "PLATFORM=Windows · PYTHON=3.13.14" in text(windows))
windows_checks = check_lines(windows)
check("Windows output 27 CHECK all PASS and failures zero",
      len(windows_checks) == 27 and all(line.endswith(" PASS") for line in windows_checks)
      and "WB_FAILSET_VERIFY_REVIEW PASS · failures=0" in text(windows))
linux_checks = check_lines(linux)
check("Linux output hash and 27 CHECK sequence identical",
      sha(linux) == "9c30ac1d6cb4f845bb9c4b122eb31f29c5bb705160beab197120e36b1ebf729a"
      and len(linux_checks) == 27 and linux_checks == windows_checks)
linux_lines = text(linux).splitlines()
windows_lines = text(windows).splitlines()
differences = [index + 1 for index, (left, right) in enumerate(zip(linux_lines, windows_lines)) if left != right]
print(f"PLATFORM_DIFF_LINES={differences}")
check("Windows Linux outputs differ at exactly 2/5/36/46",
      len(linux_lines) == len(windows_lines) == 47 and differences == [2, 5, 36, 46])
check("four platform differences have exact expected content",
      windows_lines[1] == "PLATFORM=Windows · PYTHON=3.13.14"
      and windows_lines[4] == "NATIVE_RERUN=WINDOWS_BY_RUNNER"
      and windows_lines[35] == "NATIVE_MAIN_REPLAY rc=0 lines=71 checks=25"
      and linux_lines[35] == "NATIVE_MAIN_REPLAY rc=0 lines=66 checks=25"
      and "本脚本当前平台为Windows" in windows_lines[45]
      and "本脚本当前平台为Linux" in linux_lines[45])

for index, (path, (line_count, digest)) in enumerate(EXPECTED_HASHES.items(), start=1):
    data = blob(FIXED_REVIEW, path)
    print(f"LF_SHA256 {path} {sha(data)} · lines={len(lf(data).splitlines())}")
    check(f"seven-file hash and lines {index}/7",
          len(lf(data).splitlines()) == line_count and sha(data) == digest)

my_old = blob(PRIOR_VERIFY, PRIOR_REVIEW)
my_new = blob(FIXED_DELIVERY, PRIOR_REVIEW)
my_stat = numstat(PRIOR_VERIFY, FIXED_DELIVERY, PRIOR_REVIEW)
check("doubao prior third-party review 13/0 pure append",
      my_stat == (13, 0) and lf(my_new).startswith(lf(my_old)))
wb_old = blob(PRIOR_DELIVERY, PRIOR_REVIEW)
wb_new = blob(PRIOR_VERIFY, PRIOR_REVIEW)
wb_stat = numstat(PRIOR_DELIVERY, PRIOR_VERIFY, PRIOR_REVIEW)
check("WorkBuddy prior independent review 18/0 pure append",
      wb_stat == (18, 0) and lf(wb_new).startswith(lf(wb_old)))
current_old = blob(FIXED_DELIVERY, TARGET_REVIEW)
current_new = blob(FIXED_REVIEW, TARGET_REVIEW)
current_stat = numstat(FIXED_DELIVERY, FIXED_REVIEW, TARGET_REVIEW)
print(f"WORKBUDDY_CURRENT_APPEND={current_stat[0]}/{current_stat[1]}")
check("WorkBuddy current independent review 16/0 pure append",
      current_stat == (16, 0) and lf(current_new).startswith(lf(current_old)))
current_text = text(current_new)
check("WorkBuddy current review format and original self score retained",
      "## 独立评审\n\n评审人：第三方（WorkBuddy" in current_text
      and "VERDICT: PASS · 总分 40 / 40" in current_text
      and current_text.startswith("**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)"))

expected_delivery = {
    PRIOR_REVIEW,
    "results/2026-12-19-doubao-wb-failset-verify-review.result.md",
    TARGET_REVIEW, "results/INDEX.md", PREVIOUS_SCRIPT, PREVIOUS_LINUX, "status.html",
    "tasks/2026-12-19-doubao-wb-failset-verify-review.claim.json",
    "tasks/2026-12-19-doubao-wb-failset-verify-review.md",
}
actual_delivery = changed_files(FIXED_DELIVERY)
claimed_ten = "0387b39 恰 10 路径" in current_text
print(f"DELIVERY_PATHS actual={len(actual_delivery)} claimed=10 mismatch={len(actual_delivery) != 10}")
check("delivery exact nine authorized paths", actual_delivery == expected_delivery)
check("WorkBuddy ten-path claim discrepancy detected",
      len(actual_delivery) == 9 and claimed_ten
      and "tasks/2026-12-19-doubao-wb-failset-verify-review.claim.json" in actual_delivery)
check("delivery contains no forbidden tree changes",
      not any(path.startswith(("agent-hub/", "design/", "us-env/")) for path in actual_delivery))
previous_result_text = text(blob(FIXED_DELIVERY, PREVIOUS_RESULT))
check("missing-path observation is accurate and nonfunctional",
      "主脚本 **348 行**" in previous_result_text and MAIN_SCRIPT in current_text
      and "观察项（不计扣）" in current_text)
expected_review_files = {
    TARGET_REVIEW, "results/INDEX.md", "status.html", WINDOWS_OUTPUT,
    "tasks/2026-12-19-doubao-wb-failset-windows-review.md",
}
check("WorkBuddy review commit exact five-path scope",
      changed_files(FIXED_REVIEW) == expected_review_files)

board = text(blob(FIXED_REVIEW, "status.html"))
def card(label: str) -> int:
    match = re.search(rf"{re.escape(label)}</div><div class=\"v\">(\d+)", board)
    return int(match.group(1)) if match else -1
print(f"FIXED_BOARD tasks={card('任务总数')} independent={card('独立评审完成')} pending={card('待独立评审')}")
check("fixed review board 103/73/25",
      (card("任务总数"), card("独立评审完成"), card("待独立评审")) == (103, 73, 25))

cleanup_state = {"rc": 1}
with fixed_worktree(FIXED_REVIEW) as (worktree, cleanup_state):
    native_expected_path = PREVIOUS_LINUX if system == "Linux" else WINDOWS_OUTPUT if system == "Windows" else None
    native_expected = blob(FIXED_REVIEW, native_expected_path) if native_expected_path else b""
    first = run([sys.executable, PREVIOUS_SCRIPT], cwd=worktree)
    first_bytes = lf(first.stdout.encode("utf-8"))
    print(f"NATIVE_PREVIOUS_REPLAY rc={first.returncode} lines={len(first_bytes.splitlines())} checks={len(check_lines(first_bytes))}")
    check("native previous replay rc0 and exact platform archive",
          system in {"Linux", "Windows"} and first.returncode == 0 and first_bytes == lf(native_expected))
    native_checks = check_lines(first_bytes)
    check("native previous replay 27 CHECK all PASS and failures zero",
          len(native_checks) == 27 and all(line.endswith(" PASS") for line in native_checks)
          and "WB_FAILSET_VERIFY_REVIEW PASS · failures=0" in first.stdout)
    second = run([sys.executable, PREVIOUS_SCRIPT], cwd=worktree)
    check("native previous second replay byte-identical",
          second.returncode == 0 and lf(second.stdout.encode("utf-8")) == first_bytes)
    doctor = run([sys.executable, "tools/repo_doctor.py"], cwd=worktree)
    doctor_ok = (doctor.returncode == 0 and "确定问题 0" in doctor.stdout
                 and "工具限制 0" in doctor.stdout)
    print(f"FIXED_REPO_DOCTOR rc={doctor.returncode} · deterministic_zero={doctor_ok}")
    check("fixed review repo doctor zero deterministic issues", doctor_ok)

check("fixed worktree cleanup", cleanup_state["rc"] == 0)
print("FINDING=WorkBuddy交付范围写为10路径，实际为9路径；全部路径授权，认领锁删除是第9项")
print("THIRD_PARTY_SCORE=39/40 · 证据质量扣1 · 需纯追加更正10→9，功能证据无需返工")
print(f"WINDOWS_NATIVE_LIMIT=本脚本当前平台为{system}；未在另一平台重开进程")
print(f"WB_FAILSET_WINDOWS_REVIEW {'PASS' if not failures else 'FAIL'} · failures={len(failures)}")
sys.exit(1 if failures else 0)
