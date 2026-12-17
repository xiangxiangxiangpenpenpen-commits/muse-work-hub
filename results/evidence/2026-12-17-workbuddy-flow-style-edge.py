"""WorkBuddy 独立边界实测：_parse_flow_mapping / _simple_clash_proxies flow-style 分支。

2026-12-17 17:05 轮独立评审用，E 组 10 项行为边界 + F 组 3 项 YAML 语义保真度
（F 组以 YAML 规范为基准，PyYAML 缺失未做机器对照）。复跑：仓库根目录下
python results/evidence/2026-12-17-workbuddy-flow-style-edge.py
"""
import os
import sys

sys.path.insert(0, "us-env")
from us_env.nodes import _simple_clash_proxies

fails = []


def check(name, cond, detail=""):
    print(("PASS" if cond else "FAIL"), name, "" if cond else repr(detail))
    if not cond:
        fails.append(name)


# E1: 引号内含 } 不提前闭合
r = _simple_clash_proxies('proxies:\n  - {name: "US}x", server: s.invalid, type: ss, port: 1}\n')
check("E1 引号内}不提前闭合", len(r) == 1 and r[0]["name"] == "US}x", r)

# E2: 双引号内反斜杠转义引号（本轮 F3 统一语义：还原文本中的字面双引号）
r = _simple_clash_proxies('proxies:\n  - {name: "US\\"q", server: s.invalid, type: ss, port: 1}\n')
check("E2 双引号内反斜杠转义", len(r) == 1 and r[0]["name"] == 'US"q', r)

# E3: 值含冒号（ws:// 形态）
r = _simple_clash_proxies('proxies:\n  - {name: ws-node, server: ws://1.2.3.4, type: ss, port: 1}\n')
check("E3 值含冒号", len(r) == 1 and r[0]["server"] == "ws://1.2.3.4", r)

# E4: 尾逗号允许 + 空映射丢弃
r = _simple_clash_proxies('proxies:\n  - {name: a, server: b,}\n  - {}\n  - {name: c, server: d}\n')
check("E4 尾逗号允许+空映射丢弃", len(r) == 2 and r[0]["name"] == "a" and r[1]["name"] == "c", r)

# E5: 连续逗号拒绝（坏行跳过）
r = _simple_clash_proxies('proxies:\n  - {name: a,, server: b}\n  - {name: c, server: d}\n')
check("E5 连续逗号坏行跳过", len(r) == 1 and r[0]["name"] == "c", r)

# E6: } 后尾注释 OK、杂字符拒绝
r = _simple_clash_proxies('proxies:\n  - {name: a, server: b}  # inline\n  - {name: c, server: d} x\n')
check("E6 }后注释OK/杂字符拒", len(r) == 1 and r[0]["name"] == "a", r)

# E7: 单引号双写字面量不提前闭合
r = _simple_clash_proxies("proxies:\n  - {name: 'US''s', server: b, port: 1}\n")
check("E7 单引号双写不提前闭合", len(r) == 1 and "US" in r[0]["name"], r)

# E8: 未闭合引号坏行跳过
r = _simple_clash_proxies('proxies:\n  - {name: "a, server: b}\n  - {name: c, server: d}\n')
check("E8 引号未闭合跳过", len(r) == 1 and r[0]["name"] == "c", r)

# E9: block/flow 交替衔接
r = _simple_clash_proxies(
    "proxies:\n  - name: blk\n    type: ss\n    server: b.invalid\n    port: 1\n"
    "  - {name: flo, server: f.invalid, type: ss, port: 2}\n  - name: blk2\n    server: b2.invalid\n"
)
check("E9 block/flow交替衔接", [x.get("name") for x in r] == ["blk", "flo", "blk2"], r)

# E10: flow 坏行不打断相邻 block 项
r = _simple_clash_proxies(
    "proxies:\n  - name: b1\n    server: x.invalid\n  - {name: broken\n  - name: b2\n    server: y.invalid\n"
)
check("E10 flow坏行不影响相邻block", [x.get("name") for x in r] == ["b1", "b2"], r)

# ---- F 组：YAML 语义保真度（判定基准 = YAML 规范；PyYAML 缺失未做机器对照） ----
import importlib.util

spec = importlib.util.spec_from_file_location(
    "nodes_f", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "us-env", "us_env", "nodes.py"))
_m = importlib.util.module_from_spec(spec)
sys.modules["nodes_f"] = _m
spec.loader.exec_module(_m)
f = _m._parse_flow_mapping

# F1: 未引号值中行内 # 注释（YAML: {name: a # c} -> name = "a"；block 分支会剥 " #"）
got = f("{name: a # c}")
check("F1 行内#注释剥离(YAML语义 name=a)", got is not None and got.get("name") == "a", got)

# F2: 单引号双写还原（YAML: 'a'' b' -> a' b；当前实现保留两个引号）
got = f("{name: 'a'' b', server: s}")
check("F2 单引号双写还原(YAML语义 a' b)", got is not None and got.get("name") == "a' b", got)

# F3: 双引号反斜杠转义还原（YAML: "a\"b" -> a"b；当前实现保留反斜杠）
got = f('{name: "a\\"b", server: s}')
check("F3 双引号转义还原(YAML语义 a\"b)", got is not None and got.get("name") == 'a"b', got)

print("SUMMARY", 13 - len(fails), "/13", "FAILS:", fails)
sys.exit(1 if fails else 0)
