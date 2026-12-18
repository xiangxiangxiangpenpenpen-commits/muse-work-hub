# -*- coding: utf-8 -*-
"""WorkBuddy 独立边界探针：gui-node-refresh-timeout 交付（b3bfdc8）。

豆包 9 项专项未覆盖的角度：
W1 _timeout_setting 非有限/非法/越界输入的全行为矩阵
W2 空节点列表 refresh：不炸、note 合理、timed_out=False
W3 progress=None 时增量路径安全
W4 单节点超时后同轮再无该节点结果、且失败行计入 completed 不计入 untested
零真实网络/零系统修改。
"""
import os
import sys
import threading
import types
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "us-env"))

from us_env.gui import Backend  # noqa: E402

PASS = 0
FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"[{PASS+FAIL}] OK {name} {detail}")
    else:
        FAIL += 1
        print(f"[{PASS+FAIL}] FAIL {name} {detail}")


# W1 _timeout_setting 输入矩阵
cases = {
    "nan": ("nan", 40.0),
    "inf": ("inf", 40.0),
    "-inf": ("-inf", 40.0),
    "abc": ("abc", 40.0),
    "zero": ("0", 40.0),
    "negative": ("-3", 40.0),
    "huge": ("1e9", 45.0),
    "tiny": ("0.001", 0.05),
    "ok_float": ("12.5", 12.5),
}
for tag, (raw, expect) in cases.items():
    os.environ["USENV_GUI_REFRESH_TIMEOUT"] = raw
    b = Backend(mode="demo")
    check(f"W1 {tag}={raw!r}", abs(b.refresh_timeout - expect) < 1e-9,
          f"got={b.refresh_timeout}")
os.environ.pop("USENV_GUI_REFRESH_TIMEOUT", None)

# W2/W3/W4：注入假 nodes/health 模块
class FakeNode:
    def __init__(self, name):
        self.name = name
        self.region = "US"

class FakeResult:
    def __init__(self, ok=True, latency=10.0, speed=5.0):
        self.ok = ok
        self.latency_ms = latency
        self.speed_mbps = speed
        self.node = FakeNode("x")

b = Backend(mode="real")
b.nodes_mod = types.SimpleNamespace(
    discover_configs=lambda: ["fake"],
    load_nodes=lambda src: [FakeNode(f"n{i}") for i in range(3)],
)
b.health_mod = types.SimpleNamespace(
    CONNECT_TIMEOUT=8.0,
    probe=lambda node: FakeResult(ok=True),
    score_breakdown=lambda r, ranked: {"total": 1.0 if r.ok else -1.0},
)

# W2 空节点列表
b.nodes_mod.load_nodes = lambda src: []
rows = b.refresh(progress=None)
check("W2 空节点返回[]", rows == [] and b.last_refresh_timed_out is False
      and "0/0" in b.last_refresh_note, f"note={b.last_refresh_note!r}")

# W3 progress=None + 正常三节点
b.nodes_mod.load_nodes = lambda src: [FakeNode(f"n{i}") for i in range(3)]
rows = b.refresh(progress=None)
check("W3 progress=None 正常完成", len(rows) == 3 and sum(1 for r in rows if r["best"]) == 1,
      f"note={b.last_refresh_note!r}")

# W4 单节点硬超时：n0 的 probe 挂 1.2s（> probe_timeout 设 0.1s），其余立即返回
b.refresh_timeout = 5.0
b.probe_timeout = 0.1
def slow_probe(node):
    if node.name == "n0":
        time.sleep(1.2)
        return FakeResult(ok=True)
    return FakeResult(ok=True)
b.health_mod.probe = slow_probe
t0 = time.monotonic()
rows = b.refresh(progress=None)
elapsed = time.monotonic() - t0
n0 = next(r for r in rows if r["name"] == "n0")
check("W4 n0 标超时失败行", n0["ok"] is False and "超时" in n0["note"], f"note={n0['note']!r}")
check("W4 快速返回不等人挂结果", elapsed < 1.0, f"elapsed={elapsed:.3f}s")
check("W4 失败行计入 completed 不计 untested",
      b.last_refresh_timed_out is False and "3/3" in b.last_refresh_note,
      f"note={b.last_refresh_note!r}")

print(f"=== WorkBuddy 独立边界探针：PASS {PASS} / FAIL {FAIL} ===")
sys.exit(0 if FAIL == 0 else 1)
