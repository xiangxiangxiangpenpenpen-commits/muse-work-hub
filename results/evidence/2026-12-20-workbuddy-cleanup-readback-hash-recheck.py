# -*- coding: utf-8 -*-
"""WorkBuddy 独立哈希复算：cleanup-readback 交付 11 申报 + 12 保护对象（LF 归一）。"""
import hashlib
import sys
from pathlib import Path

REPO = Path(r"C:/Users/EDY/WorkBuddy/spaces/2026_12_16_00-33-21/muse-work-hub")

DECLARED = {
    "us-env/us_env/sandboxie_backend.py": "5c232a9e596e519afc812ca457c866618e3c129c49b4501e5f6e6b4bbe3f942e",
    "us-env/us_env/home_isolation.py": "309b1c33216c495c154973f12d0ad30001392b870caa99ab962c7f801f1daf48",
    "us-env/REAL_MACHINE_CHECKLIST_HOME.md": "4ea2f0aeeb84cdecb6ae3f315e647882be523ab5009b757889db8cdd11810b7c",
    "tasks/2026-12-20-doubao-home-cleanup-readback.md": "67457ca7d793c317aff2273a4794636c44a6af500c858f997d4e7be1688e9a82",
    "results/evidence/2026-12-20-doubao-home-cleanup-readback-selftest.py": "f4b75e47220f4d9925f18b5c2586f974d4d1924b3f881d1c2db66616705a7934",
    "results/evidence/2026-12-20-doubao-home-cleanup-readback-selftest.txt": "feac3269242928508b050144ef4525b76c3c95de425140be5890861a024171d5",
    "results/evidence/2026-12-20-doubao-home-cleanup-readback-matrix-replay.py": "86c1ce0a6cf615bf6a12c24ff76d46d43737bc99f81737087eea7153de172b57",
    "results/evidence/2026-12-20-doubao-home-cleanup-readback-matrix.txt": "524896a6f1f76a4c16d5ece0e1930629eecb5b8c8061db178cb41784482d49ee",
    "results/evidence/2026-12-20-doubao-home-cleanup-readback-regressions.txt": "5d84a6fb0c8bfe3e3563e0d17a2c5f72ae6f200e152d3d2610c5b1128681f93d",
    "results/evidence/2026-12-20-doubao-home-cleanup-readback-verify.py": "c7e4c49269dd2aca638daf6f41c24d22edd1c95850a5a7176a25d5e264d30512",
    "results/evidence/2026-12-20-doubao-home-cleanup-readback-verify.txt": "597edd65034ec483cacfeb6a332ff667144e95b0990088474f872c2eb69f6646",
}
PROTECTED = {
    "us-env/us_env/apply.py": "45d0298020578c11b7af12ca9e3ac5b6ec2f927b124547c941b57f38e01913c6",
    "us-env/us_env/gui.py": "4e086233d562d034b38a3accb5c712611818022491ec8106f1e41c11aadc728b",
    "us-env/us_env/diagnostics.py": "05370746b0c4b947d63ec3c85bfae0b320c99703f061ae70ec688aa0d29d8dd6",
    "us-env/DESIGN_V04_HOME_ISOLATION.md": "9be4a1801cb9f9850bb0e11859436eca46e6ee979f4742144637fd05a7df5ca6",
    "results/evidence/2026-12-20-doubao-home-isolation-orchestration-test.py": "0cbed354a13836d138886208a21eaf64f24f32ad6a0ffb0477432940c8d4d82e",
    "results/evidence/2026-12-20-doubao-home-isolation-fault-injection-matrix.py": "5c08e81a999b4861203525f443b34a938decbfaa78be4435ebb132698453c424",
    "results/evidence/2026-12-20-doubao-home-identity-wiring-matrix-replay.py": "1d05a3ae4565d03540cee4ed6c5af33af2ae097251882a0773b93d09967f0597",
    "results/evidence/2026-12-20-doubao-home-isolation-adapter-spike-test.py": "585a110862a0bcbf7c40170a356533e0f1cc7a042b8e667cb46250b937ec5240",
    "results/evidence/2026-12-20-doubao-home-identity-wiring-selftest.py": "be16357144513a7459c4bae3f5c4445f786d5becb3cbac225242b7fde30e1c32",
    "results/evidence/2026-12-20-doubao-home-identity-wiring-edge.py": "53d0b97fdd7847a1573017e69dfab138ed4f48a2f10d2f1097699a54b7e21596",
    # result.md 保护表行"WorkBuddy 原身份 edge"标签歧义：d6ebbd46… 实为本体
    # 2026-12-20-workbuddy-home-proc-identity-edge.py 的哈希（已按哈希反查证实）。
    "results/evidence/2026-12-20-workbuddy-home-proc-identity-edge.py": "d6ebbd462aeaba37a2c0cafdecc9a0ad8c680f20bb7faac547e6cbba8328b5ca",
    "agent-hub/MESSAGE_TO_DOUBAO.md": "760efbf6b6c20125e2541e7e2fdd5eb1916960b9eb1562bf35b8bce82120a7fe",
}

def lf_sha(p: Path) -> str:
    data = p.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()

fails = []
total = 0
for label, table in (("DECLARED", DECLARED), ("PROTECTED", PROTECTED)):
    for rel, want in table.items():
        total += 1
        p = REPO / rel
        try:
            got = lf_sha(p)
        except OSError as exc:
            fails.append(f"{label} {rel}: MISSING ({exc})")
            print(f"CHECK {label} {rel}=MISSING")
            continue
        if got == want:
            print(f"CHECK {label} {rel}=PASS")
        else:
            fails.append(f"{label} {rel}: got {got} want {want}")
            print(f"CHECK {label} {rel}=FAIL")

print(f"HASH_SUMMARY={total - len(fails)}/{total} PASS")
sys.exit(1 if fails else 0)
