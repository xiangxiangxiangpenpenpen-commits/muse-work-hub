#!/usr/bin/env python3
"""home-diagnostics-hardening 离线独立探针；只用合成状态与本地 git 对象。"""
from __future__ import annotations

import ast
from collections import UserDict
from collections.abc import Mapping
from contextlib import contextmanager
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "us-env"))
from us_env import diagnostics  # noqa: E402
from us_env import home_isolation  # noqa: E402

BASELINE = "5306442"
VERIFY_REL = "results/evidence/2026-12-20-doubao-home-guest-exit-verify-verify.py"
DIAGNOSTICS_REL = "us-env/us_env/diagnostics.py"
MESSAGE_REL = "agent-hub/MESSAGE_TO_DOUBAO.md"
checks: list[tuple[str, bool, str]] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    checks.append((name, bool(condition), detail))
    print(f"CHECK [{len(checks):02d}] {name}={'PASS' if condition else 'FAIL'}"
          + (f" :: {detail}" if detail else ""))


def committed(path: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(ROOT), "show", f"{BASELINE}:{path}"],
        check=True, capture_output=True, text=True, encoding="utf-8", timeout=30,
    )
    return proc.stdout


def function_node(source: str, name: str) -> ast.FunctionDef:
    return next(node for node in ast.parse(source).body
                if isinstance(node, ast.FunctionDef) and node.name == name)


def assignment(source: str, name: str) -> ast.AST:
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(isinstance(target, ast.Name) and target.id == name for target in targets):
                return node.value
    raise AssertionError(f"missing assignment: {name}")


def check_calls(source: str) -> list[str]:
    main = function_node(source, "main")
    return [ast.dump(node.value, include_attributes=False)
            for node in ast.walk(main)
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
            and isinstance(node.value.func, ast.Name) and node.value.func.id == "check"]


def is_subsequence(old: list[str], new: list[str]) -> bool:
    iterator = iter(new)
    return all(any(candidate == item for candidate in iterator) for item in old)


@contextmanager
def synthetic_status(report):
    original = home_isolation.status
    home_isolation.status = lambda: report
    try:
        yield
    finally:
        home_isolation.status = original


def malformed_report(value):
    return {
        "phase": "isolated", "phase_label": "ISOLATED", "ok": True,
        "delivered": True, "active": True, "dry_run": True,
        "recovery_point": True, "recovery_required": False, "core_restored": False,
        "guest_network_verified": True, "guest_network_source": "sandboxie_start",
        "guest_host_source": "core_apply_live_geo", "guest_network_checks": value,
        "errors": [], "unknowns": [],
    }


def degraded_fields(summary) -> bool:
    return (
        summary["available"] is True
        and summary["guest_network_verified"] is False
        and summary["guest_network_source"] == "NONE"
        and summary["guest_host_source"] == "NONE"
        and summary["guest_network_checks"] == {}
        and "HOME_GUEST_NETWORK_CHECKS_INVALID" in summary["unknowns"]
    )


def synthetic_collect():
    return diagnostics.collect(
        sandbox_report={"ok": False, "dry_run": True, "errors": ["DRY_RUN"]},
        source_loader=lambda: [], node_loader=lambda _: [],
    )


class BrokenMapping(Mapping):
    def keys(self):
        raise ValueError("private malformed mapping")

    def __getitem__(self, key):
        raise AssertionError("unreachable")

    def __iter__(self):
        return iter(("exit_ip",))

    def __len__(self):
        return 1


class BrokenString:
    def __str__(self):
        raise ValueError("private source text")


def main() -> int:
    # collect 的 DNS 与部署记录也替换为合成只读结果，避免依赖宿主机状态。
    diagnostics.apply_engine._dns_core_status = lambda: {"backend": "DRY_RUN", "state": "UNKNOWN"}
    diagnostics._home_deployment_record_summary = lambda: {
        "status": "missing", "valid": False, "reason": "DEPLOYMENT_RECORD_MISSING",
    }

    with synthetic_status(malformed_report(["invalid"])):
        summary = diagnostics._home_isolation_summary()
    check("G1_LIST_SUMMARY_FAIL_CLOSED", degraded_fields(summary))

    with synthetic_status(malformed_report("invalid")):
        summary = diagnostics._home_isolation_summary()
    check("G2_STRING_SUMMARY_FAIL_CLOSED", degraded_fields(summary))

    with synthetic_status(malformed_report(["invalid"])):
        collected = synthetic_collect()
    check("G7_LIST_COLLECT_NO_PROPAGATION",
          collected["ok"] and degraded_fields(collected["home_isolation"]))

    with synthetic_status(malformed_report("invalid")):
        collected = synthetic_collect()
    check("G7_STRING_COLLECT_NO_PROPAGATION",
          collected["ok"] and degraded_fields(collected["home_isolation"]))

    normal = malformed_report({
        "exit_ip": True, "dns_proxy": True, "doh_direct_blocked": True,
        "port_53_direct_blocked": True, "proxy_stop_no_direct": True,
    })
    normal["errors"] = ["SYNTHETIC_ERROR"]
    normal["unknowns"] = ["SYNTHETIC_UNKNOWN"]
    expected = {"available": True, **normal,
                "guest_network_checks": dict(normal["guest_network_checks"])}
    with synthetic_status(normal):
        summary = diagnostics._home_isolation_summary()
        normal["guest_network_checks"]["exit_ip"] = False
    check("NORMAL_DICT_EXACT_BEHAVIOR_AND_COPY",
          summary == expected and summary["guest_network_checks"]["exit_ip"] is True
          and summary["guest_network_checks"] is not normal["guest_network_checks"])
    # 再用未共享修改的夹具核对所有正常字段，排除防御性复制测试的干扰。
    pristine = malformed_report({"exit_ip": True, "dns_proxy": True})
    with synthetic_status(pristine):
        summary = diagnostics._home_isolation_summary()
    check("NORMAL_DICT_ALL_FIELDS_UNCHANGED",
          summary == {"available": True, **pristine})

    with synthetic_status(malformed_report(UserDict({"exit_ip": True}))):
        summary = diagnostics._home_isolation_summary()
    check("CONSTRUCTIBLE_MAPPING_PRESERVED",
          summary["guest_network_checks"] == {"exit_ip": True}
          and summary["guest_network_verified"] is True
          and "HOME_GUEST_NETWORK_CHECKS_INVALID" not in summary["unknowns"])

    with synthetic_status(malformed_report(BrokenMapping())):
        summary = diagnostics._home_isolation_summary()
    check("UNCONSTRUCTIBLE_MAPPING_FAIL_CLOSED_NO_SECRET",
          degraded_fields(summary) and "private malformed mapping" not in str(summary))

    with synthetic_status(malformed_report({"exit_ip": True}) | {
            "guest_network_source": BrokenString()}):
        summary = diagnostics._home_isolation_summary()
    check("OTHER_NEW_FIELD_EXCEPTION_FULL_FALLBACK_NO_SECRET",
          summary["available"] is False and summary["error_type"] == "ValueError"
          and summary["guest_network_verified"] is False
          and summary["guest_network_source"] == "NONE"
          and summary["guest_host_source"] == "NONE"
          and summary["guest_network_checks"] == {}
          and summary["unknowns"] == ["HOME_STATE_UNKNOWN"]
          and "private source text" not in str(summary))

    original_status = home_isolation.status
    try:
        home_isolation.status = lambda: (_ for _ in ()).throw(OSError("private status"))
        summary = diagnostics._home_isolation_summary()
    finally:
        home_isolation.status = original_status
    check("STATUS_EXCEPTION_FALLBACK_UNCHANGED",
          summary["available"] is False and summary["error_type"] == "OSError"
          and summary["errors"] == ["HOME_STATUS_READ_FAILED"]
          and summary["unknowns"] == ["HOME_STATE_UNKNOWN"]
          and "private status" not in str(summary))

    old_diagnostics = committed(DIAGNOSTICS_REL)
    new_diagnostics = (ROOT / DIAGNOSTICS_REL).read_text(encoding="utf-8")
    check("COLLECT_AND_DOCTOR_AST_UNCHANGED",
          all(ast.dump(function_node(old_diagnostics, name), include_attributes=False)
              == ast.dump(function_node(new_diagnostics, name), include_attributes=False)
              for name in ("collect", "doctor")))

    old_verifier = committed(VERIFY_REL)
    new_verifier = (ROOT / VERIFY_REL).read_text(encoding="utf-8")
    old_protected = ast.literal_eval(assignment(old_verifier, "protected"))
    new_protected = ast.literal_eval(assignment(new_verifier, "protected"))
    shared = set(old_protected) & set(new_protected)
    check("VERIFIER_PROTECTED_BASELINE_ONLY_AUTH_CHANGE",
          set(old_protected) - set(new_protected) == {MESSAGE_REL}
          and DIAGNOSTICS_REL in new_protected
          and old_protected[DIAGNOSTICS_REL] != new_protected[DIAGNOSTICS_REL]
          and all(old_protected[path] == new_protected[path]
                  for path in shared if path != DIAGNOSTICS_REL))

    old_calls = check_calls(old_verifier)
    new_calls = check_calls(new_verifier)
    check("ALL_EXISTING_VERIFIER_CHECK_EXPRESSIONS_UNCHANGED",
          len(new_calls) == len(old_calls) + 1 and is_subsequence(old_calls, new_calls)
          and "AGENT_HUB_MESSAGE_PRESENT_NONEMPTY" in new_verifier
          and "静态哈希没有防篡改意义" in new_verifier)

    allowed_exact = {DIAGNOSTICS_REL, VERIFY_REL,
                     "tasks/2026-12-20-doubao-home-diagnostics-hardening.md",
                     "tasks/2026-12-20-doubao-home-diagnostics-hardening.claim.json"}
    proc = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain"],
                          check=True, capture_output=True, text=True, timeout=30)
    changed = [line[3:] for line in proc.stdout.splitlines() if line.strip()]
    check("MODIFICATION_SCOPE_AUTHORIZED",
          all(path in allowed_exact or path.startswith("results/") for path in changed),
          f"paths={len(changed)}")

    passed = sum(value for _, value, _ in checks)
    print(f"HARDENING_SUMMARY={passed}/{len(checks)} PASS · failures={len(checks)-passed}")
    print(f"ACTUAL_REPLAY_PLATFORM={platform.system()}")
    print("WINDOWS_NATIVE_EXECUTED=False")
    print("OFFLINE_BOUNDARY=仅合成状态、UserDict/BrokenMapping与本地git对象；零真实网络/代理/Sandboxie/系统修改")
    print("DELIVERED=False")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
