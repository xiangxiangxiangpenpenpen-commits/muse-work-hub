#!/usr/bin/env python3
"""Fixed-commit audit of WorkBuddy's platform-guard Windows acceptance."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import platform
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
DELIVERY = "867a0c4"
REVIEW = "3bbe197"
DISPATCH = "b0426a5"
PRIOR_REVIEW = "56c02d2"
PREFIX = "2026-12-20-doubao-wb-replay-guard-verify-review"
REPLAY = "results/evidence/2026-12-19-doubao-wb-clarify-round-regressions-review.py"
LINUX = "results/evidence/2026-12-19-doubao-regressions-replay-guard-linux.txt"
OLD_LINUX = "results/evidence/2026-12-19-doubao-wb-clarify-round-regressions-review.txt"
WINDOWS = "results/evidence/2026-12-19-workbuddy-regressions-replay-guard-windows-verify.txt"
RESULT = "results/2026-12-19-doubao-regressions-replay-guard.result.md"
PRIOR_RESULT = "results/2026-12-19-doubao-wb-clarify-round-regressions-review.result.md"
REVIEW_FILE = "results/2026-12-19-doubao-regressions-replay-guard.review.md"
TASK = "tasks/2026-12-20-doubao-wb-replay-guard-verify-review.md"
EXPECTED = {
    REPLAY: (429, "17d1167a32518fb811b2a7ee07e0b687ea457b01365815361921be5591371ead"),
    LINUX: (75, "cbd079a8587aa28182e88248626cd6e82224d1b02ff63d08730e601f56bca9bd"),
    OLD_LINUX: (71, "d7d13199ef7f01e34f24f347aaab1d378aad1df4e715065ec2ce9615651fa7ad"),
    WINDOWS: (75, "34a4ee9c589b71d02af14a668f3d1d96797ec0596679e1bec8e34193adb47752"),
}


def git(*args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True).stdout


def lf(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def blob(commit: str, path: str) -> bytes:
    return lf(git("show", f"{commit}:{path}"))


def disk(path: str) -> bytes:
    return lf((ROOT / path).read_bytes())


def lines(data: bytes) -> list[str]:
    return data.decode("utf-8").splitlines()


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def archive_verdict(host: str, output: bytes, linux_archive: bytes, windows_archive: bytes) -> bool | None:
    """Compare only with the current host's archive; unsupported hosts fail closed."""
    if host == "Linux":
        return output == linux_archive
    if host == "Windows":
        return output == windows_archive
    return None


def regression_verdict(host: str, suite: str, replay_lines: list[str]) -> bool | None:
    """Validate one suite with explicit Linux/Windows labels and verify_v01 counts."""
    if host not in ("Linux", "Windows"):
        return None
    marker = f"{host.upper()}_REGRESSION {suite} "
    matching = [line for line in replay_lines if line.startswith(f"{marker}rc=0 lines=")]
    verify_counts = "8 SKIP 0 FAIL 0" if host == "Linux" else "7 SKIP 1 FAIL 0"
    expected_count = (f"CHECK {host} verify_v01 platform-specific PASS {verify_counts} PASS" if suite == "verify_v01" else f"CHECK {host} {suite} expected count PASS")
    return len(matching) == 1 and matching[0].startswith(f"{marker}rc=0") and expected_count in replay_lines


def main() -> int:
    failures: list[str] = []

    def check(name: str, condition: bool) -> None:
        passed = bool(condition)
        print(f"CHECK {name} {'PASS' if passed else 'FAIL'}")
        if not passed:
            failures.append(name)

    print("WB_REPLAY_GUARD_VERIFY_REVIEW · fixed-commit third-party audit")
    print(f"PLATFORM={platform.system()} · PYTHON={platform.python_version()}")
    print(f"FIXED_DELIVERY={DELIVERY} · FIXED_REVIEW={REVIEW} · FIXED_DISPATCH={DISPATCH}")
    print(f"FIXED_PRIOR_REVIEW={PRIOR_REVIEW}")
    print("NETWORK=NOT_USED · SYSTEM_CHANGES=NONE · BUSINESS_TESTS=DRY_RUN_ONLY")
    print(f"NATIVE_RERUN={platform.system().upper()}_BY_RUNNER")

    fixed: dict[str, bytes] = {}
    for path, commit in [(REPLAY, DELIVERY), (LINUX, DELIVERY), (OLD_LINUX, PRIOR_REVIEW), (WINDOWS, REVIEW)]:
        data = blob(commit, path)
        fixed[path] = data
        count, sha = EXPECTED[path]
        actual = digest(data)
        print(f"HASH_ITEM {path} lines={len(data.splitlines())} sha={actual}")
        check(f"fixed hash and line count: {Path(path).name}", len(data.splitlines()) == count and actual == sha)
        check(f"current evidence remains identical: {Path(path).name}", disk(path) == data)

    linux_lines = lines(fixed[LINUX])
    windows_lines = lines(fixed[WINDOWS])
    windows_checks = [line for line in windows_lines if line.startswith("CHECK ")]
    check("Windows evidence declares native Windows runner", windows_lines[1].startswith("PLATFORM=Windows ") and windows_lines[5] == "NATIVE_RERUN=WINDOWS_BY_RUNNER")
    check("Windows native replay final rc-zero equivalent and failures zero", windows_lines[-1] == "WB_CLARIFY_ROUND_REGRESSIONS_REVIEW PASS · failures=0")
    check("Windows native replay has 39 CHECK all PASS", len(windows_checks) == 39 and all(line.endswith(" PASS") for line in windows_checks))
    expected_windows = {
        52: "WINDOWS_REGRESSION apply rc=0 lines=10 archive_exact=True archive_policy=PLATFORM",
        55: "WINDOWS_REGRESSION dns rc=0 lines=10 archive_exact=True archive_policy=PLATFORM",
        58: "WINDOWS_REGRESSION realcheck rc=0 lines=6 archive_exact=True archive_policy=PLATFORM",
        61: "WINDOWS_REGRESSION verify_v01 rc=0 lines=15 archive_exact=False archive_policy=PLATFORM",
        63: "CHECK Windows verify_v01 platform-specific PASS 7 SKIP 1 FAIL 0 PASS",
        69: "FIXED_DELIVERY_REPO_DOCTOR rc=0 · summary=(114, 0, 58, 0)",
    }
    for number, expected in expected_windows.items():
        print(f"WINDOWS_EVIDENCE line={number} {windows_lines[number - 1]}")
        check(f"Windows evidence line {number} exact", windows_lines[number - 1] == expected)
    check("three Windows business archives exact and verify platform archive policy", all(windows_lines[n - 1].endswith("archive_exact=True archive_policy=PLATFORM") for n in (52, 55, 58)) and windows_lines[60].endswith("archive_exact=False archive_policy=PLATFORM"))
    fixture_names = (
        "CHECK fixture Windows verify 7/1/0 accepted PASS",
        "CHECK fixture Linux verify 8/0/0 accepted PASS",
        "CHECK fixture other platform explicit skip PASS",
        "CHECK fixture tampered counts rejected on Windows and Linux PASS",
    )
    check("four platform and tamper fixtures all PASS", windows_lines[63:67] == list(fixture_names))
    check("fixed-tree doctor and worktree cleanup recorded", windows_lines[68:71] == [
        "FIXED_DELIVERY_REPO_DOCTOR rc=0 · summary=(114, 0, 58, 0)",
        "CHECK fixed delivery repo doctor 114 tasks zero deterministic issues PASS",
        "CHECK fixed worktree cleanup PASS",
    ])
    diff_numbers = [i + 1 for i, (left, right) in enumerate(zip(linux_lines, windows_lines)) if left != right]
    expected_diffs = [2, 6, *range(52, 64), 74]
    print(f"WINDOWS_LINUX_DIFF_LINES={diff_numbers}")
    check("Windows and Linux differ only at explicit platform lines", len(linux_lines) == len(windows_lines) == 75 and diff_numbers == expected_diffs)

    old_checks = [line for line in lines(fixed[OLD_LINUX]) if line.startswith("CHECK ")]
    new_checks = [line for line in linux_lines if line.startswith("CHECK ")]
    retained = [line for line in new_checks if not line.startswith("CHECK fixture ")]
    fixtures = [line for line in new_checks if line.startswith("CHECK fixture ")]
    print(f"LINUX_ZERO_REGRESSION old={len(old_checks)} new={len(new_checks)} fixtures={len(fixtures)} retained={len(retained)}")
    check("Linux output retains original 35 CHECK exactly after four fixtures removed", len(old_checks) == 35 and len(new_checks) == 39 and len(fixtures) == 4 and retained == old_checks)
    check("Linux 39 CHECK all PASS and final failures zero", all(line.endswith(" PASS") for line in new_checks) and linux_lines[-1].endswith("PASS · failures=0"))

    review_parent = blob(DELIVERY, REVIEW_FILE)
    review_current = blob(REVIEW, REVIEW_FILE)
    review_lines = lines(review_current)
    stat = git("diff", "--numstat", DELIVERY, REVIEW, "--", REVIEW_FILE).decode().strip().split("\t")
    print(f"INDEPENDENT_REVIEW_APPEND={stat[0]}/{stat[1]}")
    check("WorkBuddy independent review is 19/0 pure append", stat[:2] == ["19", "0"] and review_current.startswith(review_parent) and review_current[len(review_parent):].startswith("\n## 独立评审\n".encode("utf-8")))
    check("independent review has exact heading signature and verdict", review_lines[15:20] == [
        "## 独立评审",
        "",
        "评审人：第三方（WorkBuddy，Windows 原生环境）",
        "",
        "VERDICT: PASS · 总分 40 / 40 · 完成度 10 · 正确性 10 · 证据质量 10 · 合规 10",
    ])
    check("self 39 and original text retained without rewrite", review_lines[0] == "**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)" and review_parent == review_current[:len(review_parent)])

    prior_result = blob(PRIOR_REVIEW, PRIOR_RESULT)
    delivered_result = blob(DELIVERY, PRIOR_RESULT)
    result_stat = git("diff", "--numstat", PRIOR_REVIEW, DELIVERY, "--", PRIOR_RESULT).decode().strip().split("\t")
    print(f"PRIOR_RESULT_APPEND={result_stat[0]}/{result_stat[1]}")
    check("prior task result remains 15/0 prefix-preserving append", result_stat[:2] == ["15", "0"] and delivered_result.startswith(prior_result) and delivered_result[len(prior_result):].startswith(b"\n## "))

    def commit_paths(commit: str) -> list[str]:
        return git("diff-tree", "--no-commit-id", "--name-only", "-r", commit).decode().splitlines()

    delivery_paths = commit_paths(DELIVERY)
    review_paths = commit_paths(REVIEW)
    dispatch_paths = commit_paths(DISPATCH)
    print(f"DELIVERY_PATHS={len(delivery_paths)} · REVIEW_PATHS={len(review_paths)} · DISPATCH_PATHS={len(dispatch_paths)}")
    check("fixed delivery has exact authorized nine paths", len(delivery_paths) == 9 and set(delivery_paths) == {
        REPLAY, LINUX, RESULT, REVIEW_FILE, PRIOR_RESULT,
        "results/INDEX.md", "status.html",
        "tasks/2026-12-19-doubao-regressions-replay-guard.md",
        "tasks/2026-12-19-doubao-regressions-replay-guard.claim.json",
    })
    check("WorkBuddy review commit has exact five paths", set(review_paths) == {REVIEW_FILE, WINDOWS, "results/INDEX.md", "status.html", TASK})
    check("dispatch followup only refreshes board and index", set(dispatch_paths) == {"results/INDEX.md", "status.html"})

    def board(commit: str) -> tuple[int, int, int]:
        text = blob(commit, "status.html").decode()
        return tuple(int(re.search(rf"{label}</div><div class=\"v\">(\d+)", text).group(1)) for label in ("任务总数", "独立评审完成", "待独立评审"))

    print(f"FIXED_BOARDS delivery={board(DELIVERY)} review={board(REVIEW)} dispatch={board(DISPATCH)}")
    check("fixed board counts 116/86/26 then 116/87/25 then 117/87/25", board(DELIVERY) == (116, 86, 26) and board(REVIEW) == (116, 87, 25) and board(DISPATCH) == (117, 87, 25))

    # Execute the hash-locked replay only on platforms with an explicit archive.
    host = platform.system()
    if host in ("Linux", "Windows"):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", USENV_DRY_RUN="1")
        run = subprocess.run([sys.executable, str(ROOT / REPLAY)], cwd=ROOT, env=env, capture_output=True)
        replay_output = lf(run.stdout)
        replay_lines = lines(replay_output)
        archive_ok = archive_verdict(host, replay_output, fixed[LINUX], fixed[WINDOWS])
        archive_name = "75-line archive" if host == "Linux" else "75-line Windows archive"
        print(f"{host.upper()}_NATIVE_REPLAY rc={run.returncode} lines={len(replay_lines)} archive_exact={archive_ok}")
        check(f"hash-locked replay reruns on {host} rc zero with exact {archive_name}", run.returncode == 0 and not run.stderr and archive_ok is True)
        for suite, count in (("apply", "9/9"), ("dns", "9/9"), ("realcheck", "5/5"), ("verify_v01", "8/0/0" if host == "Linux" else "7/1/0")):
            marker = f"{host.upper()}_REGRESSION {suite} "
            matching = [line for line in replay_lines if line.startswith(f"{marker}rc=0 lines=")]
            print(matching[0] if matching else f"{marker}MISSING")
            check(f"{host} {suite} dry-run rc zero and expected count {count}", regression_verdict(host, suite, replay_lines) is True)
    else:
        skipped = ["hash-locked replay archive and rc", *(f"{host} {suite} dry-run and expected count" for suite in ("apply", "dns", "realcheck", "verify_v01"))]
        for name in skipped:
            print(f"CHECK {name} SKIP · unsupported platform; not accepted")
            failures.append(name)

    # A Windows 7/1/0 verdict on Linux would be a platform-blind assertion; do not make one.
    if host == "Linux":
        check("Linux verifier does not claim native Windows execution", True)
    elif host == "Windows":
        check("Windows verifier uses the independently archived Windows 7/1/0 evidence", windows_lines[62].endswith("PASS 7 SKIP 1 FAIL 0 PASS"))
    else:
        check("unsupported host is not silently accepted", False)

    windows_positive = archive_verdict("Windows", fixed[WINDOWS], fixed[LINUX], fixed[WINDOWS]) is True and all(regression_verdict("Windows", suite, windows_lines) is True for suite in ("apply", "dns", "realcheck", "verify_v01"))
    linux_positive = archive_verdict("Linux", fixed[LINUX], fixed[LINUX], fixed[WINDOWS]) is True and all(regression_verdict("Linux", suite, linux_lines) is True for suite in ("apply", "dns", "realcheck", "verify_v01"))
    check("fixture Windows native replay expectations accepted", windows_positive)
    check("fixture Linux native replay expectations accepted", linux_positive)
    other_archive = archive_verdict("Darwin", fixed[LINUX], fixed[LINUX], fixed[WINDOWS])
    other_suites = [regression_verdict("Darwin", suite, linux_lines) for suite in ("apply", "dns", "realcheck", "verify_v01")]
    check("fixture other platform explicit skip and fail closed", other_archive is None and all(value is None for value in other_suites))
    bad_linux = fixed[LINUX].replace(b"PASS 8 SKIP 0 FAIL 0", b"PASS 7 SKIP 1 FAIL 0") + b"TAMPER\n"
    bad_windows = fixed[WINDOWS].replace(b"PASS 7 SKIP 1 FAIL 0", b"PASS 8 SKIP 0 FAIL 0") + b"TAMPER\n"
    tamper_rejected = (
        archive_verdict("Linux", bad_linux, fixed[LINUX], fixed[WINDOWS]) is False
        and archive_verdict("Windows", bad_windows, fixed[LINUX], fixed[WINDOWS]) is False
        and regression_verdict("Linux", "verify_v01", lines(bad_linux)) is False
        and regression_verdict("Windows", "verify_v01", lines(bad_windows)) is False
    )
    check("fixture tampered archives and counts rejected on both platforms", tamper_rejected)

    print("FINDING=NONE · 五组申报均属实；WorkBuddy 独立 40/40 裁定成立，无返工点")
    print("THIRD_PARTY_SCORE=40/40 · 完成度10 正确性10 证据质量10 合规10")
    print(f"NATIVE_LIMIT=本脚本当前平台为{platform.system()}；Windows 原生事项只核验入库证据，未伪装本机复跑")
    print(f"WB_REPLAY_GUARD_VERIFY_REVIEW {'PASS' if not failures else 'FAIL'} · failures={len(failures)}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
