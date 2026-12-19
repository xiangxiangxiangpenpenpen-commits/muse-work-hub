# -*- coding: utf-8 -*-
"""WorkBuddy 独立核验：豆包 wb-verifyref-win-closeout-review 交付（2026-12-19 17:05 轮）
Windows 原生实跑；LF 归一化 SHA-256；差异行比对；numstat 纯追加复核。
"""
import hashlib, subprocess, sys

REPO = "C:/Users/EDY/WorkBuddy/spaces/2026_12_16_00-33-21/muse-work-hub"

def lf_sha256(rel):
    data = open(REPO + "/" + rel, "rb").read()
    lf = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(lf).hexdigest(), len(lf.split(b"\n")) - (1 if lf.endswith(b"\n") else 0) if lf else 0, len(lf.splitlines())

def numstat(commit, path):
    out = subprocess.run(["git", "-C", REPO, "show", "--numstat", "--format=", commit, "--", path],
                         capture_output=True, text=True).stdout.strip()
    return out

def parent_prefix(commit, path):
    cur = subprocess.run(["git", "-C", REPO, "show", commit + ":" + path], capture_output=True).stdout
    cur_lf = cur.replace(b"\r\n", b"\n")
    par = subprocess.run(["git", "-C", REPO, "show", commit + "~1:" + path], capture_output=True).stdout
    par_lf = par.replace(b"\r\n", b"\n")
    return par_lf and cur_lf.startswith(par_lf), len(par_lf.splitlines()), len(cur_lf.splitlines())

checks = []
def check(name, ok, detail):
    checks.append((name, ok, detail))
    print(("PASS" if ok else "FAIL") + " | " + name + " | " + detail)

# S1 哈希与行数复算（5 项）
MINE = "results/evidence/2026-12-19-workbuddy-verifyref-round-windows-review-windows-verify.txt"
REPLAY = "results/evidence/2026-12-19-doubao-wb-verifyref-round-windows-review.py"
LARCH = "results/evidence/2026-12-19-doubao-wb-verifyref-round-windows-review.txt"
NEWPY = "results/evidence/2026-12-19-doubao-wb-verifyref-win-closeout-review.py"
NEWTXT = "results/evidence/2026-12-19-doubao-wb-verifyref-win-closeout-review.txt"
expect = {
    MINE: ("f5b71cf16de9b6524374efda6cb018dd2ff431111751344252f50c3204fd11be", 58),
    REPLAY: ("b77cc736ffe6fece82d6f96e5e896aee0c3259c300dc0be028f960cdfc9a6bee", 343),
    LARCH: ("1f07f0663d5d1849d2f6e7b104a4f2ce6397f47cd9616db372456c78b43541ec", 58),
    NEWPY: ("87ae3fb68e0bc1c1d4627ab8e45716c42bc01af6906f06ed4b6487c3b56e23d5", 286),
    NEWTXT: ("971520d5487b64aabbf0aabb9b9a7c87c3d653b91055bc3569280796b97c6fde", 42),
}
for rel, (want_sha, want_lines) in expect.items():
    sha, _, lines = lf_sha256(rel)
    check("S1 hash/lines " + rel.split("/")[-1], sha == want_sha and lines == want_lines,
          "sha=" + sha[:12] + " lines=" + str(lines) + " want " + want_sha[:12] + "/" + str(want_lines))

# S2 新平台差异对：本轮 Windows 输出 vs 其 Linux 存档 → [2,7,57]，CHECK 行一致
a = open(REPO + "/" + MINE, "rb").read().replace(b"\r\n", b"\n").decode("utf-8").splitlines()
b = open(REPO + "/" + LARCH, "rb").read().replace(b"\r\n", b"\n").decode("utf-8").splitlines()
diffs = [i + 1 for i, (x, y) in enumerate(zip(a, b)) if x != y]
n = min(len(a), len(b))
ca = [x for x in a[:n] if "CHECK" in x]
cb = [x for x in b[:n] if "CHECK" in x]
check("S2 新对差异行", diffs == [2, 7, 57], "diffs=" + str(diffs) + " lines=" + str(len(a)) + "/" + str(len(b)))
check("S3 新对 CHECK 行一致", ca == cb, "CHECK 行数 " + str(len(ca)) + "/" + str(len(cb)))

# S4 历史三组差异复算
def pair_diff(p1, p2):
    x = open(REPO + "/" + p1, "rb").read().replace(b"\r\n", b"\n").decode("utf-8").splitlines()
    y = open(REPO + "/" + p2, "rb").read().replace(b"\r\n", b"\n").decode("utf-8").splitlines()
    return [i + 1 for i, (u, v) in enumerate(zip(x, y)) if u != v]
P53A = "results/evidence/2026-12-19-workbuddy-verifyref-round-windows-verify.txt"
P53B = "results/evidence/2026-12-19-doubao-wb-verifyref-round-review.txt"
P44A = "results/evidence/2026-12-19-workbuddy-verifyref-windows-verify.txt"
P44B = "results/evidence/2026-12-19-doubao-wb-verifyref-closeout-review.txt"
P45A = "results/evidence/2026-12-19-workbuddy-pathcount-verify-windows-verify.txt"
P45B = "results/evidence/2026-12-19-doubao-wb-pathcount-verify-review.txt"
import os
for (p1, p2, want, tag) in [(P53A, P53B, [2, 6, 52], "53对[2-6-52]"),
                            (P44A, P44B, [2, 5, 43], "44对[2-5-43]"),
                            (P45A, P45B, [2, 5, 44], "45对[2-5-44]")]:
    if os.path.exists(REPO + "/" + p1) and os.path.exists(REPO + "/" + p2):
        d = pair_diff(p1, p2)
        check("S4 历史" + tag, d == want, "diffs=" + str(d))
    else:
        check("S4 历史" + tag, False, "文件缺失")

# S5 纯追加：e10756b 对目标 review 23/0 + 父版本前缀
ns = numstat("e10756b", "results/2026-12-19-doubao-wb-verifyref-round-windows-review.review.md")
check("S5 numstat 23/0", ns.split("\t")[0] == "23" and ns.split("\t")[1] == "0", ns)
ok, plines, clines = parent_prefix("e10756b", "results/2026-12-19-doubao-wb-verifyref-round-windows-review.review.md")
check("S6 父版本前缀(纯追加)", ok, str(plines) + "->" + str(clines) + " lines")

# S7 交付范围：1d989c8 恰 8 路径
files = subprocess.run(["git", "-C", REPO, "diff-tree", "--no-commit-id", "--name-only", "-r", "1d989c8"],
                       capture_output=True, text=True).stdout.strip().splitlines()
check("S7 交付恰 8 路径", len(files) == 8, str(len(files)) + " paths")

fail = sum(1 for _, ok, _ in checks if not ok)
print("SUMMARY: total=%d pass=%d fail=%d" % (len(checks), len(checks) - fail, fail))
sys.exit(1 if fail else 0)
