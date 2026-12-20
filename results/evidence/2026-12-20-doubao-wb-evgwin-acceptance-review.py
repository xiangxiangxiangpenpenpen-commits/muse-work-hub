#!/usr/bin/env python3
"""Cross-review WorkBuddy's 08:15 Windows acceptance from fixed Git objects."""
import ast
import hashlib
import platform
import subprocess
import sys

F = "3e62966"  # WorkBuddy 08:15 acceptance
D = "c0972e7"  # Doubao delivery under acceptance
P = "57767a7"  # Prior WorkBuddy acceptance
DPY = "results/evidence/2026-12-20-doubao-wb-evidence-guard-verify-round-windows-review.py"
DTX = "results/evidence/2026-12-20-doubao-wb-evidence-guard-verify-round-windows-review-linux.txt"
WBPY = "results/evidence/2026-12-20-workbuddy-wb-evidence-guard-verify-round-review-windows-verify.py"
WBTX = "results/evidence/2026-12-20-workbuddy-wb-evidence-guard-verify-round-review-windows-verify.txt"
NATIVE = "results/evidence/2026-12-20-workbuddy-wb-evidence-guard-verify-round-windows-review-windows-verify.txt"
REVIEW = "results/2026-12-20-doubao-wb-evidence-guard-verify-round-windows-review.review.md"
PRIOR_REVIEW = "results/2026-12-20-doubao-wb-evidence-guard-verify-round-review.review.md"
RESULT = "results/2026-12-20-doubao-wb-evidence-guard-verify-round-windows-review.result.md"
PREVTASK = "tasks/2026-12-20-doubao-wb-evidence-guard-verify-round-windows-review.md"
NEWTASK = "tasks/2026-12-20-doubao-wb-evgwin-acceptance-review.md"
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
expected_p = {PRIOR_REVIEW, WBPY, WBTX,
              "tasks/2026-12-20-doubao-wb-evidence-guard-verify-round-windows-review.md",
              "results/INDEX.md", "status.html"}
expected_f = {REVIEW, NATIVE, NEWTASK, "results/INDEX.md", "status.html"}
check("DOUBAO_SCOPE_EXACT_7", scope(D) == expected_d, str(len(scope(D))))
check("PRIOR_WORKBUDDY_SCOPE_EXACT_6", scope(P) == expected_p, str(len(scope(P))))
check("CURRENT_WORKBUDDY_SCOPE_EXACT_5", scope(F) == expected_f, str(len(scope(F))))
check("ALL_SCOPES_NO_PRODUCT_DESIGN_GATEWAY", not any(
    p.startswith(("us-env/", "agent-hub/", "design/")) for p in scope(D) | scope(P) | scope(F)))

for name, commit, rel, lines, digest in [
    ("DOUBAO_VERIFIER", D, DPY, 124, "8acdedf308674f08fa5c4a15658a6e21733238ed3dc1298e4147165db924ef8b"),
    ("DOUBAO_LINUX_OUTPUT", D, DTX, 24, "2d82a42c636329ef1fd1534ea33909f5ae0806bc9c8af7eda976b343c7b8f360"),
    ("PRIOR_WORKBUDDY_CHECKER", P, WBPY, 68, "f8f1576bbeed7f5ce208fa9d0d6f574742c74b56f9c1bc8302553e4581f701ad"),
    ("PRIOR_WORKBUDDY_OUTPUT", P, WBTX, 47, "8277f5482f6b7614e41cb69d2415e30b83f557d9fae0cda31c4cf5c1e47ec9cb"),
    ("NEW_WINDOWS_NATIVE_OUTPUT", F, NATIVE, 24, "81496e0af1235e135476f3f56993bea3ba3ab0babb4e8ea81301f034625b2398"),
]:
    check("HASH_" + name, len(text(commit, rel).splitlines()) == lines and sha(commit, rel) == digest)

native = text(F, NATIVE)
check("WINDOWS_NATIVE_22_PASS", len([ln for ln in native.splitlines() if ln.startswith("CHECK ") and "=PASS" in ln]) == 22)
check("WINDOWS_NATIVE_NO_FAIL_AND_SUMMARY", "=FAIL" not in native and "SUMMARY=22/22 PASS · failures=0" in native)
check("WINDOWS_NATIVE_PLATFORM", "PLATFORM=Windows" in native)

original = text(D, DPY)
tree = ast.parse(original)
name_calls = {n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
attr_calls = {n.func.attr for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
check("ORIGINAL_NO_WORKTREE_FILE_READS", not ({"open", "Path"} & name_calls) and
      not ({"read_text", "read_bytes"} & attr_calls))
check("ORIGINAL_FIXED_GIT_AND_LF", 'git("show", f"{commit}:{rel}")' in original and
      'replace(b"\\r\\n", b"\\n")' in original)
check("ORIGINAL_PLATFORM_FAIL_CLOSED", all(token in original for token in [
    'if system not in ("Linux", "Windows"):', "sys.exit(2)", "platform.system()"]))

old_review = text(D, REVIEW)
new_review = text(F, REVIEW)
check("WORKBUDDY_REVIEW_APPEND_11_0", numstat(D, F, REVIEW) == ["11", "0"] and new_review.startswith(old_review))
last = new_review.rsplit("## 独立评审", 1)[-1]
check("WORKBUDDY_REVIEW_FORMAT_AND_CLAIMS", all(token in last for token in [
    "评审人：第三方（WorkBuddy", "**VERDICT: PASS 40/40**", "1. **Windows 原生实跑由独立方补齐**",
    "2. **脚本逐行审无平台盲断言**", "3. **五项申报独立复算全部属实**", "4. 对 WorkBuddy 交付的 **PASS 40/40**"]))
check("SELF_REVIEW_39_UNCHANGED", old_review.startswith("**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)"))
check("PREVIOUS_TASK_DONE_NEW_TASK_OPEN", "status: done" in text(D, PREVTASK)[:250] and
      "status: open" in text(F, NEWTASK)[:250] and "assignee: doubao" in text(F, NEWTASK)[:250])

print(f"SUMMARY={COUNT - len(FAILS)}/{COUNT} PASS · failures={len(FAILS)}")
print(f"PLATFORM={system} · fixed-blob cross-review · native Windows evidence only · no system mutation")
sys.exit(1 if FAILS else 0)
