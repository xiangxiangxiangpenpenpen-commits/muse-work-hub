#!/usr/bin/env python3
"""GUI 节点刷新超时/增量显示离线测试；health.probe 全部为进程内假实现。"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "us-env"))

from us_env import health as health_contract  # noqa: E402
from us_env.gui import Backend, _DEMO_NODES, _DemoProbe  # noqa: E402


class FakeNodes:
    def __init__(self, nodes):
        self.nodes = nodes

    def discover_configs(self):
        return ["fake"]

    def load_nodes(self, source):
        assert source == "fake"
        return self.nodes


class FakeHealth:
    CONNECT_TIMEOUT = 99.0

    def __init__(self, plans):
        self.plans = plans
        self.calls = []

    def probe(self, node):
        self.calls.append(node.name)
        return self.plans[node.name](node)

    def score_breakdown(self, result, ranked):
        return health_contract.score_breakdown(result, ranked)

    def rank(self, nodes):
        raise AssertionError("新 refresh 不应调用整批 rank")

    def best(self, nodes):
        raise AssertionError("新 refresh 不应为 best 重复整批探测")


def ok(node, latency=20.0, speed=90.0):
    return _DemoProbe(node, latency, speed, True)


def make_backend(plans, *, total, per_node, workers):
    backend = Backend(mode="demo")
    backend.mode = "real"
    backend.nodes_mod = FakeNodes(_DEMO_NODES[: len(plans)])
    backend.health_mod = FakeHealth(plans)
    backend.refresh_timeout = total
    backend.probe_timeout = per_node
    backend.refresh_max_workers = workers
    return backend


def main() -> int:
    default_backend = Backend(mode="demo")
    assert default_backend.refresh_timeout == 40.0 and default_backend.probe_timeout == 4.0
    previous_total = os.environ.get("USENV_GUI_REFRESH_TIMEOUT")
    previous_probe = os.environ.get("USENV_GUI_PROBE_TIMEOUT")
    os.environ["USENV_GUI_REFRESH_TIMEOUT"] = "999"
    os.environ["USENV_GUI_PROBE_TIMEOUT"] = "99"
    try:
        capped = Backend(mode="demo")
        assert capped.refresh_timeout == 45.0 and capped.probe_timeout == 5.0
    finally:
        if previous_total is None:
            os.environ.pop("USENV_GUI_REFRESH_TIMEOUT", None)
        else:
            os.environ["USENV_GUI_REFRESH_TIMEOUT"] = previous_total
        if previous_probe is None:
            os.environ.pop("USENV_GUI_PROBE_TIMEOUT", None)
        else:
            os.environ["USENV_GUI_PROBE_TIMEOUT"] = previous_probe
    print("[1/9] OK 默认总/单节点上限 40s/4s，环境配置硬封顶 45s/5s")

    plans = {
        _DEMO_NODES[0].name: lambda node: (time.sleep(0.03) or ok(node, 20.0, 90.0)),
        _DEMO_NODES[1].name: lambda node: (_ for _ in ()).throw(RuntimeError("synthetic failure")),
        _DEMO_NODES[2].name: lambda node: (time.sleep(0.06) or ok(node, 60.0, 70.0)),
    }
    backend = make_backend(plans, total=1.0, per_node=0.5, workers=3)
    snapshots = []
    rows = backend.refresh(progress=lambda current: snapshots.append([dict(row) for row in current]))
    assert len(rows) == 3 and [len(snapshot) for snapshot in snapshots] == [1, 2, 3]
    assert rows[0]["name"] == _DEMO_NODES[0].name and rows[0]["best"]
    broken = next(row for row in rows if row["name"] == _DEMO_NODES[1].name)
    assert not broken["ok"] and "RuntimeError" in broken["note"]
    print("[2/9] OK 每完成一个节点即回调 1/2/3 行，最终仍按 60/40 评分选最优")
    assert sorted(backend.health_mod.calls) == sorted(plans)
    assert len(backend.health_mod.calls) == len(set(backend.health_mod.calls)) == 3
    assert backend.health_mod.CONNECT_TIMEOUT == 0.5
    print("[3/9] OK 单节点异常不阻断整批；每节点仅 probe 一次，底层超时被收紧")

    slow_plans = {
        _DEMO_NODES[0].name: lambda node: (time.sleep(0.20) or ok(node)),
        _DEMO_NODES[1].name: lambda node: (time.sleep(0.01) or ok(node, 30.0, 50.0)),
    }
    slow_backend = make_backend(slow_plans, total=1.0, per_node=0.05, workers=2)
    slow_snapshots = []
    started = time.monotonic()
    slow_rows = slow_backend.refresh(progress=lambda current: slow_snapshots.append(len(current)))
    elapsed = time.monotonic() - started
    timed_out = next(row for row in slow_rows if row["name"] == _DEMO_NODES[0].name)
    assert elapsed < 0.18 and len(slow_rows) == 2
    assert not timed_out["ok"] and timed_out["note"] == "单节点探测超时"
    print(f"[4/9] OK 假 probe 无视 socket 超时时，单节点仍在 {elapsed:.3f}s 内标超时并返回其它节点")

    callback_count = len(slow_snapshots)
    time.sleep(0.25)
    assert len(slow_snapshots) == callback_count and len(slow_rows) == 2
    print("[5/9] OK 超时线程的迟到结果被忽略，不回填、不改变本轮报告")

    total_plans = {
        _DEMO_NODES[0].name: lambda node: (time.sleep(0.01) or ok(node)),
        _DEMO_NODES[1].name: lambda node: (time.sleep(0.30) or ok(node, 40.0, 40.0)),
        _DEMO_NODES[2].name: lambda node: (time.sleep(0.01) or ok(node, 50.0, 30.0)),
    }
    total_backend = make_backend(total_plans, total=0.08, per_node=0.5, workers=1)
    total_snapshots = []
    started = time.monotonic()
    partial = total_backend.refresh(progress=lambda current: total_snapshots.append(len(current)))
    elapsed = time.monotonic() - started
    assert elapsed < 0.20 and len(partial) == 1 and total_snapshots == [1]
    assert partial[0]["name"] == _DEMO_NODES[0].name
    assert total_backend.last_refresh_timed_out
    assert "部分节点未测完" in total_backend.last_refresh_note and "1/3" in total_backend.last_refresh_note
    print(f"[6/9] OK 整批 {elapsed:.3f}s 到期，保留已完成 1/3，未测/未完成不伪造结果")

    all_fail_backend = make_backend({
        _DEMO_NODES[0].name: lambda node: (_ for _ in ()).throw(OSError("fake")),
        _DEMO_NODES[1].name: lambda node: (_ for _ in ()).throw(OSError("fake")),
    }, total=0.5, per_node=0.2, workers=2)
    failed = all_fail_backend.refresh()
    assert len(failed) == 2 and not any(row["best"] or row["ok"] for row in failed)
    assert not all_fail_backend.last_refresh_timed_out
    print("[7/9] OK 全部失败仍返回真实失败行，无最优标记、不误报整批超时")

    class SlowNodes(FakeNodes):
        def load_nodes(self, source):
            time.sleep(0.20)
            return super().load_nodes(source)

    discovery_backend = Backend(mode="demo")
    discovery_backend.mode = "real"
    discovery_backend.nodes_mod = SlowNodes(_DEMO_NODES[:1])
    discovery_backend.health_mod = FakeHealth({})
    discovery_backend.refresh_timeout = 0.05
    discovery_backend.probe_timeout = 0.1
    started = time.monotonic()
    discovery_rows = discovery_backend.refresh()
    discovery_elapsed = time.monotonic() - started
    assert discovery_elapsed < 0.15 and discovery_rows == []
    assert discovery_backend.last_refresh_timed_out
    assert "配置发现/加载" in discovery_backend.last_refresh_note
    print(f"[8/9] OK 配置加载也计入总截止时间，{discovery_elapsed:.3f}s 返回空结果且不伪造节点")

    demo = Backend(mode="demo")
    demo_rows = demo.refresh()
    assert len(demo_rows) == 3 and sum(row["best"] for row in demo_rows) == 1
    assert all("[演示]" in row["name"] for row in demo_rows)
    print("[9/9] OK DEMO 三节点与唯一最优标记保持原契约")
    print("=== GUI 节点刷新超时/增量离线测试通过 9/9（零真实网络/零系统修改）===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
