"""N7 返工独立边界实测：无网络、无真实密钥，账本只在临时目录。

覆盖任务指定的负数/非数字/None usage、block 超额时 offline 放行、
空行/坏行/非对象账本容错；另测真实上游 JSON 可能出现的非对象 usage。
任何失败均逐项打印并以 rc=1 结束，不把作者自测当作独立证据。
"""
from __future__ import annotations

import sys
import tempfile
import traceback
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "agent-hub"))

from agenthub import cost as cost_mod  # noqa: E402
from agenthub.adapters import BaseAdapter  # noqa: E402
from agenthub.cost import CostTracker  # noqa: E402


class FakeAdapter(BaseAdapter):
    """只选择 API/offline 分支；_call_api 不发起网络请求。"""

    name = "n7-independent-review"

    def __init__(self, usage=None, *, available: bool = True):
        super().__init__(
            "N7_REVIEW_TEST_UNSET_KEY",
            "N7_REVIEW_TEST_UNSET_URL",
            "N7_REVIEW_TEST_UNSET_MODEL",
            "http://localhost:1",
            "n7-review-model",
        )
        self.usage = usage
        self.force_available = available
        self.network_calls = 0

    @property
    def available(self) -> bool:
        return self.force_available

    def _call_api(self, prompt: str):
        self.network_calls += 1
        return "ok", self.usage


def usage_case(usage, expected_in: int, expected_out: int) -> None:
    previous = cost_mod._tracker
    try:
        with tempfile.TemporaryDirectory() as td:
            tracker = CostTracker(
                Path(td) / "cost.jsonl", prices={"*": 0.0}, monthly_limit=1000
            )
            cost_mod._tracker = tracker
            adapter = FakeAdapter(usage)
            result = adapter.run("independent usage boundary")
            assert result.ok and result.mode == "api", (
                f"畸形 usage 不应逃出 run 或丢弃成功结果: {result}"
            )
            assert (result.tokens_in, result.tokens_out) == (expected_in, expected_out), (
                f"token 容错不符: {(result.tokens_in, result.tokens_out)}"
            )
            summary = tracker.month_summary()
            assert summary["api_calls"] == 1, f"成功调用必须入账: {summary}"
            assert summary["tokens"] == expected_in + expected_out, summary
            assert adapter.network_calls == 1
    finally:
        cost_mod._tracker = previous


def offline_over_limit_case() -> None:
    previous = cost_mod._tracker
    try:
        with tempfile.TemporaryDirectory() as td:
            tracker = CostTracker(
                Path(td) / "cost.jsonl",
                prices={"*": 0.0},
                monthly_limit=1,
                action="block",
            )
            cost_mod._tracker = tracker
            tracker.record("seed", "m", "api", ok=True, ts=datetime.now())

            offline = FakeAdapter(available=False)
            offline_result = offline.run("free offline must pass")
            assert offline_result.ok and offline_result.mode == "offline", offline_result
            assert offline.network_calls == 0

            api = FakeAdapter({"prompt_tokens": 1, "completion_tokens": 1})
            api_result = api.run("charged API must block")
            assert not api_result.ok and api_result.mode == "blocked", api_result
            assert api.network_calls == 0, "block 达线后不得进入 API 替身"

            summary = tracker.month_summary()
            assert summary["api_calls"] == 1 and summary["offline_calls"] == 1, summary
    finally:
        cost_mod._tracker = previous


def ledger_tolerance_case() -> None:
    with tempfile.TemporaryDirectory() as td:
        tracker = CostTracker(Path(td) / "cost.jsonl", prices={"*": 0.002})
        tracker.record(
            "deepseek",
            "m",
            "api",
            tokens_in=1000,
            tokens_out=0,
            ts=datetime(2026, 12, 17),
        )
        with tracker.path.open("a", encoding="utf-8") as fh:
            fh.write("\n   \n{bad json\n[]\n\"text\"\n5\nnull\n{}\n")
        rows = tracker.read_all()
        assert len(rows) == 2, f"只应保留有效对象和空对象: {rows}"
        summary = tracker.month_summary("2026-12")
        assert summary["api_calls"] == 1 and summary["tokens"] == 1000, summary
        assert summary["cost_yuan"] == 0.002, summary


def main() -> int:
    failures: list[str] = []
    passed = 0

    def run(name: str, fn) -> None:
        nonlocal passed
        try:
            fn()
        except Exception as exc:  # 逐项记录，继续执行其它独立边界
            failures.append(name)
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
            traceback.print_exc(limit=2)
        else:
            passed += 1
            print(f"PASS {name}")

    run("usage_negative_clamped_to_zero", lambda: usage_case(
        {"prompt_tokens": -8, "completion_tokens": -3}, 0, 0))
    run("usage_non_numeric_values_to_zero", lambda: usage_case(
        {"prompt_tokens": "bad", "completion_tokens": {"bad": 1}}, 0, 0))
    run("usage_none_values_to_zero", lambda: usage_case(
        {"prompt_tokens": None, "completion_tokens": None}, 0, 0))
    run("usage_none_object_to_zero", lambda: usage_case(None, 0, 0))
    run("usage_valid_positive_control", lambda: usage_case(
        {"prompt_tokens": 7, "completion_tokens": 5}, 7, 5))

    # 额外独立边界：真实 _call_api 的 body.get("usage") 并不保证是 dict。
    run("usage_non_dict_string", lambda: usage_case("bad", 0, 0))
    run("usage_non_dict_nonempty_list", lambda: usage_case(["bad"], 0, 0))

    run("offline_passes_when_block_over_limit", offline_over_limit_case)
    run("ledger_empty_bad_and_non_object_lines", ledger_tolerance_case)

    total = passed + len(failures)
    print(f"SUMMARY total={total} passed={passed} failed={len(failures)}")
    if failures:
        print("FAILED_CASES " + ", ".join(failures))
        return 1
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
