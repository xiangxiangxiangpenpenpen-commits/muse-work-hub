#!/usr/bin/env python3
"""WorkBuddy 独立哈希复算：home-proc-identity 12 项申报 + 5 项保护对象（LF 口径）。"""
from pathlib import Path
import hashlib

ROOT = Path(r"C:/Users/EDY/WorkBuddy/spaces/2026_12_16_00-33-21/muse-work-hub")

DECLARED = {
    "us-env/us_env/sandboxie_backend.py": "6ae64c993b1f7c4890599d579ac8e550b9bb033d5afd91d385d31d3b420cd7fd",
    "us-env/REAL_MACHINE_CHECKLIST_HOME.md": "16e49f0f98bf9f87625aed85e2241a9657d69e410c482eacedc39131e0faf403",
    "tasks/2026-12-20-doubao-home-proc-identity.md": "d92068f9a30a091e0e3337e1e67da80b8b2930872cf95d0a38a2cb9fa742b84d",
    "results/evidence/2026-12-20-doubao-home-proc-identity-selftest.py": "741dc18e44891757edbce091c4298da7ebf1b2c77c13ff27bd5aad65ee0971da",
    "results/evidence/2026-12-20-doubao-home-proc-identity-selftest.txt": "b82cd739499299b12b8a045b5e09f4b84817e714b0618912f20b61d0a4beeca6",
    "results/evidence/2026-12-20-doubao-home-proc-identity-matrix.txt": "8042a6d95c6399a48d69b254c1690549061b7c61ac68016f252c9676f573794f",
    "results/evidence/2026-12-20-doubao-home-proc-identity-regressions.txt": "5d84a6fb0c8bfe3e3563e0d17a2c5f72ae6f200e152d3d2610c5b1128681f93d",
    "results/evidence/2026-12-20-doubao-home-proc-identity-verify.py": "13b9c30a55532b6b4bfa1c4f569111f18031db6de47113ccee97b286df71b750",
    "results/evidence/2026-12-20-doubao-home-proc-identity-verify.txt": "b0cbd7e6b416f02455aedd084390bff78c961c95c065b9bd90452c4eba2b536c",
    "results/2026-12-20-doubao-home-proc-identity.review.md": "244c56d20b620603b4d8c946270d289e53d3307c57aae1b921a8f2844f0dd32d",
    "results/INDEX.md": "9d204f26b0ba638d772ad4bf991c236130d91a95d2d60df4ddd33a91d3191ebb",
    "status.html": "c244343951134dc5990c43d8de5c787b3187a3b51c4eab8ca573e323087b23b7",
}
PROTECTED = {
    "us-env/us_env/apply.py": "45d0298020578c11b7af12ca9e3ac5b6ec2f927b124547c941b57f38e01913c6",
    "us-env/us_env/home_isolation.py": "367e403524e7713c3fb2edbc7f092a8787ad003567439c5d4ea660cf9cf7af2b",
    "us-env/us_env/gui.py": "4e086233d562d034b38a3accb5c712611818022491ec8106f1e41c11aadc728b",
    "us-env/us_env/diagnostics.py": "05370746b0c4b947d63ec3c85bfae0b320c99703f061ae70ec688aa0d29d8dd6",
    "us-env/DESIGN_V04_HOME_ISOLATION.md": "9be4a1801cb9f9850bb0e11859436eca46e6ee979f4742144637fd05a7df5ca6",
}

fails = 0
for table, label in ((DECLARED, "DECLARED"), (PROTECTED, "PROTECTED")):
    for name, expected in table.items():
        raw = (ROOT / name).read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
        got = hashlib.sha256(raw).hexdigest()
        ok = got == expected
        if not ok:
            fails += 1
        print(f"{label} {'PASS' if ok else 'FAIL'} {name} {got if not ok else ''}")
print(f"WB_HASH_RESULT={'PASS' if fails == 0 else 'FAIL'} total={len(DECLARED)+len(PROTECTED)} failures={fails}")
if fails:
    raise SystemExit(1)
