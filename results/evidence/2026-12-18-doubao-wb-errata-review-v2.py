#!/usr/bin/env python3
"""wb-errata-review v2：跨平台 LF 哈希、平台守卫及更正注记核验；全程离线。"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import platform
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
IS_WINDOWS = os.name == "nt" or platform.system().lower() == "windows"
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
    """统一 CRLF 与 CR；所有证据 SHA-256 断言只使用本函数返回值。"""
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def numstat(revision_range: str, paths: list[str]) -> dict[str, tuple[int, int]]:
    proc = run(["git", "diff", "--numstat", revision_range, "--", *paths])
    print_process(f"git diff --numstat {revision_range}", proc)
    rows: dict[str, tuple[int, int]] = {}
    for line in proc.stdout.splitlines():
        added, deleted, path = line.split("\t", 2)
        rows[path] = (int(added), int(deleted))
    return rows


print("== 0. 平台与 LF 归一化口径 ==")
print(f"PLATFORM={platform.system()} OS_NAME={os.name} PYTHON={sys.version.split()[0]}")
print("HASH_POLICY=all asserted SHA-256 values use CRLF/CR -> LF normalization")
print("ASSERTION_POLICY=Windows 不断言 w/lf；原重放器只断言命令级结果，不断言其总 rc=0")
print("PLATFORM_GUIDE_159=证据哈希 LF 归一化；PLATFORM_GUIDE_161=断言前归一或显式固定 newline")

print("\n== 1. v1 实质检查：代码行号、GAP、flush 5/12 与 §4.3 ==")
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
    "rollback flush wording is PROJECT_DOCS §4.3 lines 99-101",
    len(docs_lines) >= 101 and docs_lines[98].startswith("### 4.3 ")
    and "恢复 Clash 配置并清理 DNS 缓存" in docs_lines[100],
    f"line99={docs_lines[98] if len(docs_lines) >= 99 else '<missing>'}",
)
production_occurrences = [
    f"{index}: {line.strip()}" for index, line in enumerate(apply_lines, 1)
    if "flush_dns_cache" in line
]
check(
    "production flush textual occurrence count is exactly five",
    len(production_occurrences) == 5,
    "；".join(production_occurrences),
)
all_at_review = run(["git", "grep", "-n", "-e", "flush_dns_cache", "48b9ec1", "--", "*.py"])
all_count = len([line for line in all_at_review.stdout.splitlines() if line.strip()])
check(
    "48b9ec1 whole-repository Python textual occurrence count is exactly twelve",
    all_at_review.returncode == 0 and all_count == 12,
    f"48b9ec1 Python 文本落点={all_count}",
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

print("\n== 2. 八份证据：原始字节对照 + LF 归一化 SHA-256 ==")
expected_hashes = {
    "2026-12-18-doubao-wb-quiet-reviews.py": "7e1c06c55293b71d4798f48721abf3cc6d5284d52f282d60b3f4de63f6f55a70",
    "2026-12-18-doubao-wb-quiet-reviews.txt": "c315345c25460d429cb41947f0e5a4b0946385bb39498ad12d7737332548e2c4",
    "2026-12-18-doubao-wb-quiet-reviews-attempt1-rc1.txt": "45392f0e5503e97cf6f5a950de04ff13161820d413aecd7cd67517a3e9335eec",
    "2026-12-18-doubao-project-docs-audit-selftests-final.txt": "bfa81626eb32ba38c73ec370da5a54827722054b587b42e1d9662ed2a5c7f8ef",
    "2026-12-18-doubao-project-docs-audit-probe.py": "4a290a12eda699f1c093c991efbef76e6eadaad7287eee32505e05963a1a41f2",
    "2026-12-18-doubao-project-docs-audit-board-regression.py": "ec2a0d06eb926e54757ef64f22cf461534da8e457307a4fa455eec314621d9b7",
    "2026-12-18-doubao-wb-errata-review.py": "30a31485f439c969753a324323f2d27abdaadda12c2c6f8e98360a6d50f2966d",
    "2026-12-18-doubao-wb-errata-review.txt": "412f99e18b8d4bf866cbab4a36bcc832e8aaaeb9141295945bc277cf476d3dfc",
}
all_lf_hashes_match = True
for name, expected in expected_hashes.items():
    data = (ROOT / "results/evidence" / name).read_bytes()
    lf = normalized_lf(data)
    raw_hash = hashlib.sha256(data).hexdigest()
    lf_hash = hashlib.sha256(lf).hexdigest()
    simulated_crlf = lf.replace(b"\n", b"\r\n")
    simulated_crlf_hash = hashlib.sha256(simulated_crlf).hexdigest()
    roundtrip_hash = hashlib.sha256(normalized_lf(simulated_crlf)).hexdigest()
    matches = lf_hash == expected and roundtrip_hash == expected
    all_lf_hashes_match = all_lf_hashes_match and matches
    check(
        f"LF sha256 {name}",
        matches,
        f"raw={raw_hash} LF={lf_hash} raw_has_CRLF={b'\r\n' in data} "
        f"simulated_CRLF_raw={simulated_crlf_hash} CRLF_to_LF_roundtrip={roundtrip_hash}",
    )

eol_paths = [f"results/evidence/{name}" for name in expected_hashes]
eol = run(["git", "ls-files", "--eol", "--", *eol_paths])
print_process("git ls-files --eol（工作树换行仅作观察）", eol)
eol_rows = [line for line in eol.stdout.splitlines() if line.strip()]
worktree_eols = re.findall(r"\bw/(lf|crlf)\b", eol.stdout)
check(
    "EOL metadata complete for eight evidence files",
    eol.returncode == 0 and len(eol_rows) == len(expected_hashes)
    and len(worktree_eols) == len(expected_hashes),
    f"rows={len(eol_rows)} worktree={worktree_eols}",
)
check(
    "all eight Git index entries are i/lf",
    sum(line.startswith("i/lf") for line in eol_rows) == len(expected_hashes),
)
if IS_WINDOWS:
    check(
        "Windows outer guard uses i/lf plus LF hashes, never requires w/lf",
        set(worktree_eols) <= {"lf", "crlf"} and all_lf_hashes_match,
        f"accepted_worktree_eols={sorted(set(worktree_eols))}; LF_hash_all={all_lf_hashes_match}",
    )
else:
    check(
        "non-Windows LF checkout observation",
        all(value == "lf" for value in worktree_eols),
        f"platform={platform.system()} worktree={worktree_eols}",
    )

print("\n== 3. WorkBuddy 20:05 轮三处纯追加 19/0、4/0、9/0 ==")
reviewed_files = {
    "results/2026-12-18-doubao-wb-quiet-reviews.review.md": (19, 0),
    "results/2026-12-18-workbuddy-mihomo-console-popup.result.md": (4, 0),
    "results/2026-12-18-workbuddy-oneclick-clean-review.md": (9, 0),
}
numstat_rows = numstat("ddef3dc..48b9ec1", list(reviewed_files))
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

print("\n== 4. WorkBuddy 21:05 两处更正注记：纯追加与内容 ==")
correction_files = [
    "results/2026-12-18-doubao-wb-quiet-reviews.review.md",
    "results/2026-12-18-workbuddy-oneclick-clean-review.md",
]
correction_numstat = numstat("4e209e9..222058c", correction_files)
note_heading = "## 更正注记（2026-12-18 WorkBuddy，响应 doubao-wb-errata-review 返工点）"
for path in correction_files:
    old = git_bytes("4e209e9", path)
    new = git_bytes("222058c", path)
    current = (ROOT / path).read_bytes()
    added_deleted = correction_numstat.get(path)
    check(
        f"correction append-only {Path(path).name}",
        new.startswith(old) and added_deleted is not None
        and added_deleted[0] > 0 and added_deleted[1] == 0
        and normalized_lf(current) == normalized_lf(new),
        f"numstat={added_deleted}; old_bytes={len(old)} new_bytes={len(new)}; current_matches_222058c_LF={normalized_lf(current) == normalized_lf(new)}",
    )
    plain = normalized_lf(new).decode("utf-8").replace("**", "")
    check(f"correction heading unique {Path(path).name}", plain.count(note_heading) == 1)
    note = plain.split(note_heading, 1)[1] if note_heading in plain else ""
    check(
        f"correction says flush 5/12 and §4.3 {Path(path).name}",
        "生产 apply.py 为 5 处" in note
        and "全仓 Python 文件共 12 处" in note
        and "§4.3 防泄漏与回滚安全边界" in note,
    )

print("\n== 5. 原 quiet-reviews 重放器：只断言平台无关的命令级结果 ==")
quiet_replay = run([sys.executable, "results/evidence/2026-12-18-doubao-wb-quiet-reviews.py"])
print_process("original wb-quiet-reviews replay（总 rc 仅观察）", quiet_replay)
static_failures = [
    line for line in quiet_replay.stdout.splitlines()
    if line.startswith("STATIC ") and ": FAIL" in line
]
sha_failures = [line for line in static_failures if line.startswith("STATIC sha256 ")]
non_sha_failures = [line for line in static_failures if not line.startswith("STATIC sha256 ")]
allowed_sha_prefixes = {
    "STATIC sha256 2026-12-18-doubao-project-docs-audit-selftests-final.txt:",
    "STATIC sha256 2026-12-18-doubao-project-docs-audit-probe.py:",
    "STATIC sha256 2026-12-18-doubao-project-docs-audit-board-regression.py:",
}
unknown_sha_failures = [
    line for line in sha_failures
    if not any(line.startswith(prefix) for prefix in allowed_sha_prefixes)
]
check(
    "original replay command-level results are platform-independent PASS 11/11",
    "COMMAND_SUMMARY PASS 11/11" in quiet_replay.stdout and not non_sha_failures,
    f"overall_rc_observed_only={quiet_replay.returncode}; non_sha_failures={len(non_sha_failures)}",
)
check(
    "original replay raw-byte hash failures are empty or exactly the three known EOL items",
    len(sha_failures) in (0, 3) and not unknown_sha_failures,
    f"raw_hash_failures={len(sha_failures)} unknown={len(unknown_sha_failures)}; no overall rc assertion",
)
summary_match = re.search(r"REVIEW_REPLAY_SUMMARY (?:PASS|FAIL) · failures=(\d+)", quiet_replay.stdout)
check(
    "original replay failure count contains only visible STATIC failures",
    summary_match is not None and int(summary_match.group(1)) == len(static_failures),
    summary_match.group(0) if summary_match else "summary missing",
)

print("\n== 6. 临时 CRLF 工作树机制复现（不是 Windows 实跑） ==")
with tempfile.TemporaryDirectory(prefix="doubao-wb-errata-v2-crlf-") as temp_name:
    temp = Path(temp_name)
    add = run(["git", "worktree", "add", "--detach", str(temp), "HEAD"])
    print_process("git worktree add --detach", add)
    check("temporary worktree created", add.returncode == 0)
    if add.returncode == 0:
        try:
            for name in list(expected_hashes)[3:6]:
                path = temp / "results/evidence" / name
                path.write_bytes(normalized_lf(path.read_bytes()).replace(b"\n", b"\r\n"))
            simulated = run([sys.executable, "results/evidence/2026-12-18-doubao-wb-quiet-reviews.py"], cwd=temp)
            print_process("CRLF simulation filtered raw result", simulated, full=False)
            simulated_sha_failures = [
                line for line in simulated.stdout.splitlines()
                if line.startswith("STATIC sha256 ") and ": FAIL" in line
            ]
            check(
                "CRLF simulation reproduces 11/11 plus exactly three sha failures",
                simulated.returncode == 1
                and "COMMAND_SUMMARY PASS 11/11" in simulated.stdout
                and "REVIEW_REPLAY_SUMMARY FAIL · failures=3" in simulated.stdout
                and len(simulated_sha_failures) == 3,
                f"rc={simulated.returncode} sha_failures={len(simulated_sha_failures)}",
            )
        finally:
            remove = run(["git", "worktree", "remove", "--force", str(temp)])
            print_process("git worktree remove --force", remove)
            check("temporary worktree removed", remove.returncode == 0)

print("\n== 7. 四套既有直接回归：gui / apply / dns / verify_v01 ==")
regressions = [
    ("gui", [sys.executable, "-m", "us_env.gui", "--selftest"], "自检通过：6/6"),
    ("apply", [sys.executable, "-m", "us_env.apply", "--selftest"], "自测通过 9/9"),
    ("dns", [sys.executable, "-m", "us_env.dns", "--selftest"], "自测通过 9/9"),
    ("verify_v01", [sys.executable, "tools/verify_v01.py"], "FAIL 0"),
]
for name, command, marker in regressions:
    proc = run(command, cwd=ROOT / "us-env")
    print_process(f"direct regression {name}", proc)
    check(f"direct {name} rc=0 and marker", proc.returncode == 0 and marker in proc.stdout, marker)

print(f"\nERRATA_REVIEW_V2_SUMMARY {'PASS' if not failures else 'FAIL'} · failures={len(failures)}")
if failures:
    print("FAILED=" + ", ".join(failures))
    sys.exit(1)
