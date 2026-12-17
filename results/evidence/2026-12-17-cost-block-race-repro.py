"""block 模式并发竞态复现/回归：20 线程、limit=10，无网络、无真实密钥。

同一脚本在改造前应因 20 次都越过 check/record 窗口而失败；改造后应仅
10 次真实 API 替身调用成功，另外 10 次在网络前被 block。账本位于临时目录。
"""
from __future__ import annotations

import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "agent-hub"))

from agenthub import cost as cost_mod  # noqa: E402
from agenthub.adapters import BaseAdapter  # noqa: E402
from agenthub.cost import CostTracker  # noqa: E402

THREADS = 20
LIMIT = 10


class FakeConcurrentAdapter(BaseAdapter):
    name = "race-fake"

    def __init__(self):
        super().__init__("COST_RACE_TEST_UNSET_KEY", "COST_RACE_TEST_UNSET_URL",
                         "COST_RACE_TEST_UNSET_MODEL", "http://localhost:1", "race-fake")
        self._network_lock = threading.Lock()
        self.network_calls = 0

    @property
    def available(self) -> bool:
        return True  # 仅选择 API 路径；_call_api 已替换，不读取/填写任何密钥

    def _call_api(self, prompt: str):
        with self._network_lock:
            self.network_calls += 1
        return "ok", {"prompt_tokens": 1, "completion_tokens": 1}


def main() -> None:
    previous = cost_mod._tracker
    try:
        with tempfile.TemporaryDirectory() as td:
            tracker = CostTracker(Path(td) / "cost.jsonl", prices={"*": 0.0},
                                  monthly_limit=LIMIT, action="block")
            cost_mod._tracker = tracker
            adapter = FakeConcurrentAdapter()

            # 旧实现的 20 个线程必须全部完成 check_limit 后才允许继续，
            # 因而确定性复现 check/record 竞态；新实现走 reserve_api，不经过
            # 这个测试专用屏障，不会发生等待 20 线程的死锁。
            original_check_limit = tracker.check_limit
            checked_barrier = threading.Barrier(THREADS)

            def synchronized_check_limit(month=None):
                result = original_check_limit(month)
                checked_barrier.wait(timeout=10)
                return result

            tracker.check_limit = synchronized_check_limit  # type: ignore[method-assign]
            start_barrier = threading.Barrier(THREADS)

            def invoke(_: int):
                start_barrier.wait(timeout=10)
                return adapter.run("concurrency regression")

            with ThreadPoolExecutor(max_workers=THREADS) as pool:
                futures = [pool.submit(invoke, i) for i in range(THREADS)]
                results = [future.result(timeout=15) for future in futures]

            succeeded = sum(r.ok and r.mode == "api" for r in results)
            blocked = sum((not r.ok) and r.mode == "blocked" for r in results)
            summary = tracker.month_summary()
            print(f"RACE_RESULT threads={THREADS} limit={LIMIT} succeeded={succeeded} "
                  f"blocked={blocked} network_calls={adapter.network_calls} "
                  f"ledger_api_calls={summary['api_calls']}")
            assert succeeded == LIMIT, f"block 模式放行数应等于限额: {succeeded}"
            assert blocked == THREADS - LIMIT, f"超额调用应在网络前阻断: {blocked}"
            assert adapter.network_calls == LIMIT, "网络替身调用次数不得超过限额"
            assert summary["api_calls"] == LIMIT, f"成功入账不得超过限额: {summary}"
            assert tracker._reserved_by_month == {}, "完成后不得残留预占"
            print("PASS: block 判定、网络调用与成功记账均未超限，线程全部结束")
    finally:
        cost_mod._tracker = previous


if __name__ == "__main__":
    main()
