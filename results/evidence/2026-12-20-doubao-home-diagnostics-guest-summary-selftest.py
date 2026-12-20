#!/usr/bin/env python3
"""诊断摘要与 LF_ONLY 返工只读/临时副本核验；不执行真实网络或系统命令。"""
from __future__ import annotations

import ast
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
BASELINE = "a462a64"
DIAG = "us-env/us_env/diagnostics.py"
VERIFIER = "results/evidence/2026-12-20-doubao-home-guest-exit-verify-verify.py"
sys.path.insert(0, str(ROOT / "us-env"))
from us_env import diagnostics as diagnostics  # noqa: E402
from us_env import home_isolation as home  # noqa: E402

checks: list[tuple[str, bool]] = []
TOTAL = 10


def check(name: str, condition: bool) -> None:
    checks.append((name, bool(condition)))
    print(f"CHECK [{len(checks):02d}/{TOTAL}] {name}={'PASS' if condition else 'FAIL'}")


def git_bytes(revision: str, relative: str) -> bytes:
    proc = subprocess.run(
        ["git", "-C", str(ROOT), "show", f"{revision}:{relative}"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False, timeout=30,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"GIT_SHOW_FAILED:{relative}")
    return proc.stdout


def normalized(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def function_hashes(text: str) -> dict[str, str]:
    lines = text.splitlines()
    values = {}
    for node in ast.parse(text).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            raw = "\n".join(lines[node.lineno - 1:node.end_lineno]).encode("utf-8")
            values[node.name] = hashlib.sha256(raw).hexdigest()
    return values


def verifier_checks(text: str) -> list[tuple[str, str]]:
    values = []
    for node in ast.walk(ast.parse(text)):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == "check" and len(node.args) == 2
                and isinstance(node.args[0], ast.Constant)):
            values.append((node.lineno, str(node.args[0].value),
                           ast.dump(node.args[1], include_attributes=False)))
    return [(name, expression) for _, name, expression in sorted(values)]


def protected_values(text: str) -> dict[str, str]:
    for node in ast.walk(ast.parse(text)):
        if (isinstance(node, ast.Assign)
                and any(isinstance(target, ast.Name) and target.id == "protected" for target in node.targets)):
            return ast.literal_eval(node.value)
    raise AssertionError("PROTECTED_DICT_NOT_FOUND")


def crlf_replay() -> tuple[bool, int, str]:
    """在本地临时 clone 转换工作树为 CRLF；原仓库与 HEAD blob 均不改写。"""
    with tempfile.TemporaryDirectory(prefix="doubao-diagnostics-crlf-") as temporary:
        clone = Path(temporary) / "repo"
        proc = subprocess.run(
            ["git", "clone", "--no-local", "--quiet", str(ROOT), str(clone)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False, timeout=120,
        )
        if proc.returncode != 0:
            return False, 0, proc.stderr.decode("utf-8", errors="replace")
        for relative in (DIAG, VERIFIER):
            destination = clone / relative
            shutil.copyfile(ROOT / relative, destination)
        converted = 0
        for path in clone.rglob("*"):
            if not path.is_file() or ".git" in path.parts:
                continue
            if path.suffix.lower() not in {".py", ".md", ".txt", ".html", ".json", ".yml", ".yaml"}:
                continue
            raw = normalized(path.read_bytes())
            path.write_bytes(raw.replace(b"\n", b"\r\n"))
            converted += 1
        env = os.environ.copy()
        env.update({"PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1", "USENV_DRY_RUN": "1", "USENV_PROBE_LIVE": "0"})
        replay = subprocess.run(
            [sys.executable, str(clone / VERIFIER)], cwd=temporary, env=env,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False, timeout=180,
        )
        output = replay.stdout.decode("utf-8", errors="replace")
        raw_crlf_present = b"\r\n" in (clone / DIAG).read_bytes() and b"\r\n" in (clone / VERIFIER).read_bytes()
        ok = (replay.returncode == 0 and converted > 0 and raw_crlf_present
              and "VERIFY [36/37] LF_ONLY_DELIVERY_TEXT=PASS" in output
              and "VERIFY_SUMMARY=37/37 PASS · failures=0" in output)
        return ok, converted, output


def main() -> int:
    old_diag = git_bytes(BASELINE, DIAG).decode("utf-8")
    new_diag = (ROOT / DIAG).read_text(encoding="utf-8")
    old_functions = function_hashes(old_diag)
    new_functions = function_hashes(new_diag)
    changed = {name for name in old_functions.keys() & new_functions.keys()
               if old_functions[name] != new_functions[name]}
    check("DIAGNOSTICS_ONLY_TWO_FUNCTIONS_CHANGED",
          changed == {"_home_isolation_summary", "_selftest"}
          and old_functions.keys() == new_functions.keys())
    check("COLLECT_AND_DOCTOR_RULES_BYTE_IDENTICAL",
          old_functions["collect"] == new_functions["collect"]
          and old_functions["doctor"] == new_functions["doctor"])

    original_status = home.status
    synthetic = {
        "guest_network_verified": True,
        "guest_network_source": "sandboxie_start",
        "guest_host_source": "core_apply_live_geo",
        "guest_network_checks": {"exit_ip": True, "dns_proxy": True},
    }
    try:
        home.status = lambda: synthetic
        summary = diagnostics._home_isolation_summary()
        synthetic["guest_network_checks"]["exit_ip"] = False
        check("SUMMARY_FOUR_FIELDS_AND_DEFENSIVE_COPY",
              summary["guest_network_verified"] is True
              and summary["guest_network_source"] == "sandboxie_start"
              and summary["guest_host_source"] == "core_apply_live_geo"
              and summary["guest_network_checks"] == {"exit_ip": True, "dns_proxy": True})
        home.status = lambda: (_ for _ in ()).throw(OSError("private status"))
        fallback = diagnostics._home_isolation_summary()
        check("SUMMARY_EXCEPTION_DEFAULTS_COMPLETE",
              fallback["available"] is False
              and fallback["guest_network_verified"] is False
              and fallback["guest_network_source"] == "NONE"
              and fallback["guest_host_source"] == "NONE"
              and fallback["guest_network_checks"] == {}
              and "private status" not in str(fallback))
    finally:
        home.status = original_status

    old_verifier = git_bytes(BASELINE, VERIFIER).decode("utf-8")
    new_verifier = (ROOT / VERIFIER).read_text(encoding="utf-8")
    old_checks = verifier_checks(old_verifier)
    new_checks = verifier_checks(new_verifier)
    check("VERIFIER_26_STATIC_NAMES_AND_11_LOOP_LABELS_UNCHANGED",
          len(old_checks) == len(new_checks) == 26
          and [name for name, _ in old_checks] == [name for name, _ in new_checks]
          and old_verifier.count('check(label + "_PROTECTED_HASH"') == 2
          and new_verifier.count('check(label + "_PROTECTED_HASH"') == 2
          and 'zip(("APPLY", "GUI", "DIAGNOSTICS", "DESIGN"), ordered[:4])' in new_verifier
          and 'ordered[4:]' in new_verifier)
    old_other = [(name, expr) for name, expr in old_checks if name != "LF_ONLY_DELIVERY_TEXT"]
    new_other = [(name, expr) for name, expr in new_checks if name != "LF_ONLY_DELIVERY_TEXT"]
    check("OTHER_36_CHECK_EXPRESSIONS_AST_IDENTICAL", old_other == new_other)

    old_protected = protected_values(old_verifier)
    new_protected = protected_values(new_verifier)
    changed_protected = {key for key in old_protected.keys() & new_protected.keys()
                         if old_protected[key] != new_protected[key]}
    check("ONLY_TWO_AUTHORIZED_BASELINE_HASHES_ADVANCED",
          old_protected.keys() == new_protected.keys()
          and changed_protected == {DIAG, "agent-hub/MESSAGE_TO_DOUBAO.md"})
    check("GIT_SHOW_EXPLICITLY_LOCATES_REPOSITORY",
          '["git", "-C", str(ROOT), "show", f"HEAD:{relative}"]' in new_verifier
          and "def committed_blob(path):" in new_verifier)

    replay_ok, converted, replay_output = crlf_replay()
    print(f"CRLF_WORKTREE_CONVERTED_FILES={converted}")
    print("== BEGIN CRLF REPLAY VERIFIER OUTPUT ==")
    print(replay_output, end="" if replay_output.endswith("\n") else "\n")
    print("== END CRLF REPLAY VERIFIER OUTPUT ==")
    check("CRLF_WORKTREE_REPLAY_37_PASS", replay_ok)
    check("CRLF_REPLAY_ACTUALLY_REWROTE_TEMP_WORKTREE",
          converted > 0 and "VERIFY [36/37] LF_ONLY_DELIVERY_TEXT=PASS" in replay_output)

    passed = sum(value for _, value in checks)
    print(f"DIAGNOSTICS_GUEST_SUMMARY_SUMMARY={passed}/{TOTAL} PASS · failures={TOTAL-passed}")
    print(f"ACTUAL_REPLAY_PLATFORM={sys.platform}")
    print("WINDOWS_NATIVE_EXECUTED=False")
    print("OFFLINE_BOUNDARY=仅本地git对象、合成状态与临时clone；零真实网络/代理/Sandboxie/系统修改；原仓库工作树不由CRLF重放改写")
    return 0 if passed == TOTAL and len(checks) == TOTAL else 1


if __name__ == "__main__":
    raise SystemExit(main())
