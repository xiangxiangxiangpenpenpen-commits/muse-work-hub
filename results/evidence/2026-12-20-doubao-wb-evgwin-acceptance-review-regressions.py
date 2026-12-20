#!/usr/bin/env python3
"""Four offline Linux regressions; forced dry-run, no live probe or system mutation."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
USENV = ROOT / "us-env"
CASES = [
    ("apply", ["-m", "us_env.apply", "--selftest"], "自测通过 9/9"),
    ("dns", ["-m", "us_env.dns", "--selftest"], "自测通过 9/9"),
    ("realcheck", ["tools/real_machine_check.py", "--selftest"], "5/5"),
    ("verify_v01", ["tools/verify_v01.py"], "FAIL 0"),
]


def main() -> int:
    env = os.environ.copy()
    env.update({
        "USENV_DRY_RUN": "1",
        "USENV_PROBE_LIVE": "0",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONUTF8": "1",
        "PYTHONIOENCODING": "utf-8",
    })
    failures: list[str] = []
    for name, args, expected in CASES:
        print("=" * 72)
        print(f"CASE={name}")
        print("COMMAND=python " + " ".join(args), flush=True)
        proc = subprocess.run(
            [sys.executable, *args], cwd=USENV, env=env,
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=180, check=False,
        )
        output = (proc.stdout or "") + (proc.stderr or "")
        print(output, end="" if output.endswith("\n") else "\n")
        ok = proc.returncode == 0 and expected in output
        print(f"ASSERT expected={expected!r} rc={proc.returncode} result={'PASS' if ok else 'FAIL'}")
        if not ok:
            failures.append(name)
    print("=" * 72)
    print(f"REGRESSION_SUMMARY PASS {len(CASES) - len(failures)}/{len(CASES)} FAIL {len(failures)}")
    if failures:
        print("FAILED_CASES=" + ",".join(failures))
        return 1
    print("OFFLINE_BOUNDARY=USENV_DRY_RUN=1 USENV_PROBE_LIVE=0；未执行真实节点/DNS/防火墙/系统地区修改")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
