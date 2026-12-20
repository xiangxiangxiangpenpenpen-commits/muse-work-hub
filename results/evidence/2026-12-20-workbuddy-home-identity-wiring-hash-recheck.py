# WorkBuddy 2026-12-20 20:05 档 独立哈希复算（LF SHA-256）
import hashlib, pathlib

M = pathlib.Path(r"C:\Users\EDY\WorkBuddy\spaces\2026_12_16_00-33-21\muse-work-hub")

DECLARED = {
    "us-env/us_env/sandboxie_backend.py": "30cff43083102eaafac0eaf5d62cec977f5b508d9dd5960f03527587f62cbd07",
    "us-env/us_env/home_isolation.py": "f105c1710259abc0b13816f9482720b327c3cf04891e1a39be2880ce58dd41f2",
    "us-env/REAL_MACHINE_CHECKLIST_HOME.md": "73bd217a736a85e762c88c171add826c4884765d9c4f1a15ee567d7921a76dbc",
    "tasks/2026-12-20-doubao-home-identity-wiring.md": "2def330d259961c9c5f1d4eadf9759942cdb174def679fa594ce2c3f3443a0ab",
    "results/evidence/2026-12-20-doubao-home-identity-wiring-selftest.py": "be16357144513a7459c4bae3f5c4445f786d5becb3cbac225242b7fde30e1c32",
    "results/evidence/2026-12-20-doubao-home-identity-wiring-selftest.txt": "fcc4585d85e0896e1c031e0e908aa5457ad5c6664247ea987fe29ddce354f38a",
    "results/evidence/2026-12-20-doubao-home-identity-wiring-edge.py": "53d0b97fdd7847a1573017e69dfab138ed4f48a2f10d2f1097699a54b7e21596",
    "results/evidence/2026-12-20-doubao-home-identity-wiring-edge.txt": "5048b6b6ee9779dfee95e0e1f0d557bb414bd5d7d040ba8ac5dbdffca16d2cd8",
    "results/evidence/2026-12-20-doubao-home-identity-wiring-matrix-replay.py": "1d05a3ae4565d03540cee4ed6c5af33af2ae097251882a0773b93d09967f0597",
    "results/evidence/2026-12-20-doubao-home-identity-wiring-matrix.txt": "e4c464d5a1a5f6189ccd870c326259b11af1ca42b25ecdef2ebfa8bde3491502",
    "results/evidence/2026-12-20-doubao-home-identity-wiring-regressions.txt": "5d84a6fb0c8bfe3e3563e0d17a2c5f72ae6f200e152d3d2610c5b1128681f93d",
    "results/evidence/2026-12-20-doubao-home-identity-wiring-verify.py": "1abf8c5d2b56e3f25b65cfad28d820348d536fd92797c2806b09482a224282b2",
    "results/evidence/2026-12-20-doubao-home-identity-wiring-verify.txt": "8a7dab01b04131527aff810787bb1653ef90caf9d8227c2e9f37d662ea04e025",
    "results/evidence/2026-12-20-workbuddy-home-proc-identity-edge.py": "d6ebbd462aeaba37a2c0cafdecc9a0ad8c680f20bb7faac547e6cbba8328b5ca",
    "results/evidence/2026-12-20-doubao-home-isolation-fault-injection-matrix.py": "5c08e81a999b4861203525f443b34a938decbfaa78be4435ebb132698453c424",
    "us-env/us_env/apply.py": "45d0298020578c11b7af12ca9e3ac5b6ec2f927b124547c941b57f38e01913c6",
    "us-env/us_env/gui.py": "4e086233d562d034b38a3accb5c712611818022491ec8106f1e41c11aadc728b",
    "us-env/us_env/diagnostics.py": "05370746b0c4b947d63ec3c85bfae0b320c99703f061ae70ec688aa0d29d8dd6",
    "us-env/DESIGN_V04_HOME_ISOLATION.md": "9be4a1801cb9f9850bb0e11859436eca46e6ee979f4742144637fd05a7df5ca6",
}

ok = fail = missing = 0
for rel, want in DECLARED.items():
    p = M / rel
    if not p.exists():
        print(f"MISSING {rel}")
        missing += 1
        continue
    data = p.read_bytes()
    got = hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()
    if got == want:
        ok += 1
    else:
        fail += 1
        print(f"MISMATCH {rel}\n  want={want}\n  got ={got}")
print(f"HASH_RESULT PASS={ok} FAIL={fail} MISSING={missing}")
