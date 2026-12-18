#!/usr/bin/env python3
"""GAP-3 门禁加固可重放离线回归；强制 dry-run，不访问真实网络或修改系统。"""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
USENV = ROOT / "us-env"
CASES = [
    ("autotz-guard", ["-m", "us_env.gui", "--selftest-autotz-guard"], "专项自测通过 4/4"),
    ("gui", ["-m", "us_env.gui", "--selftest"], "自检通过：6/6"),
    ("gui-v03", ["-m", "us_env.gui", "--selftest-v03-gui"], "接线自测通过 9/9"),
    ("apply", ["-m", "us_env.apply", "--selftest"], "自测通过 9/9"),
    ("dns", ["-m", "us_env.dns", "--selftest"], "自测通过 9/9"),
    ("time-sync", ["-m", "us_env.time_sync", "--selftest"], "自测通过 11/11"),
    ("verify-v01", ["tools/verify_v01.py"], "FAIL 0"),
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
    print("OFFLINE_BOUNDARY=USENV_DRY_RUN=1 USENV_PROBE_LIVE=0；未执行真实时区/NTP/DNS/防火墙修改")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
