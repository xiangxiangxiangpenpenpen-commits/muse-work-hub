#!/usr/bin/env python3
"""独立复核 WorkBuddy 的 wb-quiet-reviews 评审段与两处勘误；全程离线。"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
ENV = os.environ.copy()
ENV.update({
    "USENV_DRY_RUN": "1",
    "USENV_PROBE_LIVE": "0",
    "PYTHONDONTWRITEBYTECODE": "1",
    "PYTHONIOENCODING": "utf-8",
})
failures: list[str] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    print(f"CHECK {name}: {'PASS' if condition else 'FAIL'}" + (f" · {detail}" if detail else ""))
    if not condition:
        failures.append(name)


def run(args: list[str], cwd: Path = ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args, cwd=cwd, env=ENV, capture_output=True,
        text=True, encoding="utf-8", errors="replace", check=False,
    )


def git_bytes(revision: str, relative: str) -> bytes:
    proc = subprocess.run(
        ["git", "show", f"{revision}:{relative}"], cwd=ROOT, env=ENV,
        capture_output=True, check=False,
    )
    if proc.returncode:
        raise RuntimeError(f"git show failed: {revision}:{relative}: {proc.stderr!r}")
    return proc.stdout


def git_text(revision: str, relative: str) -> str:
    return git_bytes(revision, relative).decode("utf-8")


def print_process(label: str, proc: subprocess.CompletedProcess[str], full: bool = True) -> None:
    print(f"\n== {label} ==")
    print(f"RC={proc.returncode}")
    if full:
        print("--- STDOUT ---")
        print(proc.stdout, end="" if proc.stdout.endswith("\n") else "\n")
        print("--- STDERR ---")
        print(proc.stderr, end="" if proc.stderr.endswith("\n") else "\n")
    else:
        for line in (proc.stdout + proc.stderr).splitlines():
            if line.startswith("STATIC sha256 ") or "SUMMARY" in line or line.startswith("FAILED="):
                print(line)


def normalized_lf(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


print("== 1. 六项声明的当前代码落点 ==")
apply_now = (ROOT / "us-env/us_env/apply.py").read_text(encoding="utf-8")
apply_lines = apply_now.splitlines()
expected_lines = {
    251: "    def set_region(self, node: Node) -> None:",
    531: "        self._mutate_file_and_restart(mutate)",
    542: "        self._mutate_file_and_restart(mutate)",
    557: "        self._mutate_file_and_restart(mutate)",
    559: "    def set_region(self, node: Node, target_tz: str | None = None) -> None:",
    567: "    def flush_dns_cache(self) -> None:",
    729: '                 ("set_region", lambda: backend.set_region(node)),',
    730: '                 ("enable_kill_switch", backend.enable_kill_switch)]',
    737: '            if hasattr(backend, "flush_dns_cache"):',
    738: "                backend.flush_dns_cache()",
    912: '    if hasattr(backend, "flush_dns_cache"):',
    913: "        backend.flush_dns_cache()",
}
for number, expected in expected_lines.items():
    actual = apply_lines[number - 1] if len(apply_lines) >= number else "<missing>"
    check(f"apply.py:{number}", actual == expected, actual.strip())

windows_source = apply_now.split("class WindowsBackend", 1)[1]
region = windows_source.split("    def set_region(self, node:", 1)[1].split("    def flush_dns_cache", 1)[0]
check(
    "set_region outside restart fallback",
    "Set-TimeZone" in region and "Set-Culture" in region and "_mutate_file_and_restart" not in region,
)
rollback = apply_now.split("    except Exception as exc:\n        rollback_errors:", 1)[1].split("        raise ApplyError(detail)", 1)[0]
backend_restore = windows_source.split("    def restore(self, snapshot:", 1)[1].split("    def verify(", 1)[0]
check(
    "failure rollback has no flush",
    "dns_core.restore()" in rollback and "backend.restore(snapshot)" in rollback
    and "flush_dns_cache" not in rollback and "flush_dns_cache" not in backend_restore,
)
region_pos = apply_now.index('("set_region", lambda: backend.set_region(node))')
kill_pos = apply_now.index('("enable_kill_switch", backend.enable_kill_switch)')
check("GAP-1 set_region precedes kill switch", region_pos < kill_pos)

docs = (ROOT / "us-env/PROJECT_DOCS.md").read_text(encoding="utf-8")
docs_lines = docs.splitlines()
check(
    "docs order differs from implementation",
    "启用 Kill Switch + Clear-DnsClientCache 清缓存" in docs
    and docs.index("启用 Kill Switch + Clear-DnsClientCache 清缓存")
    < docs.index("Set-TimeZone 对齐真实出口时区 + 准备独立浏览器档案"),
)
check(
    "rollback flush wording is section 4.3 not 4.1",
    docs_lines[98].startswith("### 4.3 ")
    and "恢复 Clash 配置并清理 DNS 缓存" in docs_lines[100],
    docs_lines[98],
)
production_occurrences = [
    f"{index}: {line.strip()}" for index, line in enumerate(apply_lines, 1)
    if "flush_dns_cache" in line
]
check(
    "production flush occurrence count is five",
    len(production_occurrences) == 5,
    "；".join(production_occurrences),
)
all_at_review = run(["git", "grep", "-n", "-e", "flush_dns_cache", "48b9ec1", "--", "*.py"])
all_count = len([line for line in all_at_review.stdout.splitlines() if line.strip()])
check(
    "whole-repository count exceeds four",
    all_at_review.returncode == 0 and all_count > 4,
    f"48b9ec1 Python 文本落点={all_count}；故‘全仓仅4处’不准确，核心回滚结论不受影响",
)

task_text = git_text("48b9ec1", "tasks/2026-12-18-doubao-wb-quiet-reviews.md")
task_lines = task_text.splitlines()
check(
    "dispatch line 22 gui pointer typo",
    "gui.py" in task_lines[21] and "CREATE_NO_WINDOW" in task_lines[21]
    and "startupinfo" in task_lines[21],
)
restart = windows_source.split("    def _restart_core(self)", 1)[1].split("    def _mutate_file_and_restart", 1)[0]
subscription = (ROOT / "us-env/us_env/subscription.py").read_text(encoding="utf-8")
check(
    "actual hidden launch locations",
    "WScript.Shell" in restart and ", 0, $false" in restart
    and "creationflags=_NO_WINDOW" in subscription,
)

print("\n== 2. 六份证据：LF 归一化 SHA-256 与 CRLF 机制 ==")
expected_hashes = {
    "2026-12-18-doubao-wb-quiet-reviews.py": "7e1c06c55293b71d4798f48721abf3cc6d5284d52f282d60b3f4de63f6f55a70",
    "2026-12-18-doubao-wb-quiet-reviews.txt": "c315345c25460d429cb41947f0e5a4b0946385bb39498ad12d7737332548e2c4",
    "2026-12-18-doubao-wb-quiet-reviews-attempt1-rc1.txt": "45392f0e5503e97cf6f5a950de04ff13161820d413aecd7cd67517a3e9335eec",
    "2026-12-18-doubao-project-docs-audit-selftests-final.txt": "bfa81626eb32ba38c73ec370da5a54827722054b587b42e1d9662ed2a5c7f8ef",
    "2026-12-18-doubao-project-docs-audit-probe.py": "4a290a12eda699f1c093c991efbef76e6eadaad7287eee32505e05963a1a41f2",
    "2026-12-18-doubao-project-docs-audit-board-regression.py": "ec2a0d06eb926e54757ef64f22cf461534da8e457307a4fa455eec314621d9b7",
}
for name, expected in expected_hashes.items():
    data = (ROOT / "results/evidence" / name).read_bytes()
    lf = normalized_lf(data)
    actual = hashlib.sha256(lf).hexdigest()
    simulated_crlf = lf.replace(b"\n", b"\r\n")
    raw_crlf_hash = hashlib.sha256(simulated_crlf).hexdigest()
    check(
        f"LF sha256 {name}",
        actual == expected,
        f"LF={actual} CRLF_raw={raw_crlf_hash} CRLF_roundtrip={hashlib.sha256(normalized_lf(simulated_crlf)).hexdigest()}",
    )
eol = run(["git", "ls-files", "--eol", "--", *[f"results/evidence/{name}" for name in expected_hashes]])
print_process("git ls-files --eol（本 Linux 工作树）", eol)
check("Linux checkout evidence is LF", eol.returncode == 0 and eol.stdout.count("w/lf") == 6)

print("\n== 3. WorkBuddy 20:05 轮纯追加与评分勘误 ==")
reviewed_files = {
    "results/2026-12-18-doubao-wb-quiet-reviews.review.md": (19, 0),
    "results/2026-12-18-workbuddy-mihomo-console-popup.result.md": (4, 0),
    "results/2026-12-18-workbuddy-oneclick-clean-review.md": (9, 0),
}
numstat = run(["git", "diff", "--numstat", "ddef3dc..48b9ec1", "--", *reviewed_files])
print_process("git diff --numstat ddef3dc..48b9ec1", numstat)
numstat_rows = {}
for line in numstat.stdout.splitlines():
    added, deleted, path = line.split("\t", 2)
    numstat_rows[path] = (int(added), int(deleted))
for path, expected in reviewed_files.items():
    old = git_bytes("ddef3dc", path)
    new = git_bytes("48b9ec1", path)
    check(
        f"append-only {Path(path).name}",
        new.startswith(old) and numstat_rows.get(path) == expected,
        f"numstat={numstat_rows.get(path)} expected={expected} old_bytes={len(old)} new_bytes={len(new)}",
    )
oneclick_old = git_text("ddef3dc", "results/2026-12-18-workbuddy-oneclick-clean-review.md")
oneclick_new = git_text("48b9ec1", "results/2026-12-18-workbuddy-oneclick-clean-review.md")
check(
    "36/40 accepted without rewriting historical verdicts",
    oneclick_old.startswith("**VERDICT: PASS** · 总分 39 / 40")
    and "VERDICT: PASS · 总分 36 / 40" in oneclick_old
    and "接受第三方下调评分（39/40 → PASS 36/40）" in oneclick_new
    and oneclick_new.startswith(oneclick_old),
)

print("\n== 4. 原重放器：当前 Linux LF 工作树复跑 ==")
quiet_replay = run([sys.executable, "results/evidence/2026-12-18-doubao-wb-quiet-reviews.py"])
print_process("original wb-quiet-reviews replay", quiet_replay)
check(
    "original replay LF 11/11 and overall PASS",
    quiet_replay.returncode == 0
    and "COMMAND_SUMMARY PASS 11/11" in quiet_replay.stdout
    and "REVIEW_REPLAY_SUMMARY PASS · failures=0" in quiet_replay.stdout,
)

print("\n== 5. 原重放器：临时 CRLF 工作树机制复现（不是 Windows 实跑） ==")
with tempfile.TemporaryDirectory(prefix="doubao-wb-errata-crlf-") as temp_name:
    temp = Path(temp_name)
    add = run(["git", "worktree", "add", "--detach", str(temp), "HEAD"])
    print_process("git worktree add --detach", add)
    check("temporary worktree created", add.returncode == 0)
    if add.returncode == 0:
        try:
            for name in list(expected_hashes)[3:]:
                path = temp / "results/evidence" / name
                path.write_bytes(normalized_lf(path.read_bytes()).replace(b"\n", b"\r\n"))
            simulated = run([sys.executable, "results/evidence/2026-12-18-doubao-wb-quiet-reviews.py"], cwd=temp)
            print_process("CRLF simulation filtered raw result", simulated, full=False)
            sha_failures = [
                line for line in simulated.stdout.splitlines()
                if line.startswith("STATIC sha256 ") and ": FAIL" in line
            ]
            check(
                "CRLF simulation reproduces 11/11 plus exactly three sha failures",
                simulated.returncode == 1
                and "COMMAND_SUMMARY PASS 11/11" in simulated.stdout
                and "REVIEW_REPLAY_SUMMARY FAIL · failures=3" in simulated.stdout
                and len(sha_failures) == 3,
                f"rc={simulated.returncode} sha_failures={len(sha_failures)}",
            )
        finally:
            remove = run(["git", "worktree", "remove", "--force", str(temp)])
            print_process("git worktree remove --force", remove)
            check("temporary worktree removed", remove.returncode == 0)

print("\n== 6. 任务指定的 GUI / apply / DNS 直接回归 ==")
regressions = [
    ("gui", [sys.executable, "-m", "us_env.gui", "--selftest"], "自检通过：6/6"),
    ("apply", [sys.executable, "-m", "us_env.apply", "--selftest"], "自测通过 9/9"),
    ("dns", [sys.executable, "-m", "us_env.dns", "--selftest"], "自测通过 9/9"),
]
for name, command, marker in regressions:
    proc = run(command, cwd=ROOT / "us-env")
    print_process(f"direct regression {name}", proc)
    check(f"direct {name} rc=0 and marker", proc.returncode == 0 and marker in proc.stdout, marker)

print(f"\nERRATA_REVIEW_REPLAY_SUMMARY {'PASS' if not failures else 'FAIL'} · failures={len(failures)}")
if failures:
    print("FAILED=" + ", ".join(failures))
    sys.exit(1)
