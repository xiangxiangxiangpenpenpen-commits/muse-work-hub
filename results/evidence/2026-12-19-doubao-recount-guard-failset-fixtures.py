#!/usr/bin/env python3
"""recount Windows 失败集返工：离线行为夹具，不冒充 Windows 实跑。"""

from __future__ import annotations

import ast
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
TARGET = ROOT / "results/evidence/2026-12-19-doubao-wb-closeout-recount-review.py"
PRIOR = ROOT / "results/evidence/2026-12-19-doubao-wb-append-closeout-review.py"
source = TARGET.read_text(encoding="utf-8")
tree = ast.parse(source)
selected = [node for node in tree.body if isinstance(node, ast.FunctionDef)
            and node.name in {"check_name", "failed_check_names", "parse_main",
                              "expected_verify_v01", "parse_verify_v01"}]
assert len(selected) == 5
namespace = {"re": re}
exec(compile(ast.fix_missing_locations(ast.Module(body=selected, type_ignores=[])), str(TARGET), "exec"), namespace)
check_name = namespace["check_name"]
failed_check_names = namespace["failed_check_names"]
parse_main = namespace["parse_main"]
expected_verify_v01 = namespace["expected_verify_v01"]
parse_verify_v01 = namespace["parse_verify_v01"]

failures: list[str] = []


def check(number: int, name: str, condition: bool) -> None:
    print(f"CHECK FIXTURE {number:02d} {name} {'PASS' if condition else 'FAIL'}")
    if not condition:
        failures.append(f"FIXTURE {number:02d}")


print("RECOUNT_GUARD_FAILSET · offline behavioral fixtures")
print("WINDOWS_NATIVE=NOT_CLAIMED · NETWORK=NOT_USED · SYSTEM_CHANGES=NONE")
print(" continued=10-13 · 本轮新增linux_only/失败集行为级用例")

check(1, "Windows expected tuple", expected_verify_v01("Windows") == (7, 1, 0))
check(2, "Linux expected tuple", expected_verify_v01("Linux") == (8, 0, 0))
check(3, "unsupported platform rejected", expected_verify_v01("Darwin") is None)
check(4, "Windows summary parsed", parse_verify_v01("汇总：PASS 7 / SKIP 1 / FAIL 0（共 8 项）") == (7, 1, 0))
check(5, "Linux summary parsed", parse_verify_v01("汇总：PASS 8 / SKIP 0 / FAIL 0（共 8 项）") == (8, 0, 0))
check(6, "malformed summary rejected", parse_verify_v01("PASS 8") is None)
check(7, "Windows FAIL not accepted", parse_verify_v01("汇总：PASS 7 / SKIP 0 / FAIL 1") != expected_verify_v01("Windows"))
check(8, "Linux FAIL not accepted", parse_verify_v01("汇总：PASS 7 / SKIP 0 / FAIL 1") != expected_verify_v01("Linux"))

source_fragments = (
    "prior_text == prior_stored",
    "prior_names == stored_names",
    "prior_failed == expected_failures",
    "WB_APPEND_CLOSEOUT_REVIEW FAIL · failures=4",
    "PRIOR_CLOSEOUT_ACTUAL_FAILURES={prior_failed}",
    "PRIOR_CLOSEOUT_EXPECTED_FAILURES={expected_failures}",
)
check(9, "Linux exact and split actual/expected source anchors", all(item in source for item in source_fragments))

base = [f"CHECK case {index:02d} PASS" for index in range(29)]
linux_only = [f"CHECK Linux CHECK equals stored output {index} PASS" for index in range(4)]
probes = [f"CHECK T{index} PASS" for index in range(1, 13)]
cleanups = [f"WORKTREE_CLEANUP tree{index} rc=0" for index in range(4)]
linux = parse_main("\n".join(base + linux_only + probes + cleanups))
windows = parse_main("\n".join(base + probes + cleanups))
check(10, "linux_only follows actually emitted platform branches",
      len(linux["checks"]) == 45 and len(linux["non_probe"]) == 33
      and len(linux["linux_only"]) == 4 and len(linux["cleanups"]) == 4
      and len(windows["checks"]) == 41 and len(windows["non_probe"]) == 29
      and len(windows["linux_only"]) == 0 and len(windows["cleanups"]) == 4)

prior_source = PRIOR.read_text(encoding="utf-8")
source_flags = 'if platform.system() == "Linux":' in prior_source and "STORED_OUTPUT_COMPARISON=SKIP" in prior_source
projected_windows = len(windows["non_probe"]) - len(windows["linux_only"])
inner_windows_ok = (projected_windows == 29 and len(windows["linux_only"]) == 4
                    and len(windows["cleanups"]) == 4 and source_flags)
inner_with_linux_count = (projected_windows == 29 and len(linux["linux_only"]) == 4
                          and len(windows["cleanups"]) == 4 and source_flags)
check(11, "fourth failure follows inner predicate behavior",
      projected_windows == 29 and source_flags and not inner_windows_ok and inner_with_linux_count)

expected_assignments = [node for node in ast.walk(tree) if isinstance(node, ast.Assign)
                        and any(isinstance(target, ast.Name) and target.id == "expected_failures"
                                for target in node.targets)]
assert len(expected_assignments) == 1
expected_failures = ast.literal_eval(expected_assignments[0].value)
synthetic_prior = [f"CHECK {name} FAIL" for name in expected_failures]
synthetic_prior.insert(1, "CHECK unrelated passing check PASS")
actual_failures = failed_check_names(synthetic_prior)
check(12, "actual and expected failures share one normalized name domain",
      len(expected_failures) == 4 and actual_failures == expected_failures
      and "Windows 33 CHECK claim requires correction" in actual_failures
      and all(not name.startswith("CHECK ") for name in actual_failures))
check(13, "missing fourth item and order changes are rejected",
      failed_check_names([f"CHECK {name} FAIL" for name in expected_failures[:2]
                          + expected_failures[3:]]) != expected_failures
      and failed_check_names([f"CHECK {name} FAIL" for name in reversed(expected_failures)]) != expected_failures)

print(f"FAILSET_FIXTURES={'PASS' if not failures else 'FAIL'} {13-len(failures)}/13 · behavior=10-13")
if failures:
    print("FAILED=" + repr(failures))
raise SystemExit(1 if failures else 0)
