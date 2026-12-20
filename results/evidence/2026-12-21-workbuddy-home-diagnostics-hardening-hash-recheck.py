import hashlib, sys
ROOT = "C:/Users/EDY/WorkBuddy/spaces/2026_12_16_00-33-21/muse-work-hub/"
declared = {
    "us-env/us_env/diagnostics.py": (348, "3db49dd49c526b4de69d56bc569efe8a5edcae7c4b277d1c9df196506d7657bd"),
    "results/evidence/2026-12-20-doubao-home-guest-exit-verify-verify.py": (267, "af812fd159de4d260887fcc64a63ff628f7b75ff86ca9c33b2bf95d0869139a6"),
    "tasks/2026-12-20-doubao-home-diagnostics-hardening.md": (40, "5ab727602744690d6cd81110c9af254818b651402ceca9d9f85b2a48d9e31419"),
    "results/evidence/2026-12-20-doubao-home-diagnostics-hardening-selftest.py": (253, "b914800859d91333a011387ac10d72cbf7e9b1ab17a5e199cfb0176b8d41fee4"),
    "results/evidence/2026-12-20-doubao-home-diagnostics-hardening-selftest.txt": (19, "7e8cc274f4393faa9424ddd85a99fbed8893fdfc354a042537a801776ca91f3b"),
    "results/evidence/2026-12-20-doubao-home-diagnostics-hardening-diagnostics.txt": (8, "ba880848f4985fde19957f85ef52693cfe998faee1adf510c263e890c0802bba"),
    "results/evidence/2026-12-20-doubao-home-diagnostics-hardening-verify.txt": (42, "6c2e9dd4da056e4bb6ca0f57f3fa648d88f5de3ff42e9d42e5f9586c7e75e2a4"),
    "results/evidence/2026-12-20-doubao-home-diagnostics-hardening-regressions.txt": (252, "10b28fb2301a5284443b19bfae870deac96b7ceec17278fbf561617cb85568e6"),
}
protected = {
    "us-env/us_env/apply.py": "45d0298020578c11b7af12ca9e3ac5b6ec2f927b124547c941b57f38e01913c6",
    "us-env/us_env/gui.py": "4e086233d562d034b38a3accb5c712611818022491ec8106f1e41c11aadc728b",
    "us-env/us_env/home_isolation.py": "60db6a6b696e00a30258a17e4095ecf24aa8f0342053909aa5851877f8fec95b",
    "us-env/us_env/sandboxie_backend.py": "1c3efe42b91cd02ba320164b35f33e6657ad7b1a00c04e7e0e1c0323db189b48",
    "us-env/REAL_MACHINE_CHECKLIST_HOME.md": "99ebc0c608e09b6a5efc5f6264265e68de1517386ac3431417e8d31ecc8542d2",
    "us-env/DESIGN_V04_HOME_ISOLATION.md": "9be4a1801cb9f9850bb0e11859436eca46e6ee979f4742144637fd05a7df5ca6",
    "agent-hub/MESSAGE_TO_DOUBAO.md": "a65c5b5b0574b70c5ec91db160eb0a19c0170c1017e08c9bcde55a844c9af9c4",
}
fails = 0
for rel, (lines, sha) in declared.items():
    b = open(ROOT + rel, "rb").read()
    h = hashlib.sha256(b.replace(b"\r\n", b"\n")).hexdigest()
    n = b.replace(b"\r\n", b"\n").count(b"\n")
    ok = (h == sha) and (n == lines)
    if not ok: fails += 1
    print(f"DECLARED {rel}: lines={n}/{lines} sha={'OK' if h==sha else 'MISMATCH'} -> {'PASS' if ok else 'FAIL'}")
for rel, sha in protected.items():
    b = open(ROOT + rel, "rb").read()
    h = hashlib.sha256(b.replace(b"\r\n", b"\n")).hexdigest()
    if h != sha: fails += 1
    print(f"PROTECTED {rel}: {'PASS' if h==sha else 'FAIL'}")
print(f"HASH_RESULT={'PASS' if fails==0 else 'FAIL'} failures={fails}")
sys.exit(0 if fails == 0 else 1)
