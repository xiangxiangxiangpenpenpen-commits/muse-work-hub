# -*- coding: utf-8 -*-
"""WorkBuddy independent hash/scope verification for doubao wb-clarify-round-regressions-review."""
import hashlib, subprocess, sys

ROOT = "C:/Users/EDY/WorkBuddy/spaces/2026_12_16_00-33-21/muse-work-hub"
P = "results/evidence/2026-12-19-doubao-wb-clarify-round-regressions-review"

FILES = [
    ("doubao_replayer", f"{P}.py", 342, "61fcb71f"),
    ("doubao_linux_out", f"{P}.txt", 71, "d7d13199"),
    ("wb_win_51", "results/evidence/2026-12-19-workbuddy-wb-clarify-round-windows-review-windows-verify.txt", 51, "ddb1b879"),
    ("regress50", "results/evidence/2026-12-19-workbuddy-clarify-round-windows-regressions.txt", 50, "7e8dae16"),
    ("wb_verifier", "results/evidence/2026-12-19-workbuddy-clarify-round-verify.py", 49, "9599d492"),
    ("wb_verifier_out", "results/evidence/2026-12-19-workbuddy-clarify-round-verify.txt", 10, "86eadcb3"),
    ("apply_linux", f"{P}-apply-linux.txt", 10, "dfb9f939"),
    ("dns_linux", f"{P}-dns-linux.txt", 10, "a628f423"),
    ("realcheck_linux", f"{P}-realcheck-linux.txt", 6, "3f214604"),
    ("verify_linux", f"{P}-verify-v01-linux.txt", 15, "4e47ddfd"),
    ("doubao_linux_51", "results/evidence/2026-12-19-doubao-wb-clarify-round-windows-review.txt", 51, "5b82b3e3"),
]

def lfsha(path):
    data = open(path, "rb").read().replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest(), len(data.decode("utf-8").splitlines())

fails = 0
for name, rel, lines, prefix in FILES:
    try:
        sha, n = lfsha(f"{ROOT}/{rel}")
        ok = n == lines and sha.startswith(prefix)
        if not ok: fails += 1
        print(f"{'PASS' if ok else 'FAIL'} {name} lines={n}/{lines} sha={sha[:12]} expect={prefix}")
    except OSError as e:
        fails += 1
        print(f"FAIL {name} missing: {e}")

def diff_tree(rev):
    out = subprocess.run(["git", "-C", ROOT, "diff-tree", "-r", "--name-only", rev],
                         capture_output=True, text=True).stdout.splitlines()
    return len(out) - 1, out[1:]

for rev, exp in (("5bcfa0c", 8), ("233a62d", 7)):
    n, paths = diff_tree(rev)
    ok = n == exp
    if not ok: fails += 1
    print(f"{'PASS' if ok else 'FAIL'} paths@{rev} = {n}/{exp}")
    if not ok:
        for p in paths: print("   ", p)

# pure-append numstat checks
def numstat(rev_from, rev_to, path):
    out = subprocess.run(["git", "-C", ROOT, "diff-tree", "-r", "--numstat", rev_from, rev_to, "--", path],
                         capture_output=True, text=True).stdout
    for line in out.splitlines():
        if "\t" in line and not line.startswith(rev_to[:4]):
            a, d, _ = line.split("\t")
            return a, d
    return None

for frm, to, path, exp in (
    ("5bcfa0c", "233a62d", "results/2026-12-19-doubao-wb-clarify-round-windows-review.review.md", "16/0"),
    ("3759e77", "233a62d", "results/2026-12-19-doubao-wb-clarify-round-review.review.md", "4/0"),
):
    got = numstat(frm, to, path)
    ok = got == tuple(exp.split("/"))
    if not ok: fails += 1
    print(f"{'PASS' if ok else 'FAIL'} numstat {frm[:7]}..{to[:7]} {path.split('/')[-1]} = {got} expect={exp}")

# platform diff lines: wb win 51 vs doubao linux 51
a = open(f"{ROOT}/{FILES[2][1]}", "rb").read().replace(b"\r\n", b"\n").decode("utf-8").splitlines()
b = open(f"{ROOT}/{FILES[10][1]}", "rb").read().replace(b"\r\n", b"\n").decode("utf-8").splitlines()
diffs = [i + 1 for i, (x, y) in enumerate(zip(a, b)) if x != y]
ok = diffs == [2, 6, 50]
if not ok: fails += 1
print(f"{'PASS' if ok else 'FAIL'} win51-vs-linux51 diff lines = {diffs} expect [2,6,50]")
for i in diffs:
    print(f"   [{i}] WIN: {a[i-1][:80]}")
    print(f"   [{i}] LIN: {b[i-1][:80]}")

print(f"SUMMARY fails={fails}")
sys.exit(1 if fails else 0)
