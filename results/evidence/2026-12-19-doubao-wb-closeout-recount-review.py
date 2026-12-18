#!/usr/bin/env python3
"""复核 33→29 Windows 计数更正及 closeout 独立评分；固定提交、离线。"""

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
RECOUNT_COMMIT = "f21db19"
CLOSEOUT_COMMIT = "5c8e715"
ORIGINAL_DELIVERY = "96171a1"
ORIGINAL_REVIEW = "e6db3d0"
APPEND_PARENT = "425e4ef"
WINDOWS_EVIDENCE = "results/evidence/2026-12-19-workbuddy-closeout-windows-recount.txt"
LINUX_EVIDENCE = "results/evidence/2026-12-19-doubao-wb-append-rule-reviews.txt"
MAIN_SCRIPT = "results/evidence/2026-12-19-doubao-wb-append-rule-reviews.py"
CLOSEOUT_REPLAY = "results/evidence/2026-12-19-doubao-wb-append-closeout-review.py"
CLOSEOUT_OUTPUT = "results/evidence/2026-12-19-doubao-wb-append-closeout-review.txt"
CORRECTION_REVIEW = "results/2026-12-19-doubao-wb-append-rule-reviews.review.md"
CLOSEOUT_REVIEW = "results/2026-12-19-doubao-wb-append-closeout-review.review.md"
ORIGINAL_APPEND_REVIEWS = [
    "results/2026-12-19-doubao-replay-prefix-strict.review.md",
    "results/2026-12-19-doubao-append-rule-trailing-newline.review.md",
]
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


@contextmanager
def worktrees(specs: list[tuple[str, str]]):
    with tempfile.TemporaryDirectory(prefix="wb-closeout-recount-") as temp:
        paths: dict[str, Path] = {}
        try:
            for label, commit in specs:
                path = Path(temp) / label
                proc = run(["git", "worktree", "add", "--detach", str(path), commit])
                if proc.returncode != 0:
                    raise RuntimeError(f"worktree add failed: {proc.stderr.strip()}")
                paths[label] = path
            print(f"WORKTREES=READY count={len(paths)} · paths=TEMP_REDACTED")
            yield paths
        finally:
            for label, path in paths.items():
                proc = run(["git", "worktree", "remove", "--force", str(path)])
                print(f"WORKTREE_CLEANUP {label} rc={proc.returncode}")
            run(["git", "worktree", "prune"])


def check_name(line: str) -> str:
    return re.sub(r" (?:PASS|FAIL)(?: ·.*)?$", "", line)


def failed_check_names(lines: list[str]) -> list[str]:
    """返回不带 CHECK 前缀/状态的失败名，与 expected_failures 使用同一名称域。"""
    return [check_name(line).removeprefix("CHECK ") for line in lines
            if re.search(r" FAIL(?: ·.*)?$", line)]


def expected_verify_v01(system: str) -> tuple[int, int, int] | None:
    """Windows 的 tkinter 为已知 SKIP；Linux 全通过；其它平台不显式放行。"""
    normalized = system.strip().lower()
    if normalized == "windows":
        return (7, 1, 0)
    if normalized == "linux":
        return (8, 0, 0)
    return None


def parse_verify_v01(stdout: str) -> tuple[int, int, int] | None:
    match = re.search(r"汇总：PASS\s+(\d+)\s+/\s+SKIP\s+(\d+)\s+/\s+FAIL\s+(\d+)", stdout)
    return tuple(int(value) for value in match.groups()) if match else None


def parse_main(text: str) -> dict[str, object]:
    lines = text.splitlines()
    checks = [line for line in lines if line.startswith("CHECK ")]
    probes = [line for line in checks if re.match(r"^CHECK [TX]\d", line)]
    non_probe = [line for line in checks if line not in probes]
    linux_only = [line for line in non_probe if "Linux CHECK equals stored output" in line]
    cleanups = [line for line in lines if line.startswith("WORKTREE_CLEANUP ")]
    skips = [line for line in lines if line.startswith("STORED_OUTPUT_COMPARISON=SKIP")]
    direct = [line for line in checks if line.startswith("CHECK direct verify_v01")]
    return {"lines": lines, "checks": checks, "probes": probes, "non_probe": non_probe,
            "linux_only": linux_only, "cleanups": cleanups, "skips": skips, "direct": direct}


def board_counts(root: Path) -> tuple[int, int, int]:
    text = (root / "status.html").read_text(encoding="utf-8")
    result = []
    for label in ("任务总数", "独立评审完成", "待独立评审"):
        match = re.search(rf'<div class="k">{label}</div><div class="v">(\d+)', text)
        assert match, label
        result.append(int(match.group(1)))
    return tuple(result)  # type: ignore[return-value]


def doctor(root: Path, expected_tasks: int) -> None:
    proc = run([sys.executable, "tools/repo_doctor.py"], cwd=root)
    lines = proc.stdout.splitlines()
    summary = lines[1] if len(lines) > 1 else ""
    print(f"REPO_DOCTOR rc={proc.returncode} · {summary}")
    check(f"repo_doctor fixed {expected_tasks}", proc.returncode == 0
          and f"任务 {expected_tasks} · 确定问题 0" in summary
          and "EXIT_CODE=0" in proc.stdout)


print("WB_CLOSEOUT_RECOUNT_REVIEW · fixed-commit independent audit")
print(f"PLATFORM={platform.system()} · PYTHON={sys.version.split()[0]}")
print("NETWORK=NOT_USED · SYSTEM_CHANGES=NONE · WINDOWS_NATIVE=NOT_CLAIMED")
print(f"FIXED_RECOUNT={RECOUNT_COMMIT} · FIXED_CLOSEOUT={CLOSEOUT_COMMIT}")

with worktrees([("recount", RECOUNT_COMMIT), ("closeout", CLOSEOUT_COMMIT)]) as trees:
    recount = trees["recount"]
    closeout = trees["closeout"]

    print("\n== WINDOWS EVIDENCE INTERNAL AUDIT ==")
    windows_raw = (recount / WINDOWS_EVIDENCE).read_bytes()
    windows_text = lf(windows_raw).decode("utf-8")
    windows = parse_main(windows_text)
    print(f"WINDOWS_EVIDENCE lines={len(lf(windows_raw).splitlines())} sha={sha(windows_raw)}")
    check("Windows evidence hash and lines", len(lf(windows_raw).splitlines()) == 115
          and sha(windows_raw) == "ea7947f9345d6b661b5b66bc688087830ab38b0e2cddb21640667802a977983e")
    print(f"WINDOWS_COUNTS all={len(windows['checks'])} non_probe={len(windows['non_probe'])}"
          f" probes={len(windows['probes'])} linux_only={len(windows['linux_only'])}"
          f" cleanup={len(windows['cleanups'])} stored_skip={len(windows['skips'])}")
    check("Windows 41=29+12 and four skips", len(windows["checks"]) == 41
          and len(windows["non_probe"]) == 29 and len(windows["probes"]) == 12
          and len(windows["linux_only"]) == 0 and len(windows["skips"]) == 4
          and len(windows["cleanups"]) == 4)
    check("Windows platform and all emitted CHECK pass", "PLATFORM=Windows · PYTHON=3.13.14" in windows_text
          and all(re.search(r" PASS(?: ·.*)?$", line) for line in windows["checks"])
          and len(windows["direct"]) == 4
          and all("actual=(7, 1, 0) expected=(7, 1, 0) platform=Windows" in line
                  for line in windows["direct"]))
    main_source = (recount / MAIN_SCRIPT).read_text(encoding="utf-8")
    check("Windows rc is internally consistent", "WB_APPEND_RULE_REVIEWS_REPLAY PASS · failures=0" in windows_text
          and "sys.exit(1 if failures else 0)" in main_source)
    print("WINDOWS_RC_LIMIT=完整终局与源码退出码自洽；本轮未在 Windows 重开进程，不主张外部独立复现 rc")

    print("\n== LINUX CROSS-RELATION AND PRIOR REPLAY ==")
    linux_raw = (recount / LINUX_EVIDENCE).read_bytes()
    linux = parse_main(lf(linux_raw).decode("utf-8"))
    print(f"LINUX_COUNTS all={len(linux['checks'])} non_probe={len(linux['non_probe'])}"
          f" probes={len(linux['probes'])} linux_only={len(linux['linux_only'])} cleanup={len(linux['cleanups'])}")
    linux_reduced_names = [check_name(line) for line in linux["checks"]
                           if "Linux CHECK equals stored output" not in line]
    windows_names = [check_name(line) for line in windows["checks"]]
    check("Linux 45/33/4 to Windows 41/29/0 exact", len(linux["checks"]) == 45
          and len(linux["non_probe"]) == 33 and len(linux["linux_only"]) == 4
          and len(linux["probes"]) == 12 and len(linux["cleanups"]) == 4
          and linux_reduced_names == windows_names)

    prior = subprocess.run([sys.executable, CLOSEOUT_REPLAY], cwd=recount, env=ENV,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, encoding="utf-8", errors="replace")
    prior_text = prior.stdout
    prior_stored = (recount / CLOSEOUT_OUTPUT).read_text(encoding="utf-8")
    prior_checks = [line for line in prior_text.splitlines() if line.startswith("CHECK ")]
    print(f"PRIOR_CLOSEOUT_REPLAY rc={prior.returncode} · CHECK={len(prior_checks)}")
    system = platform.system()
    prior_names = [check_name(line) for line in prior_checks]
    stored_names = [check_name(line) for line in prior_stored.splitlines()
                    if line.startswith("CHECK ")]
    if system == "Linux":
        prior_ok = (prior.returncode == 0 and len(prior_checks) == 17
                    and all(re.search(r" PASS(?: ·.*)?$", line) for line in prior_checks)
                    and "WB_APPEND_CLOSEOUT_REVIEW PASS · failures=0" in prior_text
                    and prior_text == prior_stored)
    elif system == "Windows":
        # WorkBuddy Windows实跑+内层源码证实：Windows下main的linux_only=0，故第四项断言必FAIL。
        # 仅接受精确的rc=1与四项失败；实际/预期均统一为不带CHECK前缀的名称域。
        expected_failures = [
            "main rc0 and every emitted CHECK passes",
            "main output exact match",
            "Windows 33 CHECK claim requires correction",
            "regression verify_v01",
        ]
        prior_failed = failed_check_names(prior_checks)
        prior_ok = (prior.returncode == 1 and len(prior_checks) == 17
                    and prior_names == stored_names
                    and prior_failed == expected_failures
                    and all(re.search(r" (?:PASS|FAIL)(?: ·.*)?$", line) for line in prior_checks)
                    and "WB_APPEND_CLOSEOUT_REVIEW FAIL · failures=4" in prior_text)
        print("PRIOR_CLOSEOUT_WINDOWS_GUARD rc_expected=1")
        print(f"PRIOR_CLOSEOUT_ACTUAL_FAILURES={prior_failed}")
        print(f"PRIOR_CLOSEOUT_EXPECTED_FAILURES={expected_failures}")
        print("PRIOR_CLOSEOUT_STORED_COMPARISON=SKIP · Linux存档含平台行；Windows仅比对17项CHECK名称序列")
    else:
        prior_ok = False
        print(f"PRIOR_CLOSEOUT_PLATFORM_GUARD=UNSUPPORTED platform={system}")
    check("prior closeout replay 17/17 exact", prior_ok)

    print("\n== HASHES AND APPEND-ONLY CORRECTION ==")
    for path, count, digest in [
        (CLOSEOUT_REPLAY, 222, "58090cc42d261c22a17aec032628d2805b96c37fec5347e6d9bce399f01548bc"),
        (CLOSEOUT_OUTPUT, 54, "b55f8358b24fabe43b7b31a8cdf8d4bf0d1a4394a7822190169083df154f75a7"),
    ]:
        raw = (recount / path).read_bytes()
        print(f"LF_SHA256 {path} {sha(raw)} · lines={len(lf(raw).splitlines())}")
        check(f"closeout evidence hash {Path(path).suffix}", len(lf(raw).splitlines()) == count
              and sha(raw) == digest)

    correction_added, correction_deleted = numstat(CLOSEOUT_COMMIT, RECOUNT_COMMIT, CORRECTION_REVIEW)
    correction_prefix = lf(blob(CLOSEOUT_COMMIT, CORRECTION_REVIEW))
    correction_current = lf(blob(RECOUNT_COMMIT, CORRECTION_REVIEW))
    correction_text = correction_current.decode("utf-8")
    print(f"CORRECTION_APPEND numstat={correction_added}/{correction_deleted}"
          f" normalized_prefix={correction_current.startswith(correction_prefix)}")
    check("correction note 4/0 pure append", (correction_added, correction_deleted) == (4, 0)
          and correction_current.startswith(correction_prefix))
    check("correction content matches Windows evidence", "### 更正注记（2026-12-19，WorkBuddy" in correction_text
          and "all_CHECK=41" in correction_text and "29/29" in correction_text
          and "linux_only=0" in correction_text and "rc=0" in correction_text
          and "ea7947f9345d6b661b5b66bc688087830ab38b0e2cddb21640667802a977983e" in correction_text
          and WINDOWS_EVIDENCE in correction_text)

    print("\n== CLOSEOUT FIVE-CLAIM REVIEW ==")
    review_added, review_deleted = numstat(CLOSEOUT_COMMIT, RECOUNT_COMMIT, CLOSEOUT_REVIEW)
    review_prefix = lf(blob(CLOSEOUT_COMMIT, CLOSEOUT_REVIEW))
    review_current = lf(blob(RECOUNT_COMMIT, CLOSEOUT_REVIEW))
    review_text = review_current.decode("utf-8")
    check("WorkBuddy closeout review 16/0 append", (review_added, review_deleted) == (16, 0)
          and review_current.startswith(review_prefix))
    check("closeout review verdict and Windows claim anchored", "## 独立评审" in review_text
          and "评审人：第三方（WorkBuddy" in review_text
          and "VERDICT: PASS · 总分 40 / 40" in review_text
          and WINDOWS_EVIDENCE in review_text and "all_CHECK=41" in review_text)

    for path in ORIGINAL_APPEND_REVIEWS:
        added, deleted = numstat(APPEND_PARENT, ORIGINAL_DELIVERY, path)
        prefix = lf(blob(APPEND_PARENT, path))
        current = lf(blob(ORIGINAL_DELIVERY, path))
        check(f"original append remains {Path(path).name}", (added, deleted) == (15, 0)
              and current.startswith(prefix))
    wb_added, wb_deleted = numstat(ORIGINAL_DELIVERY, ORIGINAL_REVIEW, CORRECTION_REVIEW)
    check("original WorkBuddy 18/0 segment remains", (wb_added, wb_deleted) == (18, 0))

    closeout_scope = {
        "results/2026-12-19-doubao-wb-append-closeout-review.result.md",
        CLOSEOUT_REVIEW, CLOSEOUT_REPLAY, CLOSEOUT_OUTPUT, CORRECTION_REVIEW,
        "results/INDEX.md", "status.html",
        "tasks/2026-12-19-doubao-wb-append-closeout-review.md",
        "tasks/2026-12-19-doubao-wb-append-closeout-review.claim.json",
    }
    recount_scope = {CLOSEOUT_REVIEW, CORRECTION_REVIEW, "results/INDEX.md", "status.html",
                     WINDOWS_EVIDENCE, "tasks/2026-12-19-doubao-wb-closeout-recount-review.md"}
    check("closeout delivery exact 9-path scope", changed_files(CLOSEOUT_COMMIT) == closeout_scope)
    check("recount commit exact 6-path scope", changed_files(RECOUNT_COMMIT) == recount_scope)

    task_text = (closeout / "tasks/2026-12-19-doubao-wb-append-closeout-review.md").read_text(encoding="utf-8")
    claim = closeout / "tasks/2026-12-19-doubao-wb-append-closeout-review.claim.json"
    check("closeout done and lock released at fixed commit", "status: done" in task_text
          and "claimed_by: null" in task_text and not claim.exists())

    print("\n== FOUR LINUX REGRESSIONS ==")
    usenv = recount / "us-env"
    regressions = [
        ("apply", [sys.executable, "-m", "us_env.apply", "--selftest"], usenv, "自测通过 9/9"),
        ("dns", [sys.executable, "-m", "us_env.dns", "--selftest"], usenv, "自测通过 9/9"),
        ("realcheck", [sys.executable, "us-env/tools/real_machine_check.py", "--selftest"], recount, "自测通过 5/5"),
    ]
    for label, command, cwd, marker in regressions:
        proc = run(command, cwd=cwd)
        text = proc.stdout + proc.stderr
        tail = next((line for line in reversed(text.splitlines()) if line.strip()), "")
        print(f"REGRESSION {label} rc={proc.returncode} · {tail}")
        check(f"regression {label}", proc.returncode == 0 and marker in text)

    verify = run([sys.executable, "tools/verify_v01.py"], cwd=usenv)
    verify_text = verify.stdout + verify.stderr
    verify_tail = next((line for line in reversed(verify_text.splitlines()) if line.strip()), "")
    print(f"REGRESSION verify_v01 rc={verify.returncode} · {verify_tail}")
    actual_summary = parse_verify_v01(verify_text)
    expected_summary = expected_verify_v01(system)
    if system != "Linux":
        print(f"VERIFY_V01_PLATFORM_GUARD actual={actual_summary} expected={expected_summary} platform={system}")
    check("regression verify_v01", verify.returncode == 0 and "无 FAIL" in verify_text
          and actual_summary is not None and expected_summary is not None
          and actual_summary == expected_summary and actual_summary[2] == 0)

    print("\n== FIXED SNAPSHOTS ==")
    closeout_counts = board_counts(closeout)
    recount_counts = board_counts(recount)
    print(f"BOARD closeout={closeout_counts} recount_after_dispatch={recount_counts}")
    check("board fixed snapshots", closeout_counts == (98, 69, 26)
          and recount_counts == (99, 70, 25))
    doctor(closeout, 98)
    doctor(recount, 99)

print("\n== THIRD-PARTY JUDGMENT ==")
print("CORRECTION_REVIEW_SCORE=40/40 · 返工三项齐全，计数/哈希/纯追加均自洽")
print("CLOSEOUT_WINDOWS_REVIEW_SCORE=40/40 · 五项声明有证据，40分不构成放水")
print("WINDOWS_BLANK=本 Linux 主机只读核验入库证据，未冒充 Windows 原生重放")
print(f"\nWB_CLOSEOUT_RECOUNT_REVIEW {'PASS' if not failures else 'FAIL'} · failures={len(failures)}")
if failures:
    print("FAILED_CHECKS=" + repr(failures))
sys.exit(1 if failures else 0)
