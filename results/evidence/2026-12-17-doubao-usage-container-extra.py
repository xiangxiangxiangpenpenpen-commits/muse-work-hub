"""非 dict usage 补充独立边界；无网络、无真实密钥，账本仅存临时目录。"""
from __future__ import annotations

import sys
import tempfile
import traceback
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "agent-hub"))

from agenthub import cost as cost_mod  # noqa: E402
from agenthub.adapters import BaseAdapter  # noqa: E402
from agenthub.cost import CostTracker  # noqa: E402


class FakeAdapter(BaseAdapter):
    name = "usage-container-independent-review"

    def __init__(self, usage):
        super().__init__(
            "USAGE_REVIEW_TEST_UNSET_KEY",
            "USAGE_REVIEW_TEST_UNSET_URL",
            "USAGE_REVIEW_TEST_UNSET_MODEL",
            "http://localhost:1",
            "usage-review-model",
        )
        self.usage = usage
        self.network_calls = 0

    @property
    def available(self) -> bool:
        return True

    def _call_api(self, prompt):
        self.network_calls += 1
        return "ok", self.usage


def check_case(usage, expected_in: int, expected_out: int) -> None:
    previous = cost_mod._tracker
    try:
        with tempfile.TemporaryDirectory() as td:
            tracker = CostTracker(
                Path(td) / "cost.jsonl", prices={"*": 0.0}, monthly_limit=1000
            )
            cost_mod._tracker = tracker
            adapter = FakeAdapter(usage)
            result = adapter.run("independent container boundary")
            assert result.ok and result.mode == "api" and result.text == "ok", result
            assert (result.tokens_in, result.tokens_out) == (expected_in, expected_out), result
            assert adapter.network_calls == 1
            summary = tracker.month_summary()
            assert summary["api_calls"] == 1, summary
            assert summary["tokens"] == expected_in + expected_out, summary
    finally:
        cost_mod._tracker = previous


def main() -> int:
    cases = [
        ("non_dict_tuple", ("bad",), 0, 0),
        ("non_dict_set", {"bad"}, 0, 0),
        ("non_dict_float", 4.2, 0, 0),
        ("falsy_none", None, 0, 0),
        ("falsy_empty_string", "", 0, 0),
        ("falsy_empty_list", [], 0, 0),
        ("empty_dict_control", {}, 0, 0),
        (
            "nested_token_containers",
            {"prompt_tokens": ["x"], "completion_tokens": {"bad": 1}},
            0,
            0,
        ),
        (
            "valid_dict_positive_control",
            {"prompt_tokens": 7, "completion_tokens": 5},
            7,
            5,
        ),
    ]
    failures: list[str] = []
    for name, usage, expected_in, expected_out in cases:
        try:
            check_case(usage, expected_in, expected_out)
        except Exception as exc:
            failures.append(name)
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
            traceback.print_exc(limit=2)
        else:
            print(f"PASS {name}")
    print(f"SUMMARY total={len(cases)} passed={len(cases)-len(failures)} failed={len(failures)}")
    if failures:
        print("FAILED_CASES " + ", ".join(failures))
        return 1
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
