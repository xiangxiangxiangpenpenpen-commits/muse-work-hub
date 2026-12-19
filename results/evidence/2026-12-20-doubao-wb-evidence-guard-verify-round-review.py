#!/usr/bin/env python3
"""Cross-review WorkBuddy's Windows acceptance of the v04 evidence-guard review."""
import hashlib
import platform
import subprocess
import sys

F = "f601a63"  # WorkBuddy Windows acceptance under review
D = "5b37540"  # Doubao delivery accepted by WorkBuddy
G = "6395df4"  # Evidence-guard delivery
W = "76b8580"  # Earlier Windows double-green acceptance
A = "8744d08"
N = "9af0a28"

DPY = "results/evidence/2026-12-20-doubao-wb-evidence-guard-verify-review.py"
DTX = "results/evidence/2026-12-20-doubao-wb-evidence-guard-verify-review-linux.txt"
OLDWIN = "results/evidence/2026-12-20-workbuddy-v04-evidence-guard-windows-verify.txt"
WBPY = "results/evidence/2026-12-20-workbuddy-wb-evidence-guard-verify-review-windows-verify.py"
WBTX = "results/evidence/2026-12-20-workbuddy-wb-evidence-guard-verify-review-windows-verify.txt"
REVIEW = "results/2026-12-20-doubao-wb-evidence-guard-verify-review.review.md"
PREVTASK = "tasks/2026-12-20-doubao-wb-evidence-guard-verify-review.md"
NEWTASK = "tasks/2026-12-20-doubao-wb-evidence-guard-verify-round-review.md"
CACHE = {}
FAILS = []
COUNT = 0


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, check=True).stdout


def blob(commit, rel):
    key = (commit, rel)
    if key not in CACHE:
        CACHE[key] = git("show", f"{commit}:{rel}").replace(b"\r\n", b"\n")
    return CACHE[key]


def text(commit, rel):
    return blob(commit, rel).decode("utf-8")


def sha(commit, rel):
    return hashlib.sha256(blob(commit, rel)).hexdigest()


def check(name, condition, detail=""):
    global COUNT
    COUNT += 1
    ok = bool(condition)
    print(f"CHECK {name}={'PASS' if ok else 'FAIL'}" + (f" · {detail}" if detail else ""))
    if not ok:
        FAILS.append(name)


def numstat(left, right, rel):
    return git("diff", "--numstat", left, right, "--", rel).decode().split()[:2]


def scope(commit):
    return set(git("diff-tree", "--no-commit-id", "--name-only", "-r", commit).decode().splitlines())


system = platform.system()
if system not in ("Linux", "Windows"):
    print(f"CHECK SUPPORTED_PLATFORM=FAIL · {system}")
    sys.exit(2)

expected_f = {REVIEW, "results/INDEX.md", "status.html", WBPY, WBTX, NEWTASK}
expected_d = {
    "results/2026-12-20-doubao-wb-evidence-guard-verify-review.result.md",
    REVIEW, DPY, DTX, PREVTASK, "results/INDEX.md", "status.html"
}
check("WORKBUDDY_SCOPE_EXACT_6", scope(F) == expected_f, str(len(scope(F))))
check("DOUBAO_PRIOR_SCOPE_EXACT_7", scope(D) == expected_d, str(len(scope(D))))
check("BOTH_DELIVERIES_NO_PRODUCT_OR_DESIGN", not any(
    p.startswith(("us-env/", "agent-hub/", "design/")) or p.endswith("DESIGN_V04_HOME_ISOLATION.md")
    for p in scope(F) | scope(D)))

for name, commit, rel, lines, digest in [
    ("DOUBAO_VERIFIER", D, DPY, 147, "c406f0c94cf701c13db5e9a0325e5d600cf8be414dc773d493954bcc3e530c93"),
    ("DOUBAO_LINUX_ARCHIVE", D, DTX, 26, "9fc1abac8613421ac7914e0a0122a8203b95702ab896f172aa7b3e3b30d0a60f"),
    ("OLD_WINDOWS_ARCHIVE", W, OLDWIN, 82, "ec8efd7cadf3c4ba31dd6e7303d2cd5832d79a6351dccbd1738a41ebf9d20f1b"),
    ("WORKBUDDY_CHECKER", F, WBPY, 72, "a8fd62d2a12a785a46994a52d4983a2338c0c7c0824ac966341cc68415c35ae4"),
    ("WORKBUDDY_WINDOWS_OUTPUT", F, WBTX, 56, "1cc3a4952cddad873742bcea1390868fe9b2f101896039b26fa0dbeab842299b"),
]:
    check("HASH_" + name, len(text(commit, rel).splitlines()) == lines and sha(commit, rel) == digest)

wbout = text(F, WBTX)
replay = wbout.split("=== doubao replay verifier (Windows native) ===", 1)[1].split("=== workbuddy independent checker ===", 1)[0]
check("WINDOWS_REPLAY_24_OF_24", len([ln for ln in replay.splitlines() if ln.startswith("CHECK ") and ln.endswith("=PASS")]) == 24)
check("WINDOWS_REPLAY_NO_FAILED_CHECK", "=FAIL" not in replay and "SUMMARY=24/24 PASS · failures=0" in replay)
check("WINDOWS_BRANCH_USED", "CHECK WINDOWS_ARCHIVE_USED_WITHOUT_LINUX_REPLAY=PASS" in replay and "PLATFORM=Windows" in replay)
check("WINDOWS_REPLAY_RC0", "REPLAY_RC=0" in replay)
check("WORKBUDDY_INDEPENDENT_OUTPUT_COMPLETE", all(token in wbout for token in [
    "CHECK DOUBAO_PY: lines=147/147 sha_ok=True -> PASS",
    "CHECK DOUBAO_LINUX_TXT: lines=26/26 sha_ok=True -> PASS",
    "CHECK MY_WINDOWS_VERIFY: lines=82/82 sha_ok=True -> PASS",
    "CHECK ARCHIVES_BYTE_IDENTICAL: True", "CHECK DELIVERY_SCOPE_10: 10 files",
    "CHECK SCRIPT_NUMSTAT_4_4: ['4', '4']", "CHECK CHECKER_HASH: 4ffafa33... -> True",
    "CHECK CROSS_REVIEW_16_0: ['16', '0']", "CHECK TYPO_FIX_1_1: ['1', '1']",
    "WBUDDY_VERIFY_SUMMARY=ALL PASS", "VERIFY_RC=0"]))

wbpy = text(F, WBPY)
check("WORKBUDDY_CHECKER_FIXED_GIT_INPUTS", all(f'\"{c}\"' in wbpy for c in [D, W, G, A, N]) and not any(
    token in wbpy for token in ["read_text(", "read_bytes(", "Path(", "open("]))
check("EVIDENCE_GUARD_SCOPE_STILL_10", len(scope(G)) == 10)
check("EVIDENCE_SCRIPT_NUMSTAT_4_4", numstat(A, G, "results/evidence/2026-12-20-doubao-v04-checker-windows-fix-check.py") == ["4", "4"])
check("COUNT_CHECKER_HASH_LOCKED", sha(G, "results/evidence/2026-12-20-doubao-v04-count-fix-check.py") == "4ffafa339257641ab81f918aa07cb96774087446e47add501fcd5865855eb2f4")
check("PRIOR_CROSS_REVIEW_16_0", numstat(N, G, "results/2026-12-20-doubao-v04-checker-windows-fix.review.md") == ["16", "0"])
check("REFERENCE_FIX_1_1", numstat(N, G, "results/2026-12-20-doubao-home-isolation-design.review.md") == ["1", "1"])
check("REFERENCE_TARGET_EXISTS", text(G, "results/2026-12-20-workbuddy-home-isolation-design-review.review.md").startswith("**VERDICT: PASS** · 总分 38 / 40 · 评审：WorkBuddy（独立评审）"))

old_review = text(D, REVIEW)
new_review = text(F, REVIEW)
check("WORKBUDDY_REVIEW_APPEND_14_0", numstat(D, F, REVIEW) == ["14", "0"] and new_review.startswith(old_review))
last_section = new_review.rsplit("## 独立评审", 1)[-1]
check("WORKBUDDY_REVIEW_FORMAT_AND_FIVE_POINTS", all(token in last_section for token in [
    "评审人：第三方（WorkBuddy", "**VERDICT: PASS 40/40**", "1. **重放器 Windows 原生实跑",
    "2. **脚本逐行审无平台盲断言", "3. **五项交付声明独立复算全部属实", "4. **裁定复核**", "5. 任务头单块"]))
check("SELF_REVIEW_39_UNCHANGED", old_review.startswith("**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)"))
check("PREVIOUS_DONE_AND_NEW_TASK_ASSIGNED", "status: done" in text(F, PREVTASK)[:200] and
      "status: open" in text(F, NEWTASK)[:200] and "assignee: doubao" in text(F, NEWTASK)[:200])

if system == "Linux":
    linux_archive = blob(G, "results/evidence/2026-12-20-doubao-v04-evidence-guard-check.txt")
    check("LINUX_ONLY_ARCHIVES_BYTE_IDENTICAL", linux_archive == blob(W, OLDWIN))
else:
    print("SKIP LINUX_ONLY_ARCHIVES_BYTE_IDENTICAL · Windows branch does not replay Linux-only assertion")

print(f"SUMMARY={COUNT - len(FAILS)}/{COUNT} PASS · failures={len(FAILS)}")
print(f"PLATFORM={system} · fixed-blob cross-review · no system mutation")
sys.exit(1 if FAILS else 0)
