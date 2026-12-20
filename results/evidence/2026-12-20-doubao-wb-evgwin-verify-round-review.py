#!/usr/bin/env python3
"""Cross-review WorkBuddy 11:05 acceptance, including exact one-based diff line."""
import ast
import hashlib
import platform
import subprocess
import sys

W = "006e064"
D = "4aabbd2"
P = "83d3ce6"
BASE = "2026-12-20-doubao-wb-evgwin-acceptance-windows-verify-review"
EV = "results/evidence/"
DPY = EV + BASE + ".py"
DLINUX = EV + BASE + "-linux.txt"
WNATIVE = EV + "2026-12-20-workbuddy-wb-evgwin-acceptance-windows-verify-review-windows-verify.txt"
REVIEW = "results/" + BASE + ".review.md"
RESULT = "results/" + BASE + ".result.md"
OLDTASK = "tasks/" + BASE + ".md"
NEWTASK = "tasks/2026-12-20-doubao-wb-evgwin-verify-round-review.md"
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

expected_d = {RESULT, REVIEW, DPY, DLINUX, OLDTASK, "results/INDEX.md", "status.html"}
expected_w = {REVIEW, WNATIVE, NEWTASK, "results/INDEX.md", "status.html"}
check("DOUBAO_SCOPE_EXACT_7", scope(D) == expected_d, str(len(scope(D))))
check("WORKBUDDY_SCOPE_EXACT_5", scope(W) == expected_w, str(len(scope(W))))
check("SCOPES_NO_PRODUCT_DESIGN_GATEWAY", not any(
    p.startswith(("us-env/", "agent-hub/", "design/")) for p in scope(D) | scope(P) | scope(W)))

for name, commit, rel, lines, digest in [
    ("DOUBAO_VERIFIER", D, DPY, 142, "7378b7e4d54e14fecaca51652001e47248b0c1a0f281bd4a314e684e190f7894"),
    ("DOUBAO_LINUX", D, DLINUX, 30, "0e6d25bc6ba1e172271cfa07d65643733af9597633a46694ca553910a99bb356"),
    ("WINDOWS_NATIVE", W, WNATIVE, 30, "ddc9c4aec00d1adfb73162c571cec8f6f0254ed65687d0f9be1313f3b8ea5b31"),
]:
    check("HASH_" + name, len(text(commit, rel).splitlines()) == lines and sha(commit, rel) == digest)

native = text(W, WNATIVE)
linux = text(D, DLINUX)
check("WINDOWS_VERIFY_28_PASS", len([ln for ln in native.splitlines() if ln.startswith("CHECK ") and "=PASS" in ln]) == 28)
check("WINDOWS_VERIFY_CLEAN", "=FAIL" not in native and "SUMMARY=28/28 PASS · failures=0" in native and
      "PLATFORM=Windows" in native)
nl = native.splitlines()
ll = linux.splitlines()
diffs = [i for i, pair in enumerate(zip(nl, ll)) if pair[0] != pair[1]]
check("ACTUAL_DIFF_IS_ONE_BASED_LINE_30", len(nl) == len(ll) == 30 and diffs == [29] and
      nl[29] == ll[29].replace("PLATFORM=Linux", "PLATFORM=Windows"), "index=29 line=30")
check("ALL_28_CHECK_LINES_IDENTICAL", nl[:28] == ll[:28] and nl[28] == ll[28] and
      all(x.startswith("CHECK ") for x in nl[:28]))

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
check("WORKBUDDY_REVIEW_APPEND_11_0", numstat == ["11", "0"] and new_review.startswith(old_review))
last = new_review.rsplit("## 独立评审", 1)[-1]
check("WORKBUDDY_REVIEW_FORMAT_AND_SUBSTANCE", all(token in last for token in [
    "评审人：第三方（WorkBuddy", "**VERDICT: PASS 40/40**", "1. 两份新交付 LF SHA-256 复算 **2/2 逐字一致**",
    "2. **Windows 原生实跑其 142 行核验器：RC=0、28/28 CHECK 全 PASS、failures=0**",
    "3. 四项声明", "4. 交付恰 7 路径"]))
check("DECLARED_LINE_29_OFF_BY_ONE_CONFIRMED", "第 29 行平台横幅 1 行差异" in last and diffs == [29],
      "text says line 29; actual one-based line 30")
check("SELF_REVIEW_39_UNCHANGED", old_review.startswith("**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)"))
old_head = text(W, OLDTASK)[:250]
new_head = text(W, NEWTASK)[:500]
check("TASK_DONE_SINGLE_FRONT_MATTER", "status: done" in old_head and "claimed_by: doubao" in old_head and
      "status: open" in new_head and "assignee: doubao" in new_head and
      text(W, NEWTASK).startswith("---\n") and text(W, NEWTASK).count("\n---\n") == 1)
check("RESULT_HASH_DECLARATIONS", all(token in text(D, RESULT) for token in ["7378b7e4", "0e6d25bc"]))
guide = text(W, "docs/PLATFORM_GUIDE.md")
check("PLATFORM_GUIDE_LF_AND_NEWLINE_RULES", "LF 归一化内容" in guide and "测试断言禁止依赖平台隐式换行翻译" in guide)

print(f"SUMMARY={COUNT - len(FAILS)}/{COUNT} PASS · failures={len(FAILS)}")
print(f"PLATFORM={system} · fixed-blob cross-review · native Windows evidence only · no system mutation")
sys.exit(1 if FAILS else 0)
