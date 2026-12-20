#!/usr/bin/env python3
"""Cross-review WorkBuddy 09:05 Windows acceptance using fixed Git blobs only."""
import ast
import hashlib
import platform
import subprocess
import sys

W = "7f77591"  # WorkBuddy 09:05 Windows native acceptance
D = "dbe3292"  # Doubao delivery under review
BASE = "2026-12-20-doubao-wb-evgwin-acceptance-review"
EV = "results/evidence/"
DPY = EV + BASE + ".py"
DLINUX = EV + BASE + "-linux.txt"
DRPY = EV + BASE + "-regressions.py"
DRTXT = EV + BASE + "-regressions.txt"
WNATIVE = EV + "2026-12-20-workbuddy-wb-evgwin-acceptance-review-windows-verify.txt"
WREG = EV + "2026-12-20-workbuddy-wb-evgwin-acceptance-review-windows-regressions.txt"
REVIEW = "results/" + BASE + ".review.md"
RESULT = "results/" + BASE + ".result.md"
OLDTASK = "tasks/" + BASE + ".md"
NEWTASK = "tasks/2026-12-20-doubao-wb-evgwin-acceptance-windows-review.md"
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

expected_d = {RESULT, REVIEW, DPY, DLINUX, DRPY, DRTXT, OLDTASK, "results/INDEX.md", "status.html"}
expected_w = {REVIEW, WNATIVE, WREG, NEWTASK, "results/INDEX.md", "status.html"}
check("DOUBAO_SCOPE_EXACT_9", scope(D) == expected_d, str(len(scope(D))))
check("WORKBUDDY_SCOPE_EXACT_6", scope(W) == expected_w, str(len(scope(W))))
check("SCOPES_NO_PRODUCT_DESIGN_GATEWAY", not any(
    p.startswith(("us-env/", "agent-hub/", "design/")) for p in scope(D) | scope(W)))
check("PRODUCT_UNCHANGED_BETWEEN_REVIEWS", git("diff", "--name-only", D, W, "--", "us-env") == b"")

for name, commit, rel, lines, digest in [
    ("DOUBAO_VERIFIER", D, DPY, 117, "dcc84843ca7956589394272b28beffe68cf629420d179a9ca0be9a5147c51df1"),
    ("DOUBAO_LINUX_OUTPUT", D, DLINUX, 21, "8a1d3105edbe9f8957b9e4074a1e2feecf090f20e93aba54877c2d20a0837505"),
    ("DOUBAO_REGRESSION_RUNNER", D, DRPY, 55, "43166da3fa8cc10a72a455c2212bafcbe8ee9c92037b204d6fe9a73cc6830ef5"),
    ("DOUBAO_REGRESSION_OUTPUT", D, DRTXT, 60, "945c5a6402dbbe101968cb5b4ef51c96c0f71ae133fc63ce2228cb2ed67e6eb1"),
    ("WINDOWS_NATIVE_VERIFY", W, WNATIVE, 21, "b389d7a5bc656281f9e06de7f3d7a3e75d59ae7b09d9d7784084a7fa68677925"),
    ("WINDOWS_NATIVE_REGRESSIONS", W, WREG, 60, "98909809564a7eeae7e84fd02c22a3aa3dbc4d248352f3b8dde499ef29f4c24f"),
]:
    check("HASH_" + name, len(text(commit, rel).splitlines()) == lines and sha(commit, rel) == digest)

native = text(W, WNATIVE)
check("WINDOWS_VERIFY_19_PASS", len([ln for ln in native.splitlines() if ln.startswith("CHECK ") and "=PASS" in ln]) == 19)
check("WINDOWS_VERIFY_RC_DECLARED_AND_CLEAN", "=FAIL" not in native and
      "SUMMARY=19/19 PASS · failures=0" in native and "PLATFORM=Windows" in native)
reg = text(W, WREG)
for name, token in [
    ("APPLY", "CASE=apply\nCOMMAND=python -m us_env.apply --selftest"),
    ("DNS", "CASE=dns\nCOMMAND=python -m us_env.dns --selftest"),
    ("REALCHECK", "CASE=realcheck\nCOMMAND=python tools/real_machine_check.py --selftest"),
    ("VERIFY", "CASE=verify_v01\nCOMMAND=python tools/verify_v01.py"),
]:
    check("WINDOWS_CASE_" + name, token in reg)
check("WINDOWS_REGRESSION_COUNTS", all(token in reg for token in [
    "自测通过 9/9", "dry-run 自测通过 5/5", "PASS 7 / SKIP 1 / FAIL 0",
    "REGRESSION_SUMMARY PASS 4/4 FAIL 0", "result=PASS"]))
check("WINDOWS_REGRESSION_NO_FAILURE", "result=FAIL" not in reg and "FAILED_CASES=" not in reg and
      "OFFLINE_BOUNDARY=USENV_DRY_RUN=1 USENV_PROBE_LIVE=0" in reg)

original = text(D, DPY)
tree = ast.parse(original)
name_calls = {n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
attr_calls = {n.func.attr for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
check("VERIFIER_NO_WORKTREE_FILE_READS", not ({"open", "Path"} & name_calls) and
      not ({"read_text", "read_bytes"} & attr_calls))
check("VERIFIER_FIXED_GIT_AND_LF", 'git("show", f"{commit}:{rel}")' in original and
      'replace(b"\\r\\n", b"\\n")' in original)
check("VERIFIER_PLATFORM_FAIL_CLOSED", all(token in original for token in [
    'if system not in ("Linux", "Windows"):', "sys.exit(2)", "platform.system()"]))
runner = text(D, DRPY)
check("REGRESSION_VERIFY_ONLY_LOCKS_FAIL_ZERO", '("verify_v01", ["tools/verify_v01.py"], "FAIL 0")' in runner and
      '"PASS 8' not in runner and '"SKIP 0' not in runner)
check("REGRESSION_FORCED_OFFLINE", all(token in runner for token in [
    '"USENV_DRY_RUN": "1"', '"USENV_PROBE_LIVE": "0"', "proc.returncode == 0 and expected in output"]))

old_review = text(D, REVIEW)
new_review = text(W, REVIEW)
numstat = git("diff", "--numstat", D, W, "--", REVIEW).decode().split()[:2]
check("WORKBUDDY_REVIEW_APPEND_11_0", numstat == ["11", "0"] and new_review.startswith(old_review))
last = new_review.rsplit("## 独立评审", 1)[-1]
check("WORKBUDDY_REVIEW_FORMAT_AND_FOUR_CLAIMS", all(token in last for token in [
    "评审人：第三方（WorkBuddy", "**VERDICT: PASS 40/40**", "1. **四项 LF SHA-256 复算 4/4 逐字一致**",
    "2. **脚本逐行审无平台盲断言**", "3. **Windows 原生实跑由独立方补齐**", "4. **范围与裁定复核**",
    "RC=0、19/19", "RC=0、4/4 PASS"]))
check("SELF_REVIEW_39_UNCHANGED", old_review.startswith("**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)"))
check("TASK_STATES_AND_RESULT_HASH_DECLARATIONS", "status: done" in text(W, OLDTASK)[:250] and
      "status: open" in text(W, NEWTASK)[:250] and "assignee: doubao" in text(W, NEWTASK)[:250] and
      all(token in text(D, RESULT) for token in ["dcc84843", "8a1d3105", "43166da3", "945c5a64"]))

print(f"SUMMARY={COUNT - len(FAILS)}/{COUNT} PASS · failures={len(FAILS)}")
print(f"PLATFORM={system} · fixed-blob cross-review · native Windows evidence only · no system mutation")
sys.exit(1 if FAILS else 0)
