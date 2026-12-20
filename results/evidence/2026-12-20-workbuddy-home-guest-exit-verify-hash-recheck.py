# -*- coding: utf-8 -*-
"""WorkBuddy 独立哈希复算（22:05 档）：home-guest-exit-verify 交付 11 申报 + 11 保护。"""
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

DECLARED = {
    "us-env/us_env/sandboxie_backend.py": ("1152", "1c3efe42b91cd02ba320164b35f33e6657ad7b1a00c04e7e0e1c0323db189b48"),
    "us-env/us_env/home_isolation.py": ("908", "60db6a6b696e00a30258a17e4095ecf24aa8f0342053909aa5851877f8fec95b"),
    "us-env/REAL_MACHINE_CHECKLIST_HOME.md": ("242", "99ebc0c608e09b6a5efc5f6264265e68de1517386ac3431417e8d31ecc8542d2"),
    "tasks/2026-12-20-doubao-home-guest-exit-verify.md": ("35", "48a3f84d488620c565c8ace9ab663d1b0a98e9585cf9cbc91093956ec82209eb"),
    "results/evidence/2026-12-20-doubao-home-guest-exit-verify-selftest.py": ("358", "2e63bf2c379f578adc4f894992ce15c0283b6e6ce94dcea9dcd2482a41dfdb37"),
    "results/evidence/2026-12-20-doubao-home-guest-exit-verify-selftest.txt": ("21", "b988bff641c5f0b6ea9269b37bc4e25b10616d4bbe0ab12972d4cbd0be81af59"),
    "results/evidence/2026-12-20-doubao-home-guest-exit-verify-matrix-replay.py": ("125", "1be8b75b6677d5561e1a47ab7a54ace032da8f05bd928d3e2ded84e36ac265e7"),
    "results/evidence/2026-12-20-doubao-home-guest-exit-verify-matrix.txt": ("81", "875531979b020050a191fd051f6308389e31b5be22a7937b2840be8c347dea42"),
    "results/evidence/2026-12-20-doubao-home-guest-exit-verify-regressions.txt": ("248", "5d84a6fb0c8bfe3e3563e0d17a2c5f72ae6f200e152d3d2610c5b1128681f93d"),
    "results/evidence/2026-12-20-doubao-home-guest-exit-verify-verify.py": ("250", "285932b6b6f62c90cffa85a06a6f20d404a80aad75fa4b24b577d0bfa79d152e"),
    "results/evidence/2026-12-20-doubao-home-guest-exit-verify-verify.txt": ("42", "bf8db1f4c72bf383d480976c73f11b087e7c8151d068acf0df81ac2aca25e3f8"),
}

PROTECTED = {
    "us-env/us_env/apply.py": "45d0298020578c11b7af12ca9e3ac5b6ec2f927b124547c941b57f38e01913c6",
    "us-env/us_env/gui.py": "4e086233d562d034b38a3accb5c712611818022491ec8106f1e41c11aadc728b",
    "us-env/us_env/diagnostics.py": "05370746b0c4b947d63ec3c85bfae0b320c99703f061ae70ec688aa0d29d8dd6",
    "us-env/DESIGN_V04_HOME_ISOLATION.md": "9be4a1801cb9f9850bb0e11859436eca46e6ee979f4742144637fd05a7df5ca6",
    "results/evidence/2026-12-20-doubao-home-isolation-orchestration-test.py": "0cbed354a13836d138886208a21eaf64f24f32ad6a0ffb0477432940c8d4d82e",
    "results/evidence/2026-12-20-doubao-home-isolation-fault-injection-matrix.py": "5c08e81a999b4861203525f443b34a938decbfaa78be4435ebb132698453c424",
    "results/evidence/2026-12-20-doubao-home-identity-wiring-matrix-replay.py": "1d05a3ae4565d03540cee4ed6c5af33af2ae097251882a0773b93d09967f0597",
    "results/evidence/2026-12-20-doubao-home-cleanup-readback-matrix-replay.py": "86c1ce0a6cf615bf6a12c24ff76d46d43737bc99f81737087eea7153de172b57",
    "results/evidence/2026-12-20-doubao-home-isolation-adapter-spike-test.py": "585a110862a0bcbf7c40170a356533e0f1cc7a042b8e667cb46250b937ec5240",
    "results/evidence/2026-12-20-doubao-home-cleanup-readback-selftest.py": "f4b75e47220f4d9925f18b5c2586f974d4d1924b3f881d1c2db66616705a7934",
    "agent-hub/MESSAGE_TO_DOUBAO.md": "34bed267ce51cd2aabcf5ab5f434fcad7e8fc874f125ed6e826b11ed31e74ac0",
}


def lf_sha(path: Path):
    raw = path.read_bytes()
    norm = raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    # 行数口径：与申报一致按实际行数（splitlines，尾换行不另计）
    return hashlib.sha256(norm).hexdigest(), len(norm.split(b"\n")) if not norm.endswith(b"\n") else len(norm.split(b"\n")) - 1


fails = []
checked = 0
print("== DECLARED ==")
for rel, (lines, expect) in DECLARED.items():
    p = ROOT / rel
    if not p.exists():
        print(f"FAIL missing {rel}")
        fails.append(rel)
        continue
    h, n = lf_sha(p)
    ok = h == expect and str(n) == lines
    checked += 1
    print(f"{'PASS' if ok else 'FAIL'} {rel} lines={n}/{lines} sha={h[:16]}…")
    if not ok:
        fails.append(rel)
print("== PROTECTED ==")
for rel, expect in PROTECTED.items():
    p = ROOT / rel
    if not p.exists():
        print(f"FAIL missing {rel}")
        fails.append(rel)
        continue
    h, _n = lf_sha(p)
    ok = h == expect
    checked += 1
    print(f"{'PASS' if ok else 'FAIL'} {rel} sha={h[:16]}…")
    if not ok:
        fails.append(rel)
print(f"TOTAL checked={checked} fails={len(fails)}")
sys.exit(1 if fails else 0)
