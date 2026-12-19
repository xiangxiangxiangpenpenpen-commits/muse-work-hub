#!/usr/bin/env python3
"""Cross-review WorkBuddy's 08:05 Windows acceptance, using fixed Git objects."""
import ast
import hashlib
import platform
import subprocess
import sys

F = "57767a7"  # WorkBuddy 08:05 acceptance
D = "014d732"  # Doubao delivery under acceptance
DPY = "results/evidence/2026-12-20-doubao-wb-evidence-guard-verify-round-review.py"
DTX = "results/evidence/2026-12-20-doubao-wb-evidence-guard-verify-round-review-linux.txt"
WBPY = "results/evidence/2026-12-20-workbuddy-wb-evidence-guard-verify-round-review-windows-verify.py"
WBTX = "results/evidence/2026-12-20-workbuddy-wb-evidence-guard-verify-round-review-windows-verify.txt"
REVIEW = "results/2026-12-20-doubao-wb-evidence-guard-verify-round-review.review.md"
RESULT = "results/2026-12-20-doubao-wb-evidence-guard-verify-round-review.result.md"
PREVTASK = "tasks/2026-12-20-doubao-wb-evidence-guard-verify-round-review.md"
NEWTASK = "tasks/2026-12-20-doubao-wb-evidence-guard-verify-round-windows-review.md"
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


def scope(commit):
    return set(git("diff-tree", "--no-commit-id", "--name-only", "-r", commit).decode().splitlines())


def numstat(left, right, rel):
    return git("diff", "--numstat", left, right, "--", rel).decode().split()[:2]


def check(name, condition, detail=""):
    global COUNT
    COUNT += 1
    ok = bool(condition)
    print(f"CHECK {name}={'PASS' if ok else 'FAIL'}" + (f" · {detail}" if detail else ""))
    if not ok:
        FAILS.append(name)


system = platform.system()
if system not in ("Linux", "Windows"):
    print(f"CHECK SUPPORTED_PLATFORM=FAIL · {system}")
    sys.exit(2)

expected_d = {RESULT, REVIEW, DPY, DTX, PREVTASK, "results/INDEX.md", "status.html"}
expected_f = {REVIEW, WBPY, WBTX, NEWTASK, "results/INDEX.md", "status.html"}
check("DOUBAO_DELIVERY_SCOPE_EXACT_7", scope(D) == expected_d, str(len(scope(D))))
check("WORKBUDDY_ACCEPTANCE_SCOPE_EXACT_6", scope(F) == expected_f, str(len(scope(F))))
check("NO_PRODUCT_DESIGN_OR_GATEWAY_CHANGES", not any(
    p.startswith(("us-env/", "agent-hub/", "design/")) for p in scope(D) | scope(F)))

for name, commit, rel, lines, digest in [
    ("DOUBAO_VERIFIER", D, DPY, 133, "1523e04285b9b19f79a1f1607793aaec0fd161790443e5d283103c631b083580"),
    ("DOUBAO_LINUX_OUTPUT", D, DTX, 27, "f0a59583bf5055de72aae95423ba82a38e02a21c553fa756b6ee6d25a1135a66"),
    ("WORKBUDDY_CHECKER", F, WBPY, 68, "f8f1576bbeed7f5ce208fa9d0d6f574742c74b56f9c1bc8302553e4581f701ad"),
    ("WORKBUDDY_WINDOWS_OUTPUT", F, WBTX, 47, "8277f5482f6b7614e41cb69d2415e30b83f557d9fae0cda31c4cf5c1e47ec9cb"),
]:
    check("HASH_" + name, len(text(commit, rel).splitlines()) == lines and sha(commit, rel) == digest)

wbout = text(F, WBTX)
replay = wbout.split("=== 1. doubao verifier Windows native rerun ===", 1)[1].split("=== 2.", 1)[0]
check("WINDOWS_REPLAY_24_PASS", len([ln for ln in replay.splitlines() if ln.startswith("CHECK ") and "=PASS" in ln]) == 24)
check("WINDOWS_REPLAY_ONE_LINUX_SKIP", replay.count("SKIP LINUX_ONLY_ARCHIVES_BYTE_IDENTICAL") == 1)
check("WINDOWS_REPLAY_NO_FAIL_AND_RC0", "=FAIL" not in replay and "SUMMARY=24/24 PASS · failures=0" in replay and
      "PLATFORM=Windows" in replay and "VERIFY_RC=0" in replay)
check("WORKBUDDY_HASH_RECHECK_2_OF_2", all(token in wbout for token in [
    f"{DPY}: lines=133/133 sha=1523e042... match=True",
    f"{DTX}: lines=27/27 sha=f0a59583... match=True"]))
check("WORKBUDDY_SCOPE_AND_TASK_OUTPUT", "014d732 paths=7" in wbout and
      "status_done='status: done' in head: True" in wbout and "second_frontmatter_block: False" in wbout)
check("WORKBUDDY_INDEPENDENT_SUMMARY_PASS", "WORKBUDDY_VERIFY_SUMMARY=ALL PASS" in wbout)

original = text(D, DPY)
original_tree = ast.parse(original)
name_calls = {n.func.id for n in ast.walk(original_tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
attr_calls = {n.func.attr for n in ast.walk(original_tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
check("ORIGINAL_VERIFIER_FIXED_GIT_BLOBS", all(token in original for token in [
    'git("show", f"{commit}:{rel}")', 'F = "f601a63"', 'D = "5b37540"', 'G = "6395df4"']) and
    not ({"open", "Path"} & name_calls) and not ({"read_text", "read_bytes"} & attr_calls))
check("ORIGINAL_VERIFIER_PLATFORM_FAIL_CLOSED", all(token in original for token in [
    'if system not in ("Linux", "Windows"):', "sys.exit(2)", 'if system == "Linux":',
    "SKIP LINUX_ONLY_ARCHIVES_BYTE_IDENTICAL"]))

prev_head = text(D, PREVTASK)[:300]
check("PREVIOUS_TASK_SINGLE_HEADER_DONE", prev_head.count("status:") == 1 and "status: done" in prev_head and
      prev_head.count("---") == 2)
check("COMPLETION_ATTRIBUTION_NOT_ACTIVE_WORK", "claimed_by: doubao" in prev_head and "status: done" in prev_head)
new_head = text(F, NEWTASK)[:300]
check("NEW_TASK_OPEN_AND_ASSIGNED", "status: open" in new_head and "assignee: doubao" in new_head)

old_review = text(D, REVIEW)
new_review = text(F, REVIEW)
check("WORKBUDDY_REVIEW_APPEND_13_0", numstat(D, F, REVIEW) == ["13", "0"] and new_review.startswith(old_review))
last = new_review.rsplit("## 独立评审", 1)[-1]
check("WORKBUDDY_REVIEW_FORMAT_AND_FOUR_POINTS", all(token in last for token in [
    "评审人：第三方（WorkBuddy", "**VERDICT: PASS 40/40**", "1. **Windows 原生实跑由独立方补齐**",
    "2. **脚本逐行审无平台盲断言**", "3. **五项申报独立复算全部属实**", "4. 观察项（不计扣）"]))
check("SELF_REVIEW_39_UNCHANGED", old_review.startswith("**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)"))
check("OBSERVATION_SCOPE_IS_ACCURATE", "连续两次运行均 **RC=0、输出逐字一致" in text(D, RESULT) and
      wbout.count("VERIFY_RC=0") == 1 and "观察项（不计扣）" in last)

print(f"SUMMARY={COUNT - len(FAILS)}/{COUNT} PASS · failures={len(FAILS)}")
print(f"PLATFORM={system} · fixed-blob cross-review · no native Windows claim · no system mutation")
sys.exit(1 if FAILS else 0)
