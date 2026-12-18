#!/usr/bin/env python3
"""第三方复核 WorkBuddy 核验轮；固定提交、离线重放，不冒充 Windows 实跑。"""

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
REVIEW_COMMIT = "e6db3d0"
DELIVERY_COMMIT = "96171a1"
REVIEW_PARENT = "425e4ef"
MAIN = "results/evidence/2026-12-19-doubao-wb-append-rule-reviews.py"
MAIN_OUTPUT = "results/evidence/2026-12-19-doubao-wb-append-rule-reviews.txt"
TARGET_REVIEW = "results/2026-12-19-doubao-wb-append-rule-reviews.review.md"
APPEND_REVIEWS = [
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
    with tempfile.TemporaryDirectory(prefix="wb-append-closeout-") as temp:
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


def board_counts(root: Path) -> tuple[int, int, int]:
    text = (root / "status.html").read_text(encoding="utf-8")
    values = []
    for label in ("任务总数", "独立评审完成", "待独立评审"):
        match = re.search(rf'<div class="k">{label}</div><div class="v">(\d+)', text)
        assert match, label
        values.append(int(match.group(1)))
    return tuple(values)  # type: ignore[return-value]


def doctor(root: Path, expected_tasks: int) -> None:
    proc = run([sys.executable, "tools/repo_doctor.py"], cwd=root)
    lines = proc.stdout.splitlines()
    summary = lines[1] if len(lines) > 1 else ""
    print(f"REPO_DOCTOR rc={proc.returncode} · {summary}")
    check(f"repo_doctor {expected_tasks} tasks clean", proc.returncode == 0
          and f"任务 {expected_tasks} · 确定问题 0" in summary
          and "EXIT_CODE=0" in proc.stdout)


print("WB_APPEND_CLOSEOUT_REVIEW · independent third-party audit")
print(f"PLATFORM={platform.system()} · PYTHON={sys.version.split()[0]}")
print("NETWORK=NOT_USED · SYSTEM_CHANGES=NONE · WINDOWS_NATIVE=NOT_CLAIMED")
print(f"FIXED_REVIEW={REVIEW_COMMIT} · FIXED_DELIVERY={DELIVERY_COMMIT}")

with worktrees([("review", REVIEW_COMMIT), ("delivery", DELIVERY_COMMIT)]) as trees:
    review = trees["review"]
    delivery = trees["delivery"]

    print("\n== MAIN REPLAY AND HASHES ==")
    expected_pairs = {
        MAIN: (250, "08349194a414d92f20dead160ea10e881a290a3c098870cb1c7fbc035ba8d36b"),
        MAIN_OUTPUT: (115, "c4cacd7d0d2abfbd502e9520245b719d352372c5cd7c243305e39b0335800b3d"),
    }
    for relative, (line_count, digest) in expected_pairs.items():
        raw = (review / relative).read_bytes()
        actual = sha(raw)
        print(f"LF_SHA256 {relative} {actual} · lines={len(lf(raw).splitlines())}")
        check(f"hash {Path(relative).suffix}", len(lf(raw).splitlines()) == line_count
              and actual == digest)

    main = run([sys.executable, MAIN], cwd=review)
    main_text = main.stdout + main.stderr
    stored = (review / MAIN_OUTPUT).read_text(encoding="utf-8")
    checks = [line for line in main_text.splitlines() if line.startswith("CHECK ")]
    non_probe = [line for line in checks if not re.match(r"^CHECK [TX]\d", line)]
    linux_only = [line for line in non_probe if "Linux CHECK equals stored output" in line]
    cleanups = [line for line in main_text.splitlines()
                if line.startswith("WORKTREE_CLEANUP ") and line.endswith("rc=0")]
    print(f"MAIN_REPLAY rc={main.returncode} · all_CHECK={len(checks)} · prior_non_probe_metric={len(non_probe)}")
    print(f"MAIN_REPLAY Linux_only={len(linux_only)} · cleanup_events={len(cleanups)}")
    check("main rc0 and every emitted CHECK passes", main.returncode == 0
          and "WB_APPEND_RULE_REVIEWS_REPLAY PASS · failures=0" in main_text
          and len(checks) == 45 and len(non_probe) == 33
          and all(re.search(r" PASS(?: ·.*)?$", line) for line in checks))
    check("main output exact match", main_text == stored)

    source = (review / MAIN).read_text(encoding="utf-8")
    projected_windows = len(non_probe) - len(linux_only)
    print(f"WINDOWS_COUNT_STATIC prior_metric={projected_windows} · cleanup_events={len(cleanups)}"
          f" · only_if_cleanup_reclassified={projected_windows + len(cleanups)}")
    print("WINDOWS_COUNT_LIMIT=静态分支与 Linux 实放计数；不是 Windows 原生执行证据")
    check("Windows 33 CHECK claim requires correction", projected_windows == 29
          and len(linux_only) == 4 and len(cleanups) == 4
          and 'if platform.system() == "Linux":' in source
          and "STORED_OUTPUT_COMPARISON=SKIP" in source)

    print("\n== APPEND-ONLY AND SCOPES ==")
    for path in APPEND_REVIEWS:
        added, deleted = numstat(REVIEW_PARENT, DELIVERY_COMMIT, path)
        prefix = lf(blob(REVIEW_PARENT, path))
        current = lf(blob(DELIVERY_COMMIT, path))
        print(f"APPEND {path} · numstat={added}/{deleted} · normalized_prefix={current.startswith(prefix)}")
        check(f"append {Path(path).name}", (added, deleted) == (15, 0)
              and current.startswith(prefix))

    added, deleted = numstat(DELIVERY_COMMIT, REVIEW_COMMIT, TARGET_REVIEW)
    wb_prefix = lf(blob(DELIVERY_COMMIT, TARGET_REVIEW))
    wb_current = lf(blob(REVIEW_COMMIT, TARGET_REVIEW))
    wb_text = wb_current.decode("utf-8")
    check("WorkBuddy review itself is append-only", (added, deleted) == (18, 0)
          and wb_current.startswith(wb_prefix))
    check("WorkBuddy review format and self score retained", "## 独立评审" in wb_text
          and "评审人：第三方（WorkBuddy" in wb_text
          and "VERDICT: PASS · 总分 40 / 40" in wb_text
          and wb_text.startswith("**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)"))

    expected_scope = {
        "results/2026-12-19-doubao-wb-append-rule-reviews.result.md",
        "results/2026-12-19-doubao-wb-append-rule-reviews.review.md",
        MAIN, MAIN_OUTPUT, *APPEND_REVIEWS, "results/INDEX.md", "status.html",
        "tasks/2026-12-19-doubao-wb-append-rule-reviews.md",
        "tasks/2026-12-19-doubao-wb-append-rule-reviews.claim.json",
    }
    check("delivery exact 10-path scope", changed_files(DELIVERY_COMMIT) == expected_scope)

    print("\n== FOUR REGRESSIONS (Linux; Windows left blank) ==")
    usenv = review / "us-env"
    regressions = [
        ("apply", [sys.executable, "-m", "us_env.apply", "--selftest"], usenv, "自测通过 9/9"),
        ("dns", [sys.executable, "-m", "us_env.dns", "--selftest"], usenv, "自测通过 9/9"),
        ("realcheck", [sys.executable, "us-env/tools/real_machine_check.py", "--selftest"], review, "自测通过 5/5"),
        ("verify_v01", [sys.executable, "tools/verify_v01.py"], usenv, "无 FAIL"),
    ]
    for label, command, cwd, marker in regressions:
        proc = run(command, cwd=cwd)
        text = proc.stdout + proc.stderr
        tail = next((line for line in reversed(text.splitlines()) if line.strip()), "")
        print(f"REGRESSION {label} rc={proc.returncode} · {tail}")
        extra = "PASS 8 / SKIP 0 / FAIL 0" in text if label == "verify_v01" else True
        check(f"regression {label}", proc.returncode == 0 and marker in text and extra)

    print("\n== FIXED-SNAPSHOT BOARD AND DOCTOR ==")
    delivery_counts = board_counts(delivery)
    review_counts = board_counts(review)
    print(f"BOARD delivery={delivery_counts} · review_after_dispatch={review_counts}")
    check("board snapshots explain 97/68 versus 98/69", delivery_counts == (97, 68, 26)
          and review_counts == (98, 69, 25))
    doctor(delivery, 97)
    doctor(review, 98)

print("\n== THIRD-PARTY JUDGMENT ==")
print("WORKBUDDY_REVIEW_SCORE=39/40 · 核心复验与40分裁定可成立；Windows CHECK计数口径扣1")
print("REWORK=追加更正实际Windows计数及口径，最好补原始重定向输出与LF哈希；不倒改原评审")
print("DELIVERY_SCORE_IMPACT=无证据推翻豆包交付40/40；计数报告问题不等于功能缺陷")
print(f"\nWB_APPEND_CLOSEOUT_REVIEW {'PASS' if not failures else 'FAIL'} · failures={len(failures)}")
if failures:
    print("FAILED_CHECKS=" + repr(failures))
sys.exit(1 if failures else 0)
