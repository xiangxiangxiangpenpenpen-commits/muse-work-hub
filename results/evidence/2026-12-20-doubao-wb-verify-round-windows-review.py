#!/usr/bin/env python3
"""Cross-review WorkBuddy 12:05 acceptance and verify exact object-count wording."""
import ast
import hashlib
import platform
import subprocess
import sys

W = "5b3bbe7"
D = "f202e91"
P = "006e064"
B = "4aabbd2"
CUR = "2026-12-20-doubao-wb-evgwin-verify-round-review"
PREV = "2026-12-20-doubao-wb-evgwin-acceptance-windows-verify-review"
EV = "results/evidence/"
DPY = EV + CUR + ".py"
DLINUX = EV + CUR + "-linux.txt"
WNATIVE = EV + "2026-12-20-workbuddy-wb-evgwin-verify-round-review-windows-verify.txt"
BPY = EV + PREV + ".py"
BLINUX = EV + PREV + "-linux.txt"
BNATIVE = EV + "2026-12-20-workbuddy-wb-evgwin-acceptance-windows-verify-review-windows-verify.txt"
REVIEW = "results/" + CUR + ".review.md"
CORRECTED = "results/" + PREV + ".review.md"
RESULT = "results/" + CUR + ".result.md"
OLDTASK = "tasks/" + CUR + ".md"
NEWTASK = "tasks/2026-12-20-doubao-wb-verify-round-windows-review.md"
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

expected_d = {RESULT, REVIEW, DPY, DLINUX, OLDTASK, "results/INDEX.md", "status.html"}
expected_w = {REVIEW, CORRECTED, WNATIVE, NEWTASK, "results/INDEX.md", "status.html"}
check("DOUBAO_SCOPE_EXACT_7", scope(D) == expected_d, str(len(scope(D))))
check("WORKBUDDY_SCOPE_EXACT_6", scope(W) == expected_w, str(len(scope(W))))
check("SCOPES_NO_PRODUCT_DESIGN_GATEWAY", not any(
    p.startswith(("us-env/", "agent-hub/", "design/")) for p in scope(D) | scope(P) | scope(W)))

for name, commit, rel, lines, digest in [
    ("DOUBAO_VERIFIER", D, DPY, 124, "9893b080adfdae6ad1a30bda815bf8e6c41c53bcb6fa939f831ada1a1ee73c9c"),
    ("DOUBAO_LINUX", D, DLINUX, 22, "6cc17d6a1472aa2afacb0a17b72a71d9828fa18515f53aaf4da924d6495bf5ec"),
    ("PRIOR_VERIFIER", B, BPY, 142, "7378b7e4d54e14fecaca51652001e47248b0c1a0f281bd4a314e684e190f7894"),
    ("PRIOR_LINUX", B, BLINUX, 30, "0e6d25bc6ba1e172271cfa07d65643733af9597633a46694ca553910a99bb356"),
    ("PRIOR_WINDOWS", P, BNATIVE, 30, "ddc9c4aec00d1adfb73162c571cec8f6f0254ed65687d0f9be1313f3b8ea5b31"),
    ("NEW_WINDOWS", W, WNATIVE, 22, "e1058913e08660be5b4938207e6af031302b59db7cdd9c2e745f72363830eb3d"),
]:
    check("HASH_" + name, len(text(commit, rel).splitlines()) == lines and sha(commit, rel) == digest)

native = text(W, WNATIVE)
linux = text(D, DLINUX)
check("WINDOWS_VERIFY_20_PASS", len([ln for ln in native.splitlines() if ln.startswith("CHECK ") and "=PASS" in ln]) == 20)
check("WINDOWS_VERIFY_CLEAN", "=FAIL" not in native and "SUMMARY=20/20 PASS · failures=0" in native and
      "PLATFORM=Windows" in native)
nl = native.splitlines()
ll = linux.splitlines()
diffs = [i for i, pair in enumerate(zip(nl, ll)) if pair[0] != pair[1]]
check("NEW_DIFF_ONE_BASED_LINE_22", len(nl) == len(ll) == 22 and diffs == [21] and
      nl[21] == ll[21].replace("PLATFORM=Linux", "PLATFORM=Windows"))
check("NEW_20_CHECK_AND_SUMMARY_IDENTICAL", nl[:21] == ll[:21])

old_native = text(P, BNATIVE).splitlines()
old_linux = text(B, BLINUX).splitlines()
old_diffs = [i for i, pair in enumerate(zip(old_native, old_linux)) if pair[0] != pair[1]]
check("PRIOR_OFF_BY_ONE_DECISIVELY_REPRODUCED", len(old_native) == len(old_linux) == 30 and
      old_diffs == [29] and old_native[:29] == old_linux[:29], "index=29 line=30")
check("PRIOR_OFF_BY_ONE_CHECKS_PRESENT", "CHECK ACTUAL_DIFF_IS_ONE_BASED_LINE_30=PASS" in native and
      "CHECK DECLARED_LINE_29_OFF_BY_ONE_CONFIRMED=PASS" in native)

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
check("WORKBUDDY_REVIEW_APPEND_12_0", numstat(D, W, REVIEW) == ["12", "0"] and new_review.startswith(old_review))
last = new_review.rsplit("## 独立评审", 1)[-1]
check("WORKBUDDY_REVIEW_FORMAT_AND_FIVE_CLAIMS", all(token in last for token in [
    "评审人：第三方（WorkBuddy", "**VERDICT: PASS 40/40**", "1. 两份新交付 LF SHA-256 复算 **2/2 逐字一致**",
    "2. **Windows 原生实跑其 124 行核验器：RC=0、20/20 CHECK 全 PASS、failures=0**",
    "3. **指控决定性复现**", "4. 四项声明", "5. 交付恰 7 路径"]))
count_claim = last.split("被评审四对象哈希", 1)[1].splitlines()[0]
check("OBJECT_COUNT_WORDING_MISMATCH_CONFIRMED", all(token in count_claim for token in [
    "7378b7e4", "0e6d25bc", "ddc9c4ae"]) and "9893b080" not in count_claim and "6cc17d6a" not in count_claim,
      "says four; lists three prior objects")

old_corrected = text(P, CORRECTED)
new_corrected = text(W, CORRECTED)
note = new_corrected.rsplit("### 更正注记", 1)[-1]
check("CORRECTION_NOTE_APPEND_4_0", numstat(P, W, CORRECTED) == ["4", "0"] and new_corrected.startswith(old_corrected))
check("CORRECTION_NOTE_FAITHFUL", all(token in note for token in [
    "0 基索引 29 = **第 30 行（1 基）**", "扣 1 无冤", "PASS 39/40", "不倒改上方原文与 VERDICT"]))
check("SELF_REVIEW_39_UNCHANGED", old_review.startswith("**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)"))
old_head = text(W, OLDTASK)[:250]
new_task = text(W, NEWTASK)
check("TASK_DONE_SINGLE_FRONT_MATTER", "status: done" in old_head and "claimed_by: doubao" in old_head and
      "status: open" in new_task[:250] and "assignee: doubao" in new_task[:250] and
      new_task.startswith("---\n") and new_task.count("\n---\n") == 1)
check("RESULT_HASH_DECLARATIONS", all(token in text(D, RESULT) for token in ["9893b080", "6cc17d6a"]))
guide = text(W, "docs/PLATFORM_GUIDE.md")
check("PLATFORM_GUIDE_LF_AND_NEWLINE_RULES", "LF 归一化内容" in guide and "测试断言禁止依赖平台隐式换行翻译" in guide)

print(f"SUMMARY={COUNT - len(FAILS)}/{COUNT} PASS · failures={len(FAILS)}")
print(f"PLATFORM={system} · fixed-blob cross-review · native Windows evidence only · no system mutation")
sys.exit(1 if FAILS else 0)
