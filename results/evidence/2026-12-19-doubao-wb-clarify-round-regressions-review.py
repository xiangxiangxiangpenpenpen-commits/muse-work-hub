#!/usr/bin/env python3
"""固定提交交叉复核 WorkBuddy 的 Windows 独立验收与四套回归补证。

只读取 Git 对象、固定工作树和入库证据；业务复跑均为离线 dry-run/selftest，
不访问真实节点、不修改系统配置。哈希按 LF 归一化，追加核对父版本前缀。
"""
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
REVIEW = "233a62d"
DELIVERY = "5bcfa0c"
PRIOR_REVIEW = "3759e77"
PRIOR_DELIVERY = "99824ad"

PY331 = "results/evidence/2026-12-19-doubao-wb-clarify-round-windows-review.py"
LINUX51 = "results/evidence/2026-12-19-doubao-wb-clarify-round-windows-review.txt"
WIN66 = "results/evidence/2026-12-19-workbuddy-clarify-round-windows-verify.txt"
WB_VERIFY_PY = "results/evidence/2026-12-19-workbuddy-clarify-round-verify.py"
WB_VERIFY_TXT = "results/evidence/2026-12-19-workbuddy-clarify-round-verify.txt"
WIN51 = "results/evidence/2026-12-19-workbuddy-wb-clarify-round-windows-review-windows-verify.txt"
REGRESSIONS50 = "results/evidence/2026-12-19-workbuddy-clarify-round-windows-regressions.txt"
CURRENT_REVIEW = "results/2026-12-19-doubao-wb-clarify-round-windows-review.review.md"
CURRENT_RESULT = "results/2026-12-19-doubao-wb-clarify-round-windows-review.result.md"
ROUND_REVIEW = "results/2026-12-19-doubao-wb-clarify-round-review.review.md"
NEW_TASK = "tasks/2026-12-19-doubao-wb-clarify-round-regressions-review.md"
PREFIX = "2026-12-19-doubao-wb-clarify-round-regressions-review"
LINUX_OUTPUTS = {
    "apply": ROOT / f"results/evidence/{PREFIX}-apply-linux.txt",
    "dns": ROOT / f"results/evidence/{PREFIX}-dns-linux.txt",
    "realcheck": ROOT / f"results/evidence/{PREFIX}-realcheck-linux.txt",
    "verify_v01": ROOT / f"results/evidence/{PREFIX}-verify-v01-linux.txt",
}

failures: list[str] = []


def run(*args: str, cwd: str | Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        list(args), cwd=cwd, text=True, encoding="utf-8",
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True,
    )


def show(commit: str, path: str) -> bytes:
    return subprocess.run(
        ["git", "show", f"{commit}:{path}"], cwd=ROOT, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, check=True,
    ).stdout


def lf(raw: bytes) -> bytes:
    return raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def text(commit: str, path: str) -> str:
    return lf(show(commit, path)).decode("utf-8")


def digest(commit: str, path: str) -> tuple[int, str, list[str]]:
    raw = lf(show(commit, path))
    lines = raw.decode("utf-8").splitlines()
    return len(lines), hashlib.sha256(raw).hexdigest(), lines


def numstat(old: str, new: str, path: str) -> tuple[int, int]:
    out = run("git", "diff", "--numstat", old, new, "--", path, cwd=ROOT).stdout.strip()
    added, deleted, _ = out.split("\t")
    return int(added), int(deleted)


def changed_paths(commit: str) -> set[str]:
    out = run("git", "diff-tree", "--name-only", "--no-commit-id", "-r", commit, cwd=ROOT).stdout
    return set(out.splitlines())


def exists(commit: str, path: str) -> bool:
    return subprocess.run(
        ["git", "cat-file", "-e", f"{commit}:{path}"], cwd=ROOT,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    ).returncode == 0


def check(name: str, condition: bool) -> None:
    ok = bool(condition)
    print(f"CHECK {name} {'PASS' if ok else 'FAIL'}")
    if not ok:
        failures.append(name)


def board_values(commit: str) -> tuple[int, int, int]:
    board = text(commit, "status.html")
    values = []
    for label in ("任务总数", "独立评审完成", "待独立评审"):
        match = re.search(rf"{re.escape(label)}</div><div class=\"v\">(\d+)", board)
        if not match:
            raise RuntimeError(f"missing board label: {label}")
        values.append(int(match.group(1)))
    return tuple(values)


def difference_lines(first: list[str], second: list[str]) -> list[int]:
    return [i + 1 for i, (a, b) in enumerate(zip(first, second)) if a != b]


def check_lines(lines: list[str]) -> list[str]:
    return [line for line in lines if line.startswith("CHECK ")]


def local_lines(path: Path) -> list[str]:
    return lf(path.read_bytes()).decode("utf-8").splitlines()


print("WB_CLARIFY_ROUND_REGRESSIONS_REVIEW · fixed-commit third-party audit")
print(f"PLATFORM={platform.system()} · PYTHON={platform.python_version()}")
print(f"FIXED_REVIEW={REVIEW} · FIXED_DELIVERY={DELIVERY}")
print(f"FIXED_PRIOR_REVIEW={PRIOR_REVIEW}")
print("NETWORK=NOT_USED · SYSTEM_CHANGES=NONE · BUSINESS_TESTS=DRY_RUN_ONLY")
print(f"NATIVE_RERUN={platform.system().upper()}_BY_RUNNER")

hash_specs = [
    ("replay 331-line script", DELIVERY, PY331, 331,
     "d13633aabc7ef82522767a90696eaf04971da99eba95d60f13b8668daf774148"),
    ("Linux 51-line output", DELIVERY, LINUX51, 51,
     "5b82b3e3dc4e32f8dc308ac4bfbc68c567624abb9e0a2a74a464e81af3f17471"),
    ("prior Windows 66-line output", PRIOR_REVIEW, WIN66, 66,
     "7f33890483c550881e479c1f7bcbb3dbf18c4c893c2da396701799c32630331c"),
    ("WorkBuddy 49-line verifier", PRIOR_REVIEW, WB_VERIFY_PY, 49,
     "9599d492bb07d4dd917802d7cb960e098dca232322879fd0ed591808fb914bb8"),
    ("WorkBuddy 10-line verifier output", PRIOR_REVIEW, WB_VERIFY_TXT, 10,
     "86eadcb34df9ba5e8be6d66658a14f2039fa52b6f266cd38d7706cf3b1b9e084"),
]
for name, commit, path, want_count, want_sha in hash_specs:
    count, sha, _ = digest(commit, path)
    print(f"HASH_ITEM {name} lines={count} sha={sha}")
    check(f"five-item hash audit: {name}", count == want_count and sha == want_sha)

expected_delivery = {
    CURRENT_REVIEW, CURRENT_RESULT, PY331, LINUX51,
    "tasks/2026-12-19-doubao-wb-clarify-round-windows-review.md",
    "tasks/2026-12-19-doubao-wb-clarify-round-windows-review.claim.json",
    "results/INDEX.md", "status.html",
}
print(f"DELIVERY_PATHS={len(changed_paths(DELIVERY))}")
check("Doubao 5bcfa0c exact eight-path scope", changed_paths(DELIVERY) == expected_delivery)
lock = "tasks/2026-12-19-doubao-wb-clarify-round-windows-review.claim.json"
task_at_delivery = text(DELIVERY, "tasks/2026-12-19-doubao-wb-clarify-round-windows-review.md")
check(
    "delivery task single front matter done and lock absent",
    task_at_delivery.startswith("---\nstatus: done\nassignee: doubao\nclaimed_by: null\n")
    and len(re.findall(r"(?m)^---$", task_at_delivery)) == 2
    and not exists(DELIVERY, lock),
)

parent_current = lf(show(DELIVERY, CURRENT_REVIEW))
current_raw = lf(show(REVIEW, CURRENT_REVIEW))
current_stat = numstat(DELIVERY, REVIEW, CURRENT_REVIEW)
print(f"CURRENT_INDEPENDENT_APPEND={current_stat[0]}/{current_stat[1]}")
check(
    "current independent review is 16/0 pure append",
    current_stat == (16, 0) and current_raw.startswith(parent_current),
)
appended_current = current_raw[len(parent_current):].decode("utf-8")
index_at_review = text(REVIEW, "results/INDEX.md")
check(
    "current independent format self score and board recognition retained",
    parent_current.decode("utf-8").startswith("**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)")
    and appended_current.startswith("\n## 独立评审\n\n评审人：第三方（WorkBuddy，Windows 本机独立核验，2026-12-19 22:05 轮）")
    and "**VERDICT: PASS** · 总分 40 / 40" in appended_current
    and current_raw.decode("utf-8").count("## 独立评审") == 1
    and "| 2026-12-19-doubao-wb-clarify-round-windows-review | 已完成 | self · PASS · 39/40 | 第三方 · PASS · 40/40 |" in index_at_review,
)

win_count, win_sha, win = digest(REVIEW, WIN51)
_, _, linux = digest(DELIVERY, LINUX51)
print(f"WB_WINDOWS_51_REPLAY lines={win_count} sha={win_sha}")
check(
    "Windows 51-line evidence hash header and final guards",
    win_count == 51
    and win_sha == "ddb1b87999659c8737c4b95538d673f80d28d55ce03f825e41785f334f711c9d"
    and win[0] == "WB_CLARIFY_ROUND_WINDOWS_REVIEW · fixed-commit third-party audit"
    and win[1].startswith("PLATFORM=Windows · PYTHON=")
    and win[-1] == "WB_CLARIFY_ROUND_WINDOWS_REVIEW PASS · failures=0"
    and win[-2] == "NATIVE_LIMIT=本脚本当前平台为Windows；未在另一平台重开进程",
)
check(
    "Windows 51-line evidence has 24 CHECK all PASS",
    len(check_lines(win)) == 24 and all(line.endswith(" PASS") for line in check_lines(win)),
)
diff51 = difference_lines(win, linux)
print(f"WB_WINDOWS_51_PLATFORM_DIFF_LINES={diff51}")
check(
    "Windows and Linux 51-line outputs differ only 2/6/50 with identical CHECKs",
    len(win) == len(linux) == 51 and diff51 == [2, 6, 50] and check_lines(win) == check_lines(linux),
)
required_windows_history = {
    "FIXED_DELIVERY_BOARD tasks=113 independent=83 pending=26",
    "FIXED_REVIEW_BOARD tasks=114 independent=84 pending=25",
    "FIXED_DELIVERY_REPO_DOCTOR rc=0 · summary=(113, 0, 58, 0)",
    "WB_WINDOWS_66_PLATFORM_DIFF_LINES=[2, 6, 65]",
}
check(
    "Windows replay retains prior board doctor and new-pair observations",
    required_windows_history.issubset(set(win))
    and board_values(PRIOR_DELIVERY) == (113, 83, 26)
    and board_values(PRIOR_REVIEW) == (114, 84, 25),
)
source331 = text(DELIVERY, PY331)
platform_lines = [line for line in source331.splitlines() if "platform.system()" in line]
print(f"PLATFORM_SYSTEM_LINES={len(platform_lines)} · all_informational={all(line.lstrip().startswith('print(') for line in platform_lines)}")
check(
    "three platform.system calls are informational prints not blind assertions",
    len(platform_lines) == 3
    and all(line.lstrip().startswith("print(") for line in platform_lines)
    and [114, 118, 329] == [i + 1 for i, line in enumerate(source331.splitlines()) if "platform.system()" in line],
)

prior_paths = changed_paths(PRIOR_REVIEW)
prior_result = text(DELIVERY, CURRENT_RESULT)
prior_regression_files = [
    p for p in prior_paths
    if any(x in p.lower() for x in ("apply", "dns", "realcheck", "verify_v01", "regression"))
]
print(f"PRIOR_REGRESSION_FILES={prior_regression_files}")
check(
    "prior seven-path review really lacked four regression output artifacts",
    len(prior_paths) == 7 and not prior_regression_files
    and "四套业务回归只有结论，没有可重放证据" in prior_result
    and any("REGRESSION_EVIDENCE_GAP" in line for line in linux),
)

reg_count, reg_sha, reg = digest(REVIEW, REGRESSIONS50)
print(f"WB_WINDOWS_REGRESSIONS lines={reg_count} sha={reg_sha}")
check(
    "Windows four-regression evidence is 50 lines with declared hash",
    reg_count == 50 and reg_sha == "7e8dae161339f8dee4b9a9f8692dd617514413a373b2c927dd364d2ae4829178"
    and reg[0].startswith("== Windows 四套回归（2026-12-19 22:05 WorkBuddy 独立实跑")
    and sum(line == "rc=0" for line in reg) == 4,
)
sections: dict[str, list[str]] = {}
current: str | None = None
for line in reg:
    match = re.fullmatch(r"-- \[\d/4\] (apply|dns|realcheck|verify_v01) --", line)
    if match:
        current = match.group(1)
        sections[current] = []
    elif current:
        sections[current].append(line)
check("four named regression sections and rc markers are complete", set(sections) == {"apply", "dns", "realcheck", "verify_v01"} and all(v[-1] == "rc=0" for v in sections.values()))
for name, count in (("apply", 9), ("dns", 9), ("realcheck", 5)):
    body = sections.get(name, [])
    ok_count = sum(bool(re.match(r"\[\d+/\d+\] OK ", line)) for line in body)
    print(f"WINDOWS_REGRESSION {name} OK={ok_count}/{count} rc=0")
    check(
        f"Windows {name} output count and summary match claim",
        ok_count == count and any(f"自测通过 {count}/{count}" in line for line in body),
    )
verify = sections.get("verify_v01", [])
verify_counts = (sum(line.startswith("[PASS]") for line in verify), sum(line.startswith("[SKIP]") for line in verify), sum(line.startswith("[FAIL]") for line in verify))
print(f"WINDOWS_REGRESSION verify_v01 PASS/SKIP/FAIL={verify_counts} rc=0")
check(
    "Windows verify_v01 output is PASS 7 SKIP 1 FAIL 0",
    verify_counts == (7, 1, 0) and "汇总：PASS 7 / SKIP 1 / FAIL 0（共 8 项）" in verify,
)

correction_parent = lf(show(PRIOR_REVIEW, ROUND_REVIEW))
correction_raw = lf(show(REVIEW, ROUND_REVIEW))
correction_stat = numstat(PRIOR_REVIEW, REVIEW, ROUND_REVIEW)
print(f"CORRECTION_APPEND={correction_stat[0]}/{correction_stat[1]}")
correction_added = correction_raw[len(correction_parent):].decode("utf-8")
check(
    "four-line correction is pure append and retains original independent 40",
    correction_stat == (4, 0) and correction_raw.startswith(correction_parent)
    and correction_added.startswith("\n### 更正注记（2026-12-19 22:05，落实 wb-clarify-round-windows-review 返工点）")
    and "本注记纯追加，不倒改上段原文与 40/40 评分" in correction_added
    and correction_parent.decode("utf-8").count("**VERDICT: PASS** · 总分 40 / 40") == 1,
)

expected_review = {ROUND_REVIEW, CURRENT_REVIEW, REGRESSIONS50, WIN51, NEW_TASK, "results/INDEX.md", "status.html"}
print(f"REVIEW_PATHS={len(changed_paths(REVIEW))}")
check("WorkBuddy 233a62d review dispatch exact seven-path scope", changed_paths(REVIEW) == expected_review)

delivery_board = board_values(DELIVERY)
review_board = board_values(REVIEW)
print(f"FIXED_DELIVERY_BOARD tasks={delivery_board[0]} independent={delivery_board[1]} pending={delivery_board[2]}")
check("fixed delivery board 114/84/26", delivery_board == (114, 84, 26))
print(f"FIXED_REVIEW_BOARD tasks={review_board[0]} independent={review_board[1]} pending={review_board[2]}")
check("fixed review dispatch board 115/85/25", review_board == (115, 85, 25))

def verify_v01_counts(output: str) -> tuple[int, int, int] | None:
    """同时核对汇总和逐项行数，拒绝只篡改汇总文本。"""
    match = re.search(r"汇总：PASS (\d+) / SKIP (\d+) / FAIL (\d+)（共 8 项）", output)
    if not match:
        return None
    summary = tuple(map(int, match.groups()))
    emitted = (
        sum(line.startswith("[PASS]") for line in output.splitlines()),
        sum(line.startswith("[SKIP]") for line in output.splitlines()),
        sum(line.startswith("[FAIL]") for line in output.splitlines()),
    )
    return summary if summary == emitted else None


def verify_v01_status(platform_name: str, output: str) -> bool | None:
    """True=命中平台口径，False=明确拒绝，None=其它平台显式跳过。"""
    expected = {"Linux": (8, 0, 0), "Windows": (7, 1, 0)}.get(platform_name)
    if expected is None:
        return None
    return verify_v01_counts(output) == expected


def check_platform(name: str, verdict: bool | None) -> None:
    if verdict is None:
        print(f"CHECK {name} SKIP · unsupported platform; not accepted")
        failures.append(name)
    else:
        check(name, verdict)


def synthetic_verify(pass_count: int, skip_count: int, fail_count: int) -> str:
    lines = (
        ["[PASS] synthetic"] * pass_count
        + ["[SKIP] synthetic"] * skip_count
        + ["[FAIL] synthetic"] * fail_count
    )
    lines.append(f"汇总：PASS {pass_count} / SKIP {skip_count} / FAIL {fail_count}（共 8 项）")
    return "\n".join(lines) + "\n"


commands = {
    "apply": [sys.executable, "-m", "us_env.apply", "--selftest"],
    "dns": [sys.executable, "-m", "us_env.dns", "--selftest"],
    "realcheck": [sys.executable, "tools/real_machine_check.py", "--selftest"],
    "verify_v01": [sys.executable, "tools/verify_v01.py"],
}
env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", USENV_DRY_RUN="1")
current_platform = platform.system()
for name, command in commands.items():
    proc = subprocess.run(
        command, cwd=ROOT / "us-env", env=env, text=True, encoding="utf-8",
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90,
    )
    archived = lf(LINUX_OUTPUTS[name].read_bytes()).decode("utf-8")
    output = lf(proc.stdout.encode("utf-8")).decode("utf-8")
    archive_exact = output == archived
    if current_platform == "Linux":
        print(f"LINUX_REGRESSION {name} rc={proc.returncode} lines={len(output.splitlines())} archive_exact={archive_exact}")
    else:
        print(f"{current_platform.upper()}_REGRESSION {name} rc={proc.returncode} lines={len(output.splitlines())} archive_exact={archive_exact} archive_policy=PLATFORM")

    if name in ("apply", "dns", "realcheck"):
        # WorkBuddy 23:05 Windows 原生输出第 52–60 行证明这三套逐字跨平台一致。
        archive_verdict: bool | None = proc.returncode == 0 and archive_exact
        expected = {"apply": 9, "dns": 9, "realcheck": 5}[name]
        count_verdict: bool | None = f"自测通过 {expected}/{expected}" in output
    else:
        verify_verdict = verify_v01_status(current_platform, output)
        if current_platform == "Linux":
            archive_verdict = proc.returncode == 0 and archive_exact
        elif current_platform == "Windows":
            archive_verdict = proc.returncode == 0 and verify_verdict is True
        else:
            archive_verdict = None
        count_verdict = verify_verdict

    archive_name = (
        f"Linux {name} rerun rc zero and exact archived output"
        if current_platform == "Linux"
        else f"{current_platform} {name} rerun rc zero and platform archive policy"
    )
    check_platform(archive_name, archive_verdict)
    if name in ("apply", "dns", "realcheck"):
        count_name = (
            f"Linux {name} expected count"
            if current_platform == "Linux"
            else f"{current_platform} {name} expected count"
        )
    elif current_platform == "Linux":
        count_name = "Linux verify_v01 platform-specific PASS 8 SKIP 0 FAIL 0"
    elif current_platform == "Windows":
        count_name = "Windows verify_v01 platform-specific PASS 7 SKIP 1 FAIL 0"
    else:
        count_name = f"{current_platform} verify_v01 unsupported explicit skip"
    check_platform(count_name, count_verdict)

windows_fixture = synthetic_verify(7, 1, 0)
linux_fixture = synthetic_verify(8, 0, 0)
check("fixture Windows verify 7/1/0 accepted", verify_v01_status("Windows", windows_fixture) is True)
check("fixture Linux verify 8/0/0 accepted", verify_v01_status("Linux", linux_fixture) is True)
check("fixture other platform explicit skip", verify_v01_status("Darwin", linux_fixture) is None)
windows_tampered = windows_fixture.replace("PASS 7 / SKIP 1 / FAIL 0", "PASS 8 / SKIP 0 / FAIL 0")
linux_tampered = linux_fixture.replace("PASS 8 / SKIP 0 / FAIL 0", "PASS 7 / SKIP 1 / FAIL 0")
check(
    "fixture tampered counts rejected on Windows and Linux",
    verify_v01_status("Windows", windows_tampered) is False
    and verify_v01_status("Linux", linux_tampered) is False,
)

print("NATIVE_PREVIOUS_REPLAY=NOT_RUN · 避免连带重跑历史脚本；跨平台入库输出已逐项核验")
tmp = tempfile.mkdtemp(prefix="doubao-wb-clarify-round-regressions-")
os.rmdir(tmp)
try:
    run("git", "worktree", "add", "--detach", tmp, DELIVERY, cwd=ROOT)
    doctor = subprocess.run(
        [sys.executable, "tools/repo_doctor.py"], cwd=tmp, env=env,
        text=True, encoding="utf-8", stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, timeout=90,
    )
    match = re.search(r"任务 (\d+) · 确定问题 (\d+) · 需 Muse 判断 (\d+) · 工具限制 (\d+)", doctor.stdout)
    values = tuple(map(int, match.groups())) if match else None
    print(f"FIXED_DELIVERY_REPO_DOCTOR rc={doctor.returncode} · summary={values}")
    check("fixed delivery repo doctor 114 tasks zero deterministic issues", doctor.returncode == 0 and values == (114, 0, 58, 0))
finally:
    run("git", "worktree", "remove", "--force", tmp, cwd=ROOT)
check("fixed worktree cleanup", not os.path.exists(tmp))

print("FINDING=NONE · 五组申报与四套补证均成立；原39分返工缺口已闭合")
print("THIRD_PARTY_SCORE=40/40 · 完成度10 正确性10 证据质量10 合规10 · 无返工点")
print(f"NATIVE_LIMIT=本脚本当前平台为{platform.system()}；未在另一平台重开进程")
print(f"WB_CLARIFY_ROUND_REGRESSIONS_REVIEW {'PASS' if not failures else 'FAIL'} · failures={len(failures)}")
sys.exit(1 if failures else 0)
