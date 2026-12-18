#!/usr/bin/env python3
"""交叉复核 WorkBuddy 两轮 append-only 评审；固定提交、临时工作树、全程离线。"""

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
SCRIPT = "results/evidence/2026-12-19-doubao-sandbox-replay-v2.py"
OUTPUT = "results/evidence/2026-12-19-doubao-sandbox-replay-v2.txt"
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
    return subprocess.run(
        command, cwd=cwd, env=ENV, capture_output=True,
        text=True, encoding="utf-8", errors="replace",
    )


def check_lines(text: str) -> list[str]:
    return [line for line in text.splitlines() if line.startswith("CHECK ")]


def status(line: str) -> str | None:
    match = re.match(r"^CHECK .* (PASS|FAIL)(?: ·.*)?$", line)
    return match.group(1) if match else None


def print_main_markers(text: str) -> None:
    for line in text.splitlines():
        if line.startswith("CHECK direct verify_v01") or line.startswith("SANDBOX_REPLAY_V2 "):
            print(line)


def without_fixtures(lines: list[str], numbers: set[str]) -> list[str]:
    pattern = re.compile(r"^CHECK FIXTURE (" + "|".join(sorted(numbers)) + r") ")
    return [line for line in lines if not pattern.match(line)]


def changed_files(commit: str) -> set[str]:
    proc = run(["git", "diff-tree", "--no-commit-id", "--name-only", "-r", commit])
    assert proc.returncode == 0, proc.stderr
    return {line for line in proc.stdout.splitlines() if line}


@contextmanager
def worktrees(specs: list[tuple[str, str]]):
    with tempfile.TemporaryDirectory(prefix="wb-append-rule-reviews-") as temp:
        base = Path(temp)
        paths: dict[str, Path] = {}
        try:
            for label, commit in specs:
                path = base / label
                proc = run(["git", "worktree", "add", "--detach", str(path), commit])
                if proc.returncode != 0:
                    raise RuntimeError(f"worktree add failed for {label}: {proc.stderr.strip()}")
                paths[label] = path
            print(f"WORKTREES=READY count={len(paths)} · paths=TEMP_REDACTED · commits={','.join(c for _, c in specs)}")
            yield paths
        finally:
            for label, path in paths.items():
                proc = run(["git", "worktree", "remove", "--force", str(path)])
                print(f"WORKTREE_CLEANUP {label} rc={proc.returncode}")
            run(["git", "worktree", "prune"])


def verify_pair(root: Path, expected: dict[str, tuple[int, str]]) -> None:
    for relative, (line_count, digest) in expected.items():
        raw = (root / relative).read_bytes()
        actual_lines = len(lf(raw).splitlines())
        actual_hash = sha(raw)
        print(f"LF_SHA256 {relative} {actual_hash} · lines={actual_lines}")
        check(f"PAIR_HASH {relative}", actual_lines == line_count and actual_hash == digest)


def run_main(label: str, root: Path, expected_count: int,
             expected_pair: dict[str, tuple[int, str]]) -> dict[str, object]:
    print(f"\n== MAIN {label} ==")
    verify_pair(root, expected_pair)
    proc = run([sys.executable, SCRIPT], cwd=root)
    text = proc.stdout + proc.stderr
    lines = check_lines(text)
    stored = (root / OUTPUT).read_text(encoding="utf-8")
    stored_lines = check_lines(stored)
    statuses = [status(line) for line in lines]
    print(f"RUN {label} rc={proc.returncode} · CHECK={len(lines)} PASS={statuses.count('PASS')} FAIL={statuses.count('FAIL')}")
    print_main_markers(text)
    check(f"{label} main rc0/count/all-pass", proc.returncode == 0
          and len(lines) == expected_count and set(statuses) == {"PASS"}
          and "SANDBOX_REPLAY_V2 PASS · failures=0" in text)
    if platform.system() == "Linux":
        check(f"{label} Linux CHECK equals stored output", lines == stored_lines)
    else:
        print(f"STORED_OUTPUT_COMPARISON=SKIP · stored main output is Linux; current={platform.system()}")
    return {"text": text, "checks": lines, "root": root}


def verify_windows_evidence(root: Path, relative: str, expected_count: int,
                            expected_lines: int, expected_hash: str) -> None:
    raw = (root / relative).read_bytes()
    text = lf(raw).decode("utf-8")
    lines = check_lines(text)
    statuses = [status(line) for line in lines]
    print(f"WINDOWS_EVIDENCE {relative} · lines={len(lf(raw).splitlines())} sha={sha(raw)}")
    print(f"WINDOWS_EVIDENCE_CHECKS total={len(lines)} PASS={statuses.count('PASS')} FAIL={statuses.count('FAIL')} FAIL_tokens={text.count('FAIL')}")
    check(f"WINDOWS_EVIDENCE_HASH {expected_count}", len(lf(raw).splitlines()) == expected_lines
          and sha(raw) == expected_hash)
    check(f"WINDOWS_EVIDENCE_INTERNAL {expected_count}", "PLATFORM=Windows" in text
          and len(lines) == expected_count and set(statuses) == {"PASS"}
          and "actual=(7, 1, 0) expected=(7, 1, 0) platform=Windows" in text
          and "SANDBOX_REPLAY_V2 PASS · failures=0" in text
          and text.count("FAIL") == 5)


print("WB_APPEND_RULE_REVIEWS_REPLAY · fixed commits · temporary detached worktrees")
print(f"PLATFORM={platform.system()} · PYTHON={sys.version.split()[0]}")
print("NETWORK=NOT_USED · SYSTEM_CHANGES=NONE · WINDOWS_NATIVE=NOT_CLAIMED")
print("ROOT_POLICY=每份旧脚本均位于其临时工作树 results/evidence/，由 parents[2] 定位该工作树根")

pair69 = {
    SCRIPT: (407, "16725cf724c038787b8c813a90033cf2e11474520a4ec619e48bf255aea07b6e"),
    OUTPUT: (240, "b1cabf26e13669de7305b21703b786426bf79969d95b98269056a166ace400aa"),
}
pair74 = {
    SCRIPT: (427, "0330e30ce4994cd12763f77352a2ac615e5c6fdeab1d1f4a70d484dfb1ceb8e5"),
    OUTPUT: (245, "0e090ff4599d09e9dcbf8393496ff8feb44a2ea551017b234c593ed1e3c44446"),
}
pair76 = {
    SCRIPT: (436, "ce73561b7f040e2fdafb5bd86db0174cdd9ec35f2f73feb9d70a2cafdf4f9b9a"),
    OUTPUT: (247, "7e914d1fd019d371c05390ea59d8180dfc23911e8694af17b55bc02d1e99ea24"),
}

specs = [("v69", "556cf49"), ("v74review", "eca18bb"),
         ("v74base", "1182ac8"), ("v76review", "425e4ef")]
with worktrees(specs) as trees:
    result69 = run_main("v69@556cf49", trees["v69"], 69, pair69)
    result74 = run_main("v74@eca18bb", trees["v74review"], 74, pair74)
    result74base = run_main("v74@1182ac8", trees["v74base"], 74, pair74)
    result76 = run_main("v76@425e4ef", trees["v76review"], 76, pair76)

    print("\n== ZERO REGRESSION CHAINS ==")
    reduced74 = without_fixtures(result74["checks"], {"06", "07", "08", "09", "10"})
    reduced76 = without_fixtures(result76["checks"], {"11", "12"})
    check("69_to_74 remove 06-10 exact", reduced74 == result69["checks"]
          and len(reduced74) == 69)
    check("74_to_76 remove 11-12 exact", reduced76 == result74base["checks"]
          and len(reduced76) == 74)
    check("two 74 commits same script behavior", result74["checks"] == result74base["checks"])
    print("ZERO_REGRESSION_69_TO_74=IDENTICAL · 69 lines")
    print("ZERO_REGRESSION_74_TO_76=IDENTICAL · 74 lines")

    print("\n== ROUND 1 WINDOWS EVIDENCE (read-only; not native replay) ==")
    verify_windows_evidence(
        trees["v74review"],
        "results/evidence/2026-12-19-workbuddy-replay-prefix-strict-windows-verify.txt",
        74, 245, "6e1aec1e264886397777382a32dedab04e11d34bc746c37faae7bb87fb0b535e")

    print("\n== ROUND 1 INDEPENDENT EDGE PROBE ==")
    edge1 = run([sys.executable, "results/evidence/2026-12-19-workbuddy-prefix-strict-edge.py"],
                cwd=trees["v74review"])
    edge1_text = edge1.stdout + edge1.stderr
    probe1 = [line for line in edge1_text.splitlines() if line.startswith("PROBE ")]
    for line in probe1:
        print(line)
    expected_w4 = "PROBE W4 CRLF 历史 + LF 追加通过: FAIL"
    check("round1 probe rc1 and W4 only failure", edge1.returncode == 1
          and len(probe1) == 10 and expected_w4 in probe1
          and sum(line.endswith(": PASS") for line in probe1) == 9
          and "WORKBUDDY_PREFIX_STRICT_EDGE FAIL · 9/10" in edge1_text)
    print("WORKBUDDY_PREFIX_STRICT_EDGE FAIL · 9/10 · expected historical defect")

    print("\n== ROUND 2 WINDOWS EVIDENCE (read-only; not native replay) ==")
    verify_windows_evidence(
        trees["v76review"],
        "results/evidence/2026-12-19-workbuddy-append-rule-trailing-newline-windows-verify.txt",
        76, 247, "a4b4872c48bcd88f5d1bfbfbda8cd068f6d2b8f7943f72934971a6689671c7ee")

    print("\n== ROUND 2 INDEPENDENT EDGE PROBE ==")
    edge2 = run([sys.executable, "results/evidence/2026-12-19-workbuddy-append-rule-trailing-newline-edge.py"],
                cwd=trees["v76review"])
    edge2_text = edge2.stdout + edge2.stderr
    probe2 = [line for line in check_lines(edge2_text)
              if line.startswith("CHECK T") or line.startswith("CHECK X")]
    for line in probe2:
        print(line)
    check("round2 probe rc0 and 12/12", edge2.returncode == 0 and len(probe2) == 12
          and {status(line) for line in probe2} == {"PASS"}
          and "WB_EDGE_PROBE PASS · failures=0 · total=12" in edge2_text)

print("\n== DELIVERY SCOPES ==")
expected7b1 = {
    "results/2026-12-19-doubao-replay-prefix-strict.result.md",
    "results/2026-12-19-doubao-replay-prefix-strict.review.md",
    "results/INDEX.md", "results/evidence/2026-12-19-doubao-sandbox-replay-v2.py",
    "results/evidence/2026-12-19-doubao-sandbox-replay-v2.txt", "status.html",
    "tasks/2026-12-19-doubao-replay-prefix-strict.claim.json",
    "tasks/2026-12-19-doubao-replay-prefix-strict.md",
}
expectedc95 = {
    "results/2026-12-19-doubao-append-rule-trailing-newline.result.md",
    "results/2026-12-19-doubao-append-rule-trailing-newline.review.md",
    "results/INDEX.md", "results/evidence/2026-12-19-doubao-sandbox-replay-v2.py",
    "results/evidence/2026-12-19-doubao-sandbox-replay-v2.txt", "status.html",
    "tasks/2026-12-19-doubao-append-rule-trailing-newline.claim.json",
    "tasks/2026-12-19-doubao-append-rule-trailing-newline.md",
}
check("7b1edc9 exact 8-path scope", changed_files("7b1edc9") == expected7b1)
check("c95b863 exact 8-path scope", changed_files("c95b863") == expectedc95)
for commit in ("eca18bb", "425e4ef"):
    files = changed_files(commit)
    print(f"REVIEW_COMMIT {commit} files={len(files)}")
    check(f"{commit} review/evidence/task/board 7-path scope", len(files) == 7
          and "results/INDEX.md" in files and "status.html" in files
          and sum(path.startswith("results/evidence/") for path in files) == 3
          and sum(path.startswith("tasks/") for path in files) == 1
          and sum(path.endswith(".review.md") for path in files) == 1)

print(f"\nWB_APPEND_RULE_REVIEWS_REPLAY {'PASS' if not failures else 'FAIL'} · failures={len(failures)}")
if failures:
    print("FAILED_CHECKS=" + repr(failures))
sys.exit(1 if failures else 0)
