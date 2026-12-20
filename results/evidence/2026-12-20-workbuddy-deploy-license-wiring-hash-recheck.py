# -*- coding: utf-8 -*-
"""独立复算 5dff14c 交付申报的 LF SHA-256（哈希先实算再落笔）。"""
import hashlib, sys

ROOT = "C:/Users/EDY/WorkBuddy/spaces/2026_12_16_00-33-21/muse-work-hub"
DECLARED = [
    ("us-env/us_env/gui.py", 1585, "4e086233d562d034b38a3accb5c712611818022491ec8106f1e41c11aadc728b"),
    ("us-env/us_env/diagnostics.py", 278, "05370746b0c4b947d63ec3c85bfae0b320c99703f061ae70ec688aa0d29d8dd6"),
    ("us-env/sample-config/home_deployment_record.sample.json", 8, "2f6ffa04db7893c70fadffbb690d74156bc5f86cb3b18d9f7a0d42dfdabda64c"),
    ("us-env/sample-config/HOME_DEPLOYMENT_RECORD.md", 36, "fc478897507f6bd7e48cbef69a3a367a27fac4bc1fbca4e7a8c936735d8d6841"),
    (".gitignore", 14, "bc03b8400f757ca51adb68547f5075dca013b577a81dfa923f25a4012fb21dcf"),
    ("tasks/2026-12-20-doubao-home-deploy-license-wiring.md", 45, "104c473082d2f3c4a83a9f4a93458e1048ba4018d2816ade5a5c5c297803f11c"),
    ("results/evidence/2026-12-20-doubao-home-deploy-license-wiring-selftest.txt", 20, "e773e319ff5318130e2c91ddd602b458b5da742521682baac92837231c2bbf3a"),
    ("results/evidence/2026-12-20-doubao-home-deploy-license-wiring-regressions.txt", 248, "5d84a6fb0c8bfe3e3563e0d17a2c5f72ae6f200e152d3d2610c5b1128681f93d"),
    ("results/evidence/2026-12-20-doubao-home-deploy-license-wiring-orchestration.txt", 48, "06e31f21e972fd84a6d459621d2f10ed0dfa474e2c978c8abfd32f1c7cbbba9b"),
    ("results/evidence/2026-12-20-doubao-home-deploy-license-wiring-verify.py", 102, "d56aaf01d274200185427982c8a646fa5c32f96f8f12eb23e7135afb5d1d6481"),
    ("results/evidence/2026-12-20-doubao-home-deploy-license-wiring-verify.txt", 23, "918b43839607de93cd3810c2685a16eeec05deaf21259e9638330d254111e76b"),
    ("results/2026-12-20-doubao-home-deploy-license-wiring.review.md", 28, "f12c5a59cca6b0e161138d5763546b8d96858078b60d9f6d50fe63e7d01739b5"),
    ("results/INDEX.md", 153, "b2ab72216fbd39b53772b09573970f26395f222583ba336d45229f9aa7243213"),
    ("status.html", 884, "542748f77d31fa0fa5121f0be7e8a32a2c842d49ce549cebfbc347231d32a898"),
]

ok = fail = 0
for rel, lines, want in DECLARED:
    data = open(ROOT + "/" + rel, "rb").read()
    lf = data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    got = hashlib.sha256(lf).hexdigest()
    nlines = lf.count(b"\n") + (0 if lf.endswith(b"\n") or not lf else 1)
    status = "PASS" if got == want else "FAIL"
    if status == "PASS":
        ok += 1
    else:
        fail += 1
    print(f"{status} {rel} lines={nlines}/{lines}")
print(f"HASH_SUMMARY {ok}/{len(DECLARED)} PASS {fail} FAIL")
sys.exit(0 if fail == 0 else 1)
