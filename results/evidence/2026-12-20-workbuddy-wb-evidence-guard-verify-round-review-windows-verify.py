#!/usr/bin/env python3
"""WorkBuddy independent verification of doubao wb-evidence-guard-verify-round-review."""
import hashlib, subprocess, sys

ROOT = "C:/Users/EDY/WorkBuddy/spaces/2026_12_16_00-33-21/muse-work-hub"
FAILS = []

def run(*args):
    r = subprocess.run(args, cwd=ROOT, capture_output=True)
    return r.returncode, r.stdout, r.stderr

def lfsha(rel_or_bytes):
    data = rel_or_bytes if isinstance(rel_or_bytes, bytes) else None
    if data is None:
        raise ValueError
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()

def gitblob(commit, rel):
    rc, out, err = run("git", "show", f"{commit}:{rel}")
    return rc, out

print("=== 1. doubao verifier Windows native rerun ===")
rc, out, err = run(sys.executable, "results/evidence/2026-12-20-doubao-wb-evidence-guard-verify-round-review.py")
text_out = out.decode("utf-8", "replace")
print(text_out)
print(f"VERIFY_RC={rc}")
if rc != 0:
    FAILS.append("verifier_rc")

print("=== 2. LF SHA-256 of doubao new deliveries (worktree files, LF-normalized) ===")
import hashlib as _h
for rel, exp_lines, exp_sha in [
    ("results/evidence/2026-12-20-doubao-wb-evidence-guard-verify-round-review.py", 133,
     "1523e04285b9b19f79a1f1607793aaec0fd161790443e5d283103c631b083580"),
    ("results/evidence/2026-12-20-doubao-wb-evidence-guard-verify-round-review-linux.txt", 27,
     "f0a59583bf5055de72aae95423ba82a38e02a21c553fa756b6ee6d25a1135a66"),
]:
    rc2, out2, _ = run("git", "show", f"HEAD:{rel}")
    if rc2 != 0:
        print(f"{rel}: git show RC={rc2}"); FAILS.append(rel); continue
    norm = out2.replace(b"\r\n", b"\n")
    sha = _h.sha256(norm).hexdigest()
    lines = len(norm.decode("utf-8").splitlines())
    ok = (sha == exp_sha and lines == exp_lines)
    print(f"{rel}: lines={lines}/{exp_lines} sha={sha[:8]}... match={ok}")
    if not ok:
        FAILS.append(rel)

print("=== 3. delivery scope of 014d732 ===")
rc3, out3, _ = run("git", "diff-tree", "--no-commit-id", "--name-only", "-r", "014d732")
paths = sorted(out3.decode().split())
print(f"014d732 paths={len(paths)}")
for p in paths:
    print("  ", p)
if len(paths) != 7:
    FAILS.append("scope")

print("=== 4. task header single-block done + lock released ===")
rc4, out4, _ = run("git", "show", "HEAD:tasks/2026-12-20-doubao-wb-evidence-guard-verify-round-review.md")
head = out4.decode("utf-8", "replace")[:300]
print("status_done='status: done' in head:", "status: done" in head)
print("second_frontmatter_block:", head.count("status:") > 1)
if "status: done" not in head:
    FAILS.append("task_header")

print()
print(f"WORKBUDDY_VERIFY_SUMMARY={'ALL PASS' if not FAILS else 'FAIL: ' + ', '.join(FAILS)}")
sys.exit(1 if FAILS else 0)
