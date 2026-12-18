#!/usr/bin/env python3
"""复核 WorkBuddy 23:05 双独立评审与两处更正；固定提交、离线、只读。"""

from __future__ import annotations

from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
sys.dont_write_bytecode = True
failures: list[str] = []


def lf(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def sha(data: bytes) -> str:
    return hashlib.sha256(lf(data)).hexdigest()


def run(command: list[str], cwd: Path = ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, cwd=cwd, env=ENV, capture_output=True, text=True)


def git_bytes(commit: str, path: str) -> bytes:
    return subprocess.run(
        ["git", "show", f"{commit}:{path}"], cwd=ROOT, env=ENV,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True,
    ).stdout


def git_text(commit: str, path: str) -> str:
    return lf(git_bytes(commit, path)).decode("utf-8")


def check(name: str, condition: bool, detail: str = "") -> None:
    suffix = f" · {detail}" if detail else ""
    print(f"CHECK {name} {'PASS' if condition else 'FAIL'}{suffix}")
    if not condition:
        failures.append(name)


def print_process(label: str, proc: subprocess.CompletedProcess[str], full: bool = True) -> None:
    print(f"\n$ {label}\nRC={proc.returncode}")
    if full and proc.stdout:
        print("STDOUT:")
        print(proc.stdout, end="" if proc.stdout.endswith("\n") else "\n")
    elif proc.stdout:
        for line in proc.stdout.splitlines():
            if line.startswith(("SANDBOX_FEAS_REVIEW_REPLAY", "FAILED=", "REVIEW_TARGET=",
                                "FINDING_", "ARITHMETIC_", "HISTORY_", "TZ_DELIVERY_",
                                "TZ_SOURCE_", "REVIEW_CROSS_", "HASH_TABLE_VERIFIED=")) or " FAIL" in line:
                print(line)
    if proc.stderr:
        print("STDERR:")
        print(proc.stderr, end="" if proc.stderr.endswith("\n") else "\n")


@contextmanager
def detached(commit: str):
    parent = Path(tempfile.mkdtemp(prefix=f"muse-wb-verify-{commit}-"))
    tree = parent / "tree"
    added = False
    try:
        proc = run(["git", "worktree", "add", "--detach", str(tree), commit])
        print_process(f"git worktree add --detach <temporary-path> {commit}", proc, full=False)
        if proc.returncode != 0:
            raise RuntimeError(f"worktree add failed: {commit}")
        added = True
        yield tree
    finally:
        if added:
            cleanup = run(["git", "worktree", "remove", "--force", str(tree)])
            print(f"WORKTREE_CLEANUP {commit} rc={cleanup.returncode}")
            if cleanup.returncode != 0:
                failures.append(f"worktree cleanup {commit}")
        shutil.rmtree(parent, ignore_errors=True)


def hash_rows(text: str) -> list[tuple[str, int, str]]:
    return [(rel, int(lines), digest) for rel, lines, digest in re.findall(
        r"^\| `([^`]+)` \| (\d+) \| `([0-9a-f]{64})` \|$", text, re.M)]


print("WB_VERIFY_ROUND_REPLAY · independent review of WorkBuddy 23:05 review round")
print(f"ROOT={ROOT}")
print(f"PLATFORM={sys.platform} · OS_NAME={os.name} · PYTHON={sys.version.split()[0]}")
print("WINDOWS_REPLAY=NOT_RUN · Linux 只复跑可执行项，不冒充 Windows 11 实跑")
print("NETWORK=NOT_USED · SYSTEM_CHANGES=NONE · REVIEWED_FILES=READ_ONLY")

print("\n== 1. 被评两段独立评审三要素及当前只读一致性 ==")
reviewed_reviews = [
    "results/2026-12-18-doubao-sandbox-feas-review.review.md",
    "results/2026-12-18-doubao-wb-review-round-review.review.md",
]
for rel in reviewed_reviews:
    historical = git_bytes("9c22001", rel)
    current = (ROOT / rel).read_bytes()
    text = lf(historical).decode("utf-8")
    headings = list(re.finditer(r"^## 独立评审$", text, re.M))
    check(f"{rel} 当前仍等于 9c22001", lf(historical) == lf(current))
    check(f"{rel} 存在独立评审标题", bool(headings))
    last = text[headings[-1].start():] if headings else ""
    check(f"{rel} WorkBuddy 23:05 署名与 40 分齐全",
          "评审人：第三方（WorkBuddy 本体，2026-12-18 23:05 轮" in last
          and "VERDICT: PASS · 总分 40 / 40" in last)

print("\n== 2. 沙箱重放器：旧时点绿，更正注记后的最终树出现一项误报 ==")
with detached("c37eaba") as tree:
    before = run([sys.executable, "results/evidence/2026-12-18-doubao-sandbox-feas-review.py"], cwd=tree)
    print_process("c37eaba sandbox-feas-review replay（更正注记前）", before)
    check("c37eaba 原沙箱重放器 rc=0", before.returncode == 0
          and "SANDBOX_FEAS_REVIEW_REPLAY PASS · failures=0" in before.stdout)
with detached("9c22001") as tree:
    after = run([sys.executable, "results/evidence/2026-12-18-doubao-sandbox-feas-review.py"], cwd=tree)
    print_process("9c22001 sandbox-feas-review replay（两处更正注记已入库）", after)
    check("9c22001 最终树沙箱重放器 rc=1", after.returncode == 1
          and "SANDBOX_FEAS_REVIEW_REPLAY FAIL · failures=1" in after.stdout)
    check("唯一失败是纯追加触发的历史段整体比较",
          "CHECK 22822ea 未倒改 WorkBuddy 独立评审段 FAIL" in after.stdout
          and "FAILED=22822ea 未倒改 WorkBuddy 独立评审段" in after.stdout)
print("ADJUDICATION_SANDBOX_RC0=部分不属实：c37eaba 可复现 rc=0；9c22001 最终树 rc=1，系合法更正追加与旧脚本整体段比较不兼容，不是历史被倒改")

print("\n== 3. detached 941c2b8 交叉脚本与历史 apply 口径 ==")
with detached("941c2b8") as tree:
    cross = run([
        sys.executable,
        str(ROOT / "results/evidence/2026-12-18-doubao-wb-review-round-review.py"),
        "--root", str(tree),
    ])
    print_process("当前交叉脚本 --root <detached 941c2b8>", cross)
    markers = [
        "REVIEW_TARGET=941c2b8",
        "FINDING_V03_HASH_DECLARED=9 ACTUAL_TABLE_ROWS=10; all ten actual hashes verified",
        "ARITHMETIC_39_TO_38=PASS",
        "HISTORY_NOT_REWRITTEN=PASS",
        "TZ_DELIVERY_16_FILES=PASS",
        "TZ_SOURCE_SCOPE_EXACT=PASS",
        "REVIEW_CROSS_CHECKS_COMPLETE=PASS",
    ]
    check("941c2b8 交叉脚本 rc=0 且关键标记齐全",
          cross.returncode == 0 and all(marker in cross.stdout for marker in markers))
    historical_apply = run([sys.executable, "-m", "us_env.apply", "--selftest"], cwd=tree / "us-env")
    print_process("941c2b8 historical apply selftest", historical_apply)
    check("941c2b8 apply 保持 8/8，未混入后续 9/9",
          historical_apply.returncode == 0 and "自测通过 8/8" in historical_apply.stdout)

changed_941 = [line for line in run(["git", "show", "--format=", "--name-only", "941c2b8"]).stdout.splitlines() if line]
expected_941 = {
    "results/2026-12-18-doubao-real-machine-fixes-review.review.md",
    "results/2026-12-18-doubao-v03-tz-rawid.review.md",
    "results/2026-12-18-workbuddy-usenv-real-machine-fixes.review.md",
    "results/INDEX.md", "status.html",
    "tasks/2026-12-18-doubao-wb-review-round-review.md",
}
check("941c2b8 恰为申报的六文件且无新 Windows 原始输出", set(changed_941) == expected_941)

print("\n== 4. 六份新证据 LF SHA-256 与行数独立复算 ==")
hash_tables = {
    "results/2026-12-18-doubao-sandbox-feas-review.result.md": 3,
    "results/2026-12-18-doubao-wb-review-round-review.result.md": 3,
}
verified_six = 0
for result_rel, expected_count in hash_tables.items():
    rows = hash_rows(git_text("9c22001", result_rel))
    check(f"{result_rel} 哈希表行数={expected_count}", len(rows) == expected_count)
    for rel, line_count, expected_hash in rows:
        historical = git_bytes("9c22001", rel)
        current = (ROOT / rel).read_bytes()
        actual_hash = sha(current)
        actual_lines = len(lf(current).splitlines())
        ok = (actual_hash == expected_hash and actual_lines == line_count
              and lf(historical) == lf(current))
        verified_six += int(ok)
        check(f"SIX_HASH {rel}", ok,
              f"lines={actual_lines} · sha256={actual_hash}")
check("六份证据哈希与行数 6/6", verified_six == 6)
print(f"SIX_EVIDENCE_HASHES_VERIFIED={verified_six}/6")

sandbox_attempt = git_text("9c22001", "results/evidence/2026-12-18-doubao-sandbox-feas-review-attempt1-rc1.txt")
sandbox_final = git_text("9c22001", "results/evidence/2026-12-18-doubao-sandbox-feas-review.txt")
check("沙箱 attempt1 失败与最终历史输出均如实留档",
      "SANDBOX_FEAS_REVIEW_REPLAY FAIL · failures=1" in sandbox_attempt
      and "SANDBOX_FEAS_REVIEW_REPLAY PASS · failures=0" in sandbox_final)
wb_round_text = git_text("9c22001", "results/evidence/2026-12-18-doubao-wb-review-round-review.txt")
check("交叉评审三次脚本校正 rc=1 留痕齐全",
      all(fragment in wb_round_text for fragment in ("首次运行 rc=1", "第二次运行 rc=1", "第三次运行 rc=1")))

print("\n== 5. v0.3 十行哈希表、三源码时点及后续归因 ==")
v03_rows = hash_rows(git_text("941c2b8", "results/2026-12-18-doubao-v03-tz-rawid.result.md"))
check("v0.3 result §3 实为十行且末项为 repo-doctor", len(v03_rows) == 10
      and v03_rows[-1][0].endswith("repo-doctor.txt"))
source_expected_logs = {
    "us-env/us_env/main.py": ["a0d2515"],
    "us-env/us_env/time_sync.py": ["42267d3", "a1f6cd9"],
    "us-env/us_env/browser_profile.py": ["72c7d0b"],
}
for rel, line_count, expected_hash in v03_rows[:3]:
    historical = git_bytes("941c2b8", rel)
    check(f"POINT_IN_TIME_HASH {rel}", sha(historical) == expected_hash
          and len(lf(historical).splitlines()) == line_count,
          f"sha256={sha(historical)}")
    log = run(["git", "log", "--format=%h", "--reverse", "941c2b8..9c22001", "--", rel])
    commits = [line.strip() for line in log.stdout.splitlines() if line.strip()]
    check(f"SOURCE_ATTRIBUTION {rel}", commits == source_expected_logs[rel],
          f"commits={','.join(commits)}")
print("SOURCE_ATTRIBUTION_FINDING=72c7d0b 仅改 browser_profile；main 改于 a0d2515，time_sync 改于 42267d3/a1f6cd9。时点哈希结论成立，但把所有 HEAD 差异单归于 72c7d0b 不够精确")

print("\n== 6. 两处更正注记：前缀字节证明纯追加，原段未改 ==")
corrections = {
    "results/2026-12-18-doubao-v03-tz-rawid.review.md": ["10 行", "10/10", "40→39"],
    "results/2026-12-18-doubao-sandbox-edition-feasibility.review.md": ["逐字比较仅第 7 项", "39→38"],
}
for rel, fragments in corrections.items():
    before_bytes = git_bytes("9c22001^", rel)
    after_bytes = git_bytes("9c22001", rel)
    appended = after_bytes.startswith(before_bytes) and len(after_bytes) > len(before_bytes)
    suffix = lf(after_bytes[len(before_bytes):]).decode("utf-8") if appended else ""
    numstat = run(["git", "diff", "--numstat", "9c22001^", "9c22001", "--", rel]).stdout.strip()
    check(f"PURE_APPEND_PREFIX {rel}", appended)
    check(f"PURE_APPEND_NUMSTAT {rel}", numstat.startswith("4\t0\t"), numstat)
    check(f"CORRECTION_CONTENT {rel}", all(fragment in suffix for fragment in fragments))

checklist = git_text("3cbfb37", "us-env/REAL_MACHINE_CHECKLIST.md")
actual_titles = [match.group(2) for match in re.finditer(r"^## ([1-7])\. (.+)$", checklist, re.M)]
short_titles = [
    "管理员 apply/restore", "失败回滚", "重启恢复", "Clash TUN",
    "TCP/UDP 53", "DoH 443", "独立 DNS 归属探针",
]
expected_titles = [
    "管理员 apply / restore", "断网 / 命令失败回滚", "重启后恢复", "Clash TUN 联调",
    "TCP / UDP 53 实测", "DoH 443 实测", "独立 DNS 归属探针",
]
exact = [short == actual for short, actual in zip(short_titles, actual_titles)]
check("CHECKLIST §1–§7 实际标题与顺序", actual_titles == expected_titles, repr(actual_titles))
check("七项逐字比较仅第 7 项一致", exact == [False, False, False, False, False, False, True], repr(exact))
for index, (short, actual, same) in enumerate(zip(short_titles, actual_titles, exact), 1):
    print(f"CHECKLIST_ITEM {index} SHORT={short!r} ACTUAL={actual!r} VERBATIM={same}")
print("CORRECTIONS_ADJUDICATION=两处均属实：4/0 numstat + 父版本字节前缀；10 行表和七项标题独立复算一致")

print("\n== 7. preflight / sandbox_spec 与四套当前直接回归 ==")
commands = [
    ("preflight", [sys.executable, "us_env/preflight.py"], "preflight 自测通过 12/12"),
    ("sandbox_spec", [sys.executable, "us_env/sandbox_spec.py"], "sandbox_spec 自测通过 12/12"),
    ("gui", [sys.executable, "-m", "us_env.gui", "--selftest"], "自检通过：6/6"),
    ("apply", [sys.executable, "-m", "us_env.apply", "--selftest"], "自测通过 9/9"),
    ("dns", [sys.executable, "-m", "us_env.dns", "--selftest"], "自测通过 9/9"),
    ("verify_v01", [sys.executable, "tools/verify_v01.py"], "PASS 8 / SKIP 0 / FAIL 0"),
]
for name, command, marker in commands:
    proc = run(command, cwd=ROOT / "us-env")
    print_process(f"current Linux {name}", proc)
    check(f"CURRENT_REGRESSION {name}", proc.returncode == 0 and marker in proc.stdout, marker)
print("WINDOWS_VERIFY_V01_7_1=NOT_REPRODUCIBLE · 本机 Linux 为 PASS 8/SKIP 0；不据此否定或伪造 Windows PASS 7/SKIP 1")

print(f"\nWB_VERIFY_ROUND_REPLAY {'PASS' if not failures else 'FAIL'} · failures={len(failures)}")
print("REPLAY_CONCLUSION=六份证据、两处纯追加更正、941c2b8 交叉脚本及时点哈希均可复现；沙箱最终树 rc=0 声明不复现，72c7d0b 单一归因不精确")
if failures:
    print("FAILED=" + ", ".join(failures))
    sys.exit(1)
