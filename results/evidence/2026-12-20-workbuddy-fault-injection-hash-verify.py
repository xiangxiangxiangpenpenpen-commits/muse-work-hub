#!/usr/bin/env python3
"""WorkBuddy independent hash verification for fault-injection delivery."""
import hashlib
import sys
from pathlib import Path

REPO = Path("C:/Users/EDY/WorkBuddy/spaces/2026_12_16_00-33-21/muse-work-hub")

TARGETS = {
    "us-env/us_env/home_isolation.py": 655,
    "results/evidence/2026-12-20-doubao-home-isolation-fault-injection-matrix.py": 325,
    "results/evidence/2026-12-20-doubao-home-isolation-fault-injection-matrix.txt": 72,
    "results/evidence/2026-12-20-doubao-home-isolation-fault-injection-regressions.txt": 236,
}
BOUNDARY = {
    "apply.py": "45d0298020578c11b7af12ca9e3ac5b6ec2f927b124547c941b57f38e01913c6",
    "sandboxie_backend.py": "7f81cd9b3c27ef0b9c2e886b8125cda27124bf2acffd8df00eb092677b415ebe",
    # 申报写 "DESIGN_V04"，实际文件名为 DESIGN_V04_HOME_ISOLATION.md
    "DESIGN_V01.md": "d42b77d9dfe14d5f6ad1b29b933e00afc4386ca58e99f757c952b60ebef99a9f",
    "DESIGN_V02.md": "760c34b31cd51fdcd698e6106344eb570ae5b79bd4a4aa8353343749bafcc41c",
    "DESIGN_V02_ROUND3.md": "fb267ae43e77968b0ac155f0af7abd11e86ff62cff66f7eacf27cb54515117e9",
    "DESIGN_V04_HOME_ISOLATION.md": "9be4a1801cb9f9850bb0e11859436eca46e6ee979f4742144637fd05a7df5ca6",
}


def lf_sha256(data: bytes) -> str:
    return hashlib.sha256(data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")).hexdigest()


fails = 0
for rel, expected_lines in TARGETS.items():
    p = REPO / rel
    data = p.read_bytes()
    h = lf_sha256(data)
    lines = data.replace(b"\r\n", b"\n").replace(b"\r", b"\n").count(b"\n") + (
        0 if data.endswith(b"\n") or not data else 1
    )
    ok = lines == expected_lines
    if not ok:
        fails += 1
    print(f"HASH {'OK' if ok else 'LINE_MISMATCH'} {rel} lines={lines}(expected {expected_lines}) sha={h}")

base = REPO / "us-env" / "us_env"
docs = REPO / "us-env"
for name, expected in BOUNDARY.items():
    p = base / name
    if not p.exists():
        p = docs / name
    if not p.exists():
        print(f"BOUNDARY MISSING {name}")
        fails += 1
        continue
    h = lf_sha256(p.read_bytes())
    ok = h == expected
    if not ok:
        fails += 1
    print(f"BOUNDARY {'OK' if ok else 'MISMATCH'} {name} sha={h}")

print(f"HASH_RESULT={'PASS' if fails == 0 else 'FAIL'} fails={fails}")
sys.exit(0 if fails == 0 else 1)
