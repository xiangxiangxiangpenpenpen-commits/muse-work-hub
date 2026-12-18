#!/usr/bin/env python3
"""WorkBuddy 评审轮交叉复核：离线探针、哈希与历史核验；不访问网络或修改系统。"""
from __future__ import annotations

import argparse
import copy
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys


def check(name: str, condition: bool) -> None:
    print(f"{name}=PASS" if condition else f"{name}=FAIL")
    if not condition:
        raise AssertionError(name)


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(["git", "-C", str(root), *args], text=True)


def verify_hash_table(root: Path, result_name: str, expected_count: int) -> int:
    text = (root / "results" / result_name).read_text(encoding="utf-8")
    rows = re.findall(r"^\| `([^`]+)` \| (\d+) \| `([0-9a-f]{64})` \|$", text, re.M)
    check(f"{result_name}_TABLE_COUNT", len(rows) == expected_count)
    for rel, line_count, expected in rows:
        raw = (root / rel).read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
        actual = hashlib.sha256(raw).hexdigest()
        check(f"HASH_{rel}", actual == expected and len(raw.splitlines()) == int(line_count))
    print(f"HASH_TABLE_VERIFIED={result_name}:{expected_count}/{expected_count}")
    return len(rows)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    target = git(root, "rev-parse", "--short", "HEAD").strip()
    print(f"REVIEW_ROOT={root}")
    print(f"REVIEW_TARGET={target}")
    check("REVIEW_TARGET_IS_941C2B8", target == "941c2b8")

    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    probe = root / "results/evidence/2026-12-18-doubao-real-machine-fixes-review.py"
    replay = subprocess.run([sys.executable, str(probe)], cwd=root, env=env,
                            text=True, capture_output=True)
    print(replay.stdout, end="")
    if replay.stderr:
        print(replay.stderr, end="", file=sys.stderr)
    pass_lines = [line for line in replay.stdout.splitlines() if line.endswith("=PASS")]
    check("ORIGINAL_PROBE_REPLAY", replay.returncode == 0 and len(pass_lines) == 8
          and "REVIEW_PROBES_COMPLETE=6/6 + 2 static findings" in replay.stdout)
    print(f"ORIGINAL_PROBE_RC={replay.returncode} PASS_ASSERTIONS={len(pass_lines)}")

    sys.path.insert(0, str(root / "us-env"))
    from us_env.nodes import Node  # noqa: E402
    from us_env import time_sync as ts  # noqa: E402

    lower = ts.DryTimeBackend()
    lower.current["timezone_id"] = "china standard time"
    e1 = ts.status(lower)
    check("E1_LOWER_NON_US_RAW_ID", e1.ok and e1.timezone == "UNKNOWN"
          and "Windows 时区原始 ID=china standard time" in e1.note)

    empty = ts.DryTimeBackend()
    empty.current["timezone_id"] = ""
    e2 = ts.status(empty)
    check("E2_EMPTY_TZ_FAIL_CLOSED", not e2.ok and e2.errors == ["TIME_STATE_INVALID"]
          and "当前时间配置无法确认" in e2.note and "Windows 时区原始 ID" not in e2.note)
    try:
        ts._validate_original(empty.current)
    except ts.TimeError as exc:
        check("E2_VALIDATE_ORIGINAL_REJECTS_EMPTY", exc.code == "TIME_STATE_INVALID")
    else:
        raise AssertionError("empty timezone_id passed _validate_original")

    failing = ts.DryTimeBackend()
    node = Node("DRY-RUN", "dry-run.invalid", 443, "ss", "US-NY", "America/New_York")
    ts._save_state(failing, ts._new_state(failing.current, node, "time.nist.gov"))
    failing.current["timezone_id"] = "Eastern Standard Time"
    failing.fail_restore = True
    e3 = ts.restore(failing)
    check("E3_FAILED_RESTORE_RAW_ID", not e3.ok and "TIME_ROLLBACK_FAILED" in e3.errors
          and "Windows 时区原始 ID=China Standard Time" in e3.note)

    us = ts.DryTimeBackend()
    us.current["timezone_id"] = "Eastern Standard Time"
    e4 = ts.status(us)
    check("E4_US_MAPPING_NO_RAW_ID", e4.ok and e4.timezone == "America/New_York"
          and "Windows 时区原始 ID" not in e4.note)
    check("E5_PURE_HELPER_BOTH_BRANCHES",
          ts._with_raw_timezone("x", "China Standard Time").endswith(
              "；Windows 时区原始 ID=China Standard Time")
          and ts._with_raw_timezone("x", "Eastern Standard Time") == "x")
    print("EDGE_PROBES=E1-E5 PASS; no network/system changes")

    verify_hash_table(root, "2026-12-18-doubao-real-machine-fixes-review.result.md", 5)
    v03_count = verify_hash_table(root, "2026-12-18-doubao-v03-tz-rawid.result.md", 10)
    v03_review = (root / "results/2026-12-18-doubao-v03-tz-rawid.review.md").read_text(encoding="utf-8")
    check("V03_HASH_COUNT_DISCREPANCY_REPRODUCED", v03_count == 10
          and "九个 LF SHA-256" in v03_review and "9/9" in v03_review)
    print("FINDING_V03_HASH_DECLARED=9 ACTUAL_TABLE_ROWS=10; all ten actual hashes verified")

    review_rel = "results/2026-12-18-workbuddy-usenv-real-machine-fixes.review.md"
    before = git(root, "show", f"941c2b8^:{review_rel}")
    after = git(root, "show", f"941c2b8:{review_rel}")
    check("ARITHMETIC_39_TO_38", before.splitlines()[0].startswith("**VERDICT: PASS** · 总分 39 / 40")
          and after.splitlines()[0].startswith("**VERDICT: PASS** · 总分 38 / 40")
          and "10+10+8+10=38" in after and "更正注记" in after)
    check("HISTORY_NOT_REWRITTEN", subprocess.run(
        ["git", "-C", str(root), "merge-base", "--is-ancestor", "e53fbf3", "941c2b8"]
    ).returncode == 0)

    changed = [line for line in git(root, "show", "--format=", "--name-only", "d16ec60").splitlines() if line]
    source = {line for line in changed if line.startswith("us-env/")}
    check("TZ_DELIVERY_16_FILES", len(changed) == 16)
    check("TZ_SOURCE_SCOPE_EXACT", source == {
        "us-env/us_env/time_sync.py", "us-env/us_env/main.py", "us-env/us_env/browser_profile.py"
    })
    print("REVIEW_CROSS_CHECKS_COMPLETE=PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
