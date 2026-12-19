#!/usr/bin/env python3
"""WorkBuddy 07:05 round: independently verify doubao wb-evidence-guard-verify-review claims."""
import hashlib, subprocess, sys

ROOT = r"C:/Users/EDY/WorkBuddy/spaces/2026_12_16_00-33-21/muse-work-hub"

def git(*args):
    return subprocess.run(["git", "-C", ROOT, *args], capture_output=True, check=True).stdout

def blob(commit, rel):
    return git("show", f"{commit}:{rel}")

def lf_sha(raw):
    return hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()

fails = []

# 1. Doubao's three declared artifacts (at delivery commit 5b37540)
PY = "results/evidence/2026-12-20-doubao-wb-evidence-guard-verify-review.py"
TX = "results/evidence/2026-12-20-doubao-wb-evidence-guard-verify-review-linux.txt"
MYWIN = "results/evidence/2026-12-20-workbuddy-v04-evidence-guard-windows-verify.txt"
expect = [
    ("DOUBAO_PY", "5b37540", PY, 147, "c406f0c94cf701c13db5e9a0325e5d600cf8be414dc773d493954bcc3e530c93"),
    ("DOUBAO_LINUX_TXT", "5b37540", TX, 26, "9fc1abac8613421ac7914e0a0122a8203b95702ab896f172aa7b3e3b30d0a60f"),
    ("MY_WINDOWS_VERIFY", "76b8580", MYWIN, 82, "ec8efd7cadf3c4ba31dd6e7303d2cd5832d79a6351dccbd1738a41ebf9d20f1b"),
]
for name, commit, rel, lines, dig in expect:
    raw = blob(commit, rel)
    data = raw.replace(b"\r\n", b"\n")
    n = len(data.decode("utf-8").splitlines())
    ok = (n == lines and lf_sha(raw) == dig)
    print(f"CHECK {name}: lines={n}/{lines} sha_ok={lf_sha(raw)==dig} -> {'PASS' if ok else 'FAIL'}")
    if not ok: fails.append(name)

# 2. Linux archive vs Windows archive byte identity (fixed git objects, platform-independent)
linux_blob = blob("6395df4", "results/evidence/2026-12-20-doubao-v04-evidence-guard-check.txt")
win_blob = blob("76b8580", MYWIN)
print(f"CHECK ARCHIVES_BYTE_IDENTICAL: {linux_blob == win_blob}")
if linux_blob != win_blob: fails.append("ARCHIVES")

# 3. Delivery scope of 6395df4 = exactly 10 files
scope = git("diff-tree", "--no-commit-id", "--name-only", "-r", "6395df4").decode().splitlines()
print(f"CHECK DELIVERY_SCOPE_10: {len(scope)} files")
for p in sorted(scope): print("   ", p)
if len(scope) != 10: fails.append("SCOPE")

# 4. Script fix numstat 4/4 (8744d08 -> 6395df4)
ns = git("diff", "--numstat", "8744d08", "6395df4", "--",
         "results/evidence/2026-12-20-doubao-v04-checker-windows-fix-check.py").decode().split()
print(f"CHECK SCRIPT_NUMSTAT_4_4: {ns[:2]}")
if ns[:2] != ["4", "4"]: fails.append("NUMSTAT")

# 5. Checker hash locked at 4ffafa33 at 6395df4
ck = blob("6395df4", "results/evidence/2026-12-20-doubao-v04-count-fix-check.py")
print(f"CHECK CHECKER_HASH: {lf_sha(ck)[:8]}... -> {lf_sha(ck) == '4ffafa339257641ab81f918aa07cb96774087446e47add501fcd5865855eb2f4'}")
if lf_sha(ck) != "4ffafa339257641ab81f918aa07cb96774087446e47add501fcd5865855eb2f4": fails.append("CHECKER")

# 6. Cross-review append 16/0 (9af0a28 -> 6395df4 on path-fix review)
ns2 = git("diff", "--numstat", "9af0a28", "6395df4", "--",
          "results/2026-12-20-doubao-v04-checker-windows-fix.review.md").decode().split()
print(f"CHECK CROSS_REVIEW_16_0: {ns2[:2]}")
if ns2[:2] != ["16", "0"]: fails.append("CROSS16")

# 7. Home review typo fix 1/1 (9af0a28 -> 6395df4)
ns3 = git("diff", "--numstat", "9af0a28", "6395df4", "--",
          "results/2026-12-20-doubao-home-isolation-design.review.md").decode().split()
print(f"CHECK TYPO_FIX_1_1: {ns3[:2]}")
if ns3[:2] != ["1", "1"]: fails.append("TYPO1")

print()
print(f"WBUDDY_VERIFY_SUMMARY={'ALL PASS' if not fails else 'FAILS=' + ','.join(fails)}")
sys.exit(1 if fails else 0)
