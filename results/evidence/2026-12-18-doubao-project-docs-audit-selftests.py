#!/usr/bin/env python3
"""逐条复放 PROJECT_DOCS §6 的十条命令；强制离线并保留原始 stdout/stderr。"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone

COMMANDS = [
    ("nodes", ["-m", "us_env.nodes"]),
    ("health", ["-m", "us_env.health"]),
    ("apply", ["-m", "us_env.apply", "--selftest"]),
    ("dns", ["-m", "us_env.dns", "--selftest"]),
    ("time_sync", ["-m", "us_env.time_sync", "--selftest"]),
    ("browser_profile", ["-m", "us_env.browser_profile", "--selftest"]),
    ("tray", ["-m", "us_env.tray"]),
    ("main_v03", ["-m", "us_env.main", "--selftest-v03"]),
    ("gui", ["-m", "us_env.gui", "--selftest"]),
    ("gui_v03", ["-m", "us_env.gui", "--selftest-v03-gui"]),
]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--label", default="final")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    us_env = root / "us-env"
    env = os.environ.copy()
    env.update({
        "PYTHONDONTWRITEBYTECODE": "1",
        "USENV_DRY_RUN": "1",
        "USENV_PROBE_LIVE": "0",
    })
    print(f"LABEL={args.label}")
    print("UTC=" + datetime.now(timezone.utc).isoformat(timespec="seconds"))
    print(f"PLATFORM={sys.platform}; PYTHON={sys.version.split()[0]}; CWD=us-env")
    print("ENV: USENV_DRY_RUN=1 USENV_PROBE_LIVE=0 PYTHONDONTWRITEBYTECODE=1")
    print("说明：以下是 Linux 离线/dry-run 结果，不是 Windows 真机验收；tray 仅做本地回环通信自测。")
    results: list[tuple[str, int]] = []
    for index, (name, suffix) in enumerate(COMMANDS, 1):
        command = [sys.executable, *suffix]
        documented = "python " + " ".join(suffix)
        print("\n" + "=" * 78)
        print(f"[{index}/10] {name}: {documented}")
        try:
            proc = subprocess.run(
                command, cwd=us_env, env=env, text=True, errors="replace",
                capture_output=True, timeout=150, check=False,
            )
            rc = proc.returncode
            stdout, stderr = proc.stdout, proc.stderr
        except subprocess.TimeoutExpired as exc:
            rc = 124
            stdout = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
            stderr = (exc.stderr or "") if isinstance(exc.stderr, str) else ""
            stderr += "\nTIMEOUT after 150 seconds"
        print(f"RC={rc}")
        print("--- STDOUT ---")
        print(stdout, end="" if stdout.endswith("\n") or not stdout else "\n")
        print("--- STDERR ---")
        print(stderr, end="" if stderr.endswith("\n") or not stderr else "\n")
        results.append((name, rc))
    print("\n" + "=" * 78)
    print("SUMMARY " + " ".join(f"{name}:{'PASS' if rc == 0 else 'FAIL'}(rc={rc})" for name, rc in results))
    passed = sum(rc == 0 for _, rc in results)
    print(f"TOTAL={passed}/10")
    return 0 if passed == 10 else 1


if __name__ == "__main__":
    raise SystemExit(main())
