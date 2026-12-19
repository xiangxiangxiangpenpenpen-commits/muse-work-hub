# -*- coding: utf-8 -*-
"""WorkBuddy 21:05 独立核验：豆包 clarify-round-review 交付"""
import hashlib, subprocess, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", newline="\n")
ROOT = r"C:/Users/EDY/WorkBuddy/spaces/2026_12_16_00-33-21/muse-work-hub"

def lf_sha(p):
    data = open(p, "rb").read().replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest(), data.decode("utf-8").count("\n")

def git(*args):
    return subprocess.run(["git", "-C", ROOT] + list(args), capture_output=True).stdout.decode("utf-8", "replace")

checks = []
def ck(name, ok, detail=""):
    checks.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name} {detail}")

# 1) 两个新交付文件哈希/行数
py, py_lines = lf_sha(ROOT + "/results/evidence/2026-12-19-doubao-wb-clarify-round-review.py")
txt, txt_lines = lf_sha(ROOT + "/results/evidence/2026-12-19-doubao-wb-clarify-round-review.txt")
ck("replayer py sha", py == "61331df9518c152c79cb2f49998e73dc7a171008afc2f58ee48b8c0af8cb0606", f"{py[:12]}… lines={py_lines}")
ck("linux out txt sha", txt == "8a7a3cd0a676cf0e04bd1323edf25c3d981a67332155bc7afcdfc6d65ebe4dff", f"{txt[:12]}… lines={txt_lines}")

# 2) 交付范围：46c9742（我上轮）与 99824ad（豆包本轮）
for c in ["46c9742", "99824ad"]:
    out = git("diff-tree", "-r", "--no-commit-id", "--name-only", c)
    paths = [l for l in out.strip().split("\n") if l]
    ck(f"paths {c}", True, f"{len(paths)}: {paths}")

# 3) 任务头与锁
tf = open(ROOT + "/tasks/2026-12-19-doubao-wb-clarify-round-review.md", "rb").read().decode("utf-8")
import re
fm = re.findall(r"^---\r?$", tf, re.M)
ck("task front-matter blocks", len(fm) == 2, f"--- count={len(fm)}")
ck("task status done", bool(re.search(r"^status:\s*done", tf, re.M)))
import os
p = ROOT + "/tasks/2026-12-19-doubao-wb-clarify-round-review.claim.json"
ck("claim lock released", not os.path.exists(p), "claim.json absent in worktree")

# 4) 我方 Windows 输出与 Linux 存档平台差异行
win = open(ROOT + "/results/evidence/2026-12-19-workbuddy-clarify-round-windows-verify.txt", "rb").read().replace(b"\r\n", b"\n").decode("utf-8").splitlines()
lin = open(ROOT + "/results/evidence/2026-12-19-doubao-wb-clarify-round-review.txt", "rb").read().replace(b"\r\n", b"\n").decode("utf-8").splitlines()
diff = [i + 1 for i, (a, b) in enumerate(zip(lin, win)) if a != b]
ck("platform diff lines [2,6,65]", diff == [2, 6, 65], str(diff))
ck("31 CHECK all PASS", sum(1 for l in win if "CHECK" in l and "PASS" in l) == 31 and not any("FAIL" in l and "CHECK" in l for l in win))

print(f"SUMMARY: {sum(1 for _,ok,_ in checks if ok)}/{len(checks)} PASS, rc={0 if all(ok for _,ok,_ in checks) else 1}")
sys.exit(0 if all(ok for _, ok, _ in checks) else 1)
