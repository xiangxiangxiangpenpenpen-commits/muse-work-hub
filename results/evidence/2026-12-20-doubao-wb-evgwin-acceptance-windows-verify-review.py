#!/usr/bin/env python3
"""Cross-review WorkBuddy 10:05 Windows acceptance from fixed Git objects."""
import ast
import hashlib
import platform
import subprocess
import sys

W = "83d3ce6"  # WorkBuddy 10:05 acceptance
D = "f80fb3c"  # Doubao delivery under acceptance
P = "7f77591"  # Prior WorkBuddy Windows native review
B = "dbe3292"  # Earlier Doubao delivery
EV = "results/evidence/"
CUR = "2026-12-20-doubao-wb-evgwin-acceptance-windows-review"
PREV = "2026-12-20-doubao-wb-evgwin-acceptance-review"
DPY = EV + CUR + ".py"
DLINUX = EV + CUR + "-linux.txt"
DREG = EV + CUR + "-regressions.txt"
BPY = EV + PREV + ".py"
BLINUX = EV + PREV + "-linux.txt"
BRPY = EV + PREV + "-regressions.py"
BRTXT = EV + PREV + "-regressions.txt"
PWIN = EV + "2026-12-20-workbuddy-wb-evgwin-acceptance-review-windows-verify.txt"
PREG = EV + "2026-12-20-workbuddy-wb-evgwin-acceptance-review-windows-regressions.txt"
WNATIVE = EV + "2026-12-20-workbuddy-wb-evgwin-acceptance-windows-review-windows-verify.txt"
REVIEW = "results/" + CUR + ".review.md"
RESULT = "results/" + CUR + ".result.md"
OLDTASK = "tasks/" + CUR + ".md"
NEWTASK = "tasks/2026-12-20-doubao-wb-evgwin-acceptance-windows-verify-review.md"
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

expected_d = {RESULT, REVIEW, DPY, DLINUX, DREG, OLDTASK, "results/INDEX.md", "status.html"}
expected_w = {REVIEW, WNATIVE, NEWTASK, "results/INDEX.md", "status.html"}
check("DOUBAO_SCOPE_EXACT_8", scope(D) == expected_d, str(len(scope(D))))
check("PRIOR_DOUBAO_SCOPE_EXACT_9", len(scope(B)) == 9, str(len(scope(B))))
check("PRIOR_WORKBUDDY_SCOPE_EXACT_6", len(scope(P)) == 6, str(len(scope(P))))
check("CURRENT_WORKBUDDY_SCOPE_EXACT_5", scope(W) == expected_w, str(len(scope(W))))
check("ALL_SCOPES_NO_PRODUCT_DESIGN_GATEWAY", not any(
    p.startswith(("us-env/", "agent-hub/", "design/")) for p in scope(D) | scope(B) | scope(P) | scope(W)))

for name, commit, rel, lines, digest in [
    ("BASE_VERIFIER", B, BPY, 117, "dcc84843ca7956589394272b28beffe68cf629420d179a9ca0be9a5147c51df1"),
    ("BASE_LINUX", B, BLINUX, 21, "8a1d3105edbe9f8957b9e4074a1e2feecf090f20e93aba54877c2d20a0837505"),
    ("BASE_REGRESSION_RUNNER", B, BRPY, 55, "43166da3fa8cc10a72a455c2212bafcbe8ee9c92037b204d6fe9a73cc6830ef5"),
    ("BASE_REGRESSION_OUTPUT", B, BRTXT, 60, "945c5a6402dbbe101968cb5b4ef51c96c0f71ae133fc63ce2228cb2ed67e6eb1"),
    ("DOUBAO_VERIFIER", D, DPY, 133, "de886f0ac85f3a752002566f377b14bad9c1f7dce6ecfefaa9152b53a4cd7265"),
    ("DOUBAO_LINUX", D, DLINUX, 29, "744d389b6529faf4c9a3ae0e7bcde83bdc8a5d25303f9f629fc0e82c065b6413"),
    ("DOUBAO_REGRESSION", D, DREG, 60, "945c5a6402dbbe101968cb5b4ef51c96c0f71ae133fc63ce2228cb2ed67e6eb1"),
    ("PRIOR_WINDOWS_VERIFY", P, PWIN, 21, "b389d7a5bc656281f9e06de7f3d7a3e75d59ae7b09d9d7784084a7fa68677925"),
    ("PRIOR_WINDOWS_REGRESSIONS", P, PREG, 60, "98909809564a7eeae7e84fd02c22a3aa3dbc4d248352f3b8dde499ef29f4c24f"),
    ("NEW_WINDOWS_VERIFY", W, WNATIVE, 29, "0d43449aa001f2291bc6b284c57806eec9c44f677c5b9d7140328926e1d54baa"),
]:
    check("HASH_" + name, len(text(commit, rel).splitlines()) == lines and sha(commit, rel) == digest)

native = text(W, WNATIVE)
linux = text(D, DLINUX)
check("WINDOWS_VERIFY_27_PASS", len([ln for ln in native.splitlines() if ln.startswith("CHECK ") and "=PASS" in ln]) == 27)
check("WINDOWS_VERIFY_CLEAN", "=FAIL" not in native and "SUMMARY=27/27 PASS · failures=0" in native and
      "PLATFORM=Windows" in native)
nl = native.splitlines()
ll = linux.splitlines()
diffs = [i for i, pair in enumerate(zip(nl, ll)) if pair[0] != pair[1]]
check("WINDOWS_LINUX_ONLY_PLATFORM_LINE_DIFF", len(nl) == len(ll) == 29 and diffs == [28] and
      nl[28] == ll[28].replace("PLATFORM=Linux", "PLATFORM=Windows"))
reg = text(P, PREG)
check("WINDOWS_REGRESSION_ALL_CASES", all(token in reg for token in [
    "CASE=apply", "CASE=dns", "CASE=realcheck", "CASE=verify_v01", "自测通过 9/9",
    "dry-run 自测通过 5/5", "PASS 7 / SKIP 1 / FAIL 0", "REGRESSION_SUMMARY PASS 4/4 FAIL 0"]))
check("WINDOWS_REGRESSION_NO_FAILURE", "result=FAIL" not in reg and "FAILED_CASES=" not in reg and
      reg.count("rc=0 result=PASS") == 4)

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
new_review = text(W, REVIEW)
numstat = git("diff", "--numstat", D, W, "--", REVIEW).decode().split()[:2]
check("WORKBUDDY_REVIEW_APPEND_13_0", numstat == ["13", "0"] and new_review.startswith(old_review))
last = new_review.rsplit("## 独立评审", 1)[-1]
check("WORKBUDDY_REVIEW_FORMAT_AND_CLAIMS", all(token in last for token in [
    "评审人：第三方（WorkBuddy", "**VERDICT: PASS 40/40**", "1. **哈希复算 9/9 逐字一致**",
    "2. **Windows 原生实跑其 133 行核验器：RC=0、27/27 CHECK 全 PASS、failures=0**",
    "3. **四套回归 Windows 原生复跑全 RC=0**", "4. 范围干净"]))
check("SELF_REVIEW_39_UNCHANGED", old_review.startswith("**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)"))
new_task = text(W, NEWTASK)
check("TASK_HEAD_SINGLE_BLOCK_AND_STATES", "status: done" in text(W, OLDTASK)[:250] and
      "status: open" in new_task[:250] and "assignee: doubao" in new_task[:250] and
      new_task.startswith("---\n") and new_task.count("\n---\n") == 1)
check("RESULT_HASH_DECLARATIONS", all(token in text(D, RESULT) for token in [
    "de886f0a", "744d389b", "945c5a64", "b389d7a5", "98909809"]))

print(f"SUMMARY={COUNT - len(FAILS)}/{COUNT} PASS · failures={len(FAILS)}")
print(f"PLATFORM={system} · fixed-blob cross-review · native Windows evidence only · no system mutation")
sys.exit(1 if FAILS else 0)
