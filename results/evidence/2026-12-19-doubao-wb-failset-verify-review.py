#!/usr/bin/env python3
"""交叉复核 failset Windows 双绿验收；固定提交、离线、平台显式守卫。"""

from __future__ import annotations

from contextlib import contextmanager
import ast
import hashlib
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
FIXED_VERIFY = "723f1ed"
FIXED_DELIVERY = "22cc023"
TARGET_REVIEW = "results/2026-12-19-doubao-recount-guard-failset.review.md"
TARGET_TASK = "tasks/2026-12-19-doubao-recount-guard-failset.md"
PREVIOUS_RESULT = "results/2026-12-19-doubao-recount-replay-guard.result.md"
WINDOWS_MAIN = "results/evidence/2026-12-19-workbuddy-recount-guard-failset-windows-verify.txt"
WINDOWS_FIXTURE = "results/evidence/2026-12-19-workbuddy-failset-fixtures-windows-rerun.txt"
MAIN_SCRIPT = "results/evidence/2026-12-19-doubao-wb-closeout-recount-review.py"
FIXTURE_SCRIPT = "results/evidence/2026-12-19-doubao-recount-guard-failset-fixtures.py"
LINUX_FIXTURE = "results/evidence/2026-12-19-doubao-recount-guard-failset-fixtures.txt"
LINUX_MAIN = "results/evidence/2026-12-19-doubao-recount-guard-failset-linux.txt"
ORIGINAL_MAIN = "results/evidence/2026-12-19-doubao-wb-closeout-recount-review.txt"
EXPECTED_HASHES = {
    MAIN_SCRIPT: (348, "b83cb53155822eb6cb36549c884b85b081ea7b869c976f7874d98ec30e9466e3"),
    FIXTURE_SCRIPT: (101, "52ec2f2ff8fcd08c1dee2312dc992b13e6da9dff77fc87ad541a8892c9397a23"),
    LINUX_FIXTURE: (17, "c799948cd0fc77d0faa90a769f4ef3fabd8862f70846636df30303908b718b57"),
    LINUX_MAIN: (66, "ea9cb01b913b6e0aff5b18d5b72de7dba0823984378021b669a48c4c30fb092c"),
    ORIGINAL_MAIN: (66, "ea9cb01b913b6e0aff5b18d5b72de7dba0823984378021b669a48c4c30fb092c"),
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


def check(name: str, condition: bool, detail: str = "") -> None:
    suffix = f" · {detail}" if detail else ""
    print(f"CHECK {name} {'PASS' if condition else 'FAIL'}{suffix}")
    if not condition:
        failures.append(name)


def run(command: list[str], cwd: Path = ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, cwd=cwd, env=ENV, capture_output=True,
                          text=True, encoding="utf-8", errors="replace")


def blob(commit: str, path: str) -> bytes:
    return subprocess.run(["git", "show", f"{commit}:{path}"], cwd=ROOT,
                          capture_output=True, check=True).stdout


def text(data: bytes) -> str:
    return lf(data).decode("utf-8")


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
    with tempfile.TemporaryDirectory(prefix="wb-failset-verify-") as temp:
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
print("WB_FAILSET_VERIFY_REVIEW · fixed-commit third-party audit")
print(f"PLATFORM={system} · PYTHON={platform.python_version()}")
print(f"FIXED_VERIFY={FIXED_VERIFY} · FIXED_DELIVERY={FIXED_DELIVERY}")
print("NETWORK=NOT_USED · SYSTEM_CHANGES=NONE")
print("NATIVE_RERUN=" + ("LINUX_BY_DOUBAO" if system == "Linux" else
                       "WINDOWS_BY_RUNNER" if system == "Windows" else "UNSUPPORTED"))

windows = blob(FIXED_VERIFY, WINDOWS_MAIN)
print(f"WINDOWS_EVIDENCE lines={len(lf(windows).splitlines())} sha={sha(windows)}")
check("Windows evidence hash lines and platform",
      len(lf(windows).splitlines()) == 71
      and sha(windows) == "0eccc8a11fee0b04a7f88f1602f076f3e5ac3b4e1423bd3d09a5ae9e1e76a0cf"
      and "PLATFORM=Windows · PYTHON=3.13.14" in text(windows))
windows_checks = check_lines(windows)
check("Windows evidence 25 CHECK all PASS and final zero failures",
      len(windows_checks) == 25 and all(line.endswith(" PASS") for line in windows_checks)
      and "WB_CLOSEOUT_RECOUNT_REVIEW PASS · failures=0" in text(windows))

windows_text = text(windows)
actual_match = re.search(r"(?m)^PRIOR_CLOSEOUT_ACTUAL_FAILURES=(.*)$", windows_text)
expected_match = re.search(r"(?m)^PRIOR_CLOSEOUT_EXPECTED_FAILURES=(.*)$", windows_text)
actual = ast.literal_eval(actual_match.group(1)) if actual_match else []
expected = ast.literal_eval(expected_match.group(1)) if expected_match else []
required_failures = [
    "main rc0 and every emitted CHECK passes",
    "main output exact match",
    "Windows 33 CHECK claim requires correction",
    "regression verify_v01",
]
check("Windows prior child exact four actual expected failures",
      actual == expected == required_failures
      and "PRIOR_CLOSEOUT_REPLAY rc=1 · CHECK=17" in windows_text
      and "PRIOR_CLOSEOUT_STORED_COMPARISON=SKIP" in windows_text)
main_source = text(blob(FIXED_VERIFY, MAIN_SCRIPT))
verify_line = "VERIFY_V01_PLATFORM_GUARD actual=(7, 1, 0) expected=(7, 1, 0) platform=Windows"
check("Windows verify_v01 tuple and process exit logic",
      verify_line in windows_text and "sys.exit(1 if failures else 0)" in main_source)

windows_fixture = blob(FIXED_VERIFY, WINDOWS_FIXTURE)
linux_fixture = blob(FIXED_VERIFY, LINUX_FIXTURE)
print(f"WINDOWS_FIXTURE lines={len(lf(windows_fixture).splitlines())} sha={sha(windows_fixture)}")
check("Windows fixture hash and byte equality with Linux archive",
      len(lf(windows_fixture).splitlines()) == 17
      and sha(windows_fixture) == "c799948cd0fc77d0faa90a769f4ef3fabd8862f70846636df30303908b718b57"
      and lf(windows_fixture) == lf(linux_fixture))
fixture_checks = check_lines(windows_fixture)
check("Windows fixture 13 CHECK all PASS and final 13/13",
      len(fixture_checks) == 13 and all(line.endswith(" PASS") for line in fixture_checks)
      and "FAILSET_FIXTURES=PASS 13/13 · behavior=10-13" in text(windows_fixture))

for index, (path, (line_count, digest)) in enumerate(EXPECTED_HASHES.items(), start=1):
    data = blob(FIXED_VERIFY, path)
    print(f"LF_SHA256 {path} {sha(data)} · lines={len(lf(data).splitlines())}")
    check(f"fixed five-file hash {index}/5",
          len(lf(data).splitlines()) == line_count and sha(data) == digest)
check("Linux current and original main archives are byte-identical",
      lf(blob(FIXED_VERIFY, LINUX_MAIN)) == lf(blob(FIXED_VERIFY, ORIGINAL_MAIN)))

parent_review = blob(FIXED_DELIVERY, TARGET_REVIEW)
verify_review = blob(FIXED_VERIFY, TARGET_REVIEW)
append_stat = numstat(FIXED_DELIVERY, FIXED_VERIFY, TARGET_REVIEW)
print(f"WORKBUDDY_REVIEW_APPEND numstat={append_stat[0]}/{append_stat[1]} normalized_prefix={lf(verify_review).startswith(lf(parent_review))}")
check("WorkBuddy independent review 18/0 pure append",
      append_stat == (18, 0) and lf(verify_review).startswith(lf(parent_review)))
verify_text = text(verify_review)
check("WorkBuddy independent review exact format and verdict",
      "## 独立评审\n\n评审人：第三方（WorkBuddy" in verify_text
      and "VERDICT: PASS · 总分 40 / 40" in verify_text
      and verify_text.startswith("**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)"))
check("WorkBuddy 40/40 rationale and SKIP explanation anchored",
      "### 扣分裁定" in verify_text and "无扣分项" in verify_text
      and "授权留白" in verify_text and "属设计内行为" in verify_text)

expected_delivery = {
    MAIN_SCRIPT, PREVIOUS_RESULT,
    "results/2026-12-19-doubao-recount-guard-failset.result.md",
    TARGET_REVIEW, FIXTURE_SCRIPT, LINUX_FIXTURE, LINUX_MAIN,
    "results/INDEX.md", "status.html", TARGET_TASK,
    "tasks/2026-12-19-doubao-recount-guard-failset.claim.json",
}
delivery_files = changed_files(FIXED_DELIVERY)
print(f"FAILSET_DELIVERY files={len(delivery_files)}")
check("failset delivery exact authorized 11-path scope", delivery_files == expected_delivery)
correction_stat = numstat(f"{FIXED_DELIVERY}^", FIXED_DELIVERY, PREVIOUS_RESULT)
correction_old = blob(f"{FIXED_DELIVERY}^", PREVIOUS_RESULT)
correction_new = blob(FIXED_DELIVERY, PREVIOUS_RESULT)
check("previous result correction 7/0 pure append",
      correction_stat == (7, 0) and lf(correction_new).startswith(lf(correction_old)))
fixed_task = text(blob(FIXED_DELIVERY, TARGET_TASK))
lock = run(["git", "cat-file", "-e", f"{FIXED_DELIVERY}:tasks/2026-12-19-doubao-recount-guard-failset.claim.json"])
check("failset task done single front matter and lock released",
      fixed_task.startswith("---\nstatus: done\nassignee: doubao\nclaimed_by: null\n")
      and len(re.findall(r"(?m)^---$", fixed_task)) == 2 and lock.returncode != 0)
expected_verify_files = {
    TARGET_REVIEW, "results/INDEX.md", "status.html", WINDOWS_MAIN, WINDOWS_FIXTURE,
    "tasks/2026-12-19-doubao-wb-failset-verify-review.md",
}
check("WorkBuddy verification commit exact six-path scope",
      changed_files(FIXED_VERIFY) == expected_verify_files)

board = text(blob(FIXED_VERIFY, "status.html"))
def card(label: str) -> int:
    match = re.search(rf"{re.escape(label)}</div><div class=\"v\">(\d+)", board)
    return int(match.group(1)) if match else -1
print(f"FIXED_BOARD tasks={card('任务总数')} independent={card('独立评审完成')} pending={card('待独立评审')}")
check("fixed verification board 102/72/25",
      (card("任务总数"), card("独立评审完成"), card("待独立评审")) == (102, 72, 25))

cleanup_state = {"rc": 1}
with fixed_worktree(FIXED_VERIFY) as (worktree, cleanup_state):
    main_expected_path = LINUX_MAIN if system == "Linux" else WINDOWS_MAIN if system == "Windows" else None
    main_expected = blob(FIXED_VERIFY, main_expected_path) if main_expected_path else b""
    first_main = run([sys.executable, MAIN_SCRIPT], cwd=worktree)
    first_main_bytes = lf(first_main.stdout.encode("utf-8"))
    print(f"NATIVE_MAIN_REPLAY rc={first_main.returncode} lines={len(first_main_bytes.splitlines())} checks={len(check_lines(first_main_bytes))}")
    check("native main replay rc0 and exact platform archive",
          system in {"Linux", "Windows"} and first_main.returncode == 0
          and first_main_bytes == lf(main_expected))
    native_checks = check_lines(first_main_bytes)
    check("native main replay 25 CHECK all PASS and failures zero",
          len(native_checks) == 25 and all(line.endswith(" PASS") for line in native_checks)
          and "WB_CLOSEOUT_RECOUNT_REVIEW PASS · failures=0" in first_main.stdout)

    first_fixture = run([sys.executable, FIXTURE_SCRIPT], cwd=worktree)
    first_fixture_bytes = lf(first_fixture.stdout.encode("utf-8"))
    print(f"NATIVE_FIXTURE_REPLAY rc={first_fixture.returncode} lines={len(first_fixture_bytes.splitlines())}")
    check("native fixture replay rc0 and exact 13/13 archive",
          first_fixture.returncode == 0 and first_fixture_bytes == lf(linux_fixture))

    second_main = run([sys.executable, MAIN_SCRIPT], cwd=worktree)
    check("native main second replay byte-identical",
          second_main.returncode == 0 and lf(second_main.stdout.encode("utf-8")) == first_main_bytes)
    second_fixture = run([sys.executable, FIXTURE_SCRIPT], cwd=worktree)
    check("native fixture second replay byte-identical",
          second_fixture.returncode == 0 and lf(second_fixture.stdout.encode("utf-8")) == first_fixture_bytes)

    doctor = run([sys.executable, "tools/repo_doctor.py"], cwd=worktree)
    doctor_ok = (doctor.returncode == 0 and "确定问题 0" in doctor.stdout
                 and "工具限制 0" in doctor.stdout)
    print(f"FIXED_REPO_DOCTOR rc={doctor.returncode} · deterministic_zero={doctor_ok}")
    check("fixed verification repo doctor zero deterministic issues", doctor_ok)

check("fixed worktree cleanup", cleanup_state["rc"] == 0)
print(f"WINDOWS_NATIVE_LIMIT=本脚本当前平台为{system}；未在另一平台重开进程，另一平台原生结论只按入库证据与执行方署名核验")
print(f"WB_FAILSET_VERIFY_REVIEW {'PASS' if not failures else 'FAIL'} · failures={len(failures)}")
sys.exit(1 if failures else 0)
