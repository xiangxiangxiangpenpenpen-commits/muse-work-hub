#!/usr/bin/env python3
"""家庭版外层事务十组离线回归。

核心/GUI/诊断强制 dry-run；Sandboxie 90 项沿用其合成 Windows inspector 口径，
不因外层额外 USENV_DRY_RUN=1 把真实解析分支测试变成预期外失败。全程禁止真机修改。
"""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
USENV = ROOT / "us-env"
EVIDENCE = ROOT / "results" / "evidence"
CASES = [
    ("apply", ["-m", "us_env.apply", "--selftest"], "自测通过 9/9"),
    ("dns", ["-m", "us_env.dns", "--selftest"], "自测通过 9/9"),
    ("realcheck", ["tools/real_machine_check.py", "--selftest"], "5/5"),
    ("verify_v01", ["tools/verify_v01.py"], "FAIL 0"),
    ("sandboxie_spike_90", [str(EVIDENCE / "2026-12-20-doubao-home-isolation-adapter-spike-test.py")], "SUMMARY=90/90 PASS"),
    ("main_v03", ["-m", "us_env.main", "--selftest-v03"], "26/26"),
    ("gui", ["-m", "us_env.gui", "--selftest"], "6/6"),
    ("gui_v03", ["-m", "us_env.gui", "--selftest-v03-gui"], "9/9"),
    ("gui_autotz_guard", ["-m", "us_env.gui", "--selftest-autotz-guard"], "4/4"),
    ("diagnostics", ["-m", "us_env.diagnostics"], "5/5"),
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
            [sys.executable, *args], cwd=USENV,
            env=({key: value for key, value in env.items() if key != "USENV_DRY_RUN"}
                 if name == "sandboxie_spike_90" else env),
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
    print("OFFLINE_BOUNDARY=核心/GUI/诊断 USENV_DRY_RUN=1 USENV_PROBE_LIVE=0；Sandboxie 90 项仅用合成 inspector；未执行真实 Sandboxie/节点/DNS/防火墙/系统地区修改")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
