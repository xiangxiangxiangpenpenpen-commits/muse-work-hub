# -*- coding: utf-8 -*-
"""WorkBuddy 独立边界探针：flow 映射语义保真（2026-12-17 19:05 轮）。

针对 doubao flow-mapping-fidelity 交付（320768b）做 13 组超出既有套件的
独立边界实测，全部走 _parse_flow_mapping / _simple_clash_proxies 直接函数
路径 + 1 组强制无 PyYAML 的 load_nodes 集成。只读，不写任何仓库文件。
"""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
US_ENV = os.path.join(os.path.dirname(os.path.dirname(HERE)), "us-env")
sys.path.insert(0, US_ENV)

import us_env.nodes as N  # noqa: E402

passed = []
failed = []


def check(name, cond, detail=""):
    (passed if cond else failed).append(name)
    print(("PASS" if cond else "FAIL"), name, detail if not cond else "")


# P1 单引号双写出现在收尾：'a''' -> 字面 a'
r = N._parse_flow_mapping("{name: 'a'''}")
check("P1 单引号双写收尾还原", r == {"name": "a'"}, r)

# P2 双引号悬空反斜杠（未闭合）-> 坏行 None
r = N._parse_flow_mapping("{name: \"a\\}")
check("P2 悬空反斜杠未闭合返回 None", r is None, r)

# P2b 转义后引号未真正闭合（\\" 只转义不闭合）-> 整行 None
r = N._parse_flow_mapping("{name: \"a\\\", server: s.invalid}")
check("P2b 转义引号后仍未闭合返回 None", r is None, r)

# P3 双引号内其它转义原样保留（子集承诺：只还原 \" 与 \\）
r = N._parse_flow_mapping("{name: \"a\\nb\"}")
check("P3 其它转义原样保留", r == {"name": "a\\nb"}, r)

# P4 未引号值行内注释剥离（F1 口径复验）
r = N._parse_flow_mapping("{name: a # c}")
check("P4 未引号行内注释剥离", r == {"name": "a"}, r)

# P5 注释吞掉行内剩余字段（YAML 注释到行尾口径，} 兜底收束）
r = N._parse_flow_mapping("{name: a # c, server: x.invalid}")
check("P5 注释后字段按行尾口径吞掉", r == {"name": "a"}, r)

# P6 引号内 # 属于字段值，不触发注释
r = N._parse_flow_mapping("{name: \"a # b\"}")
check("P6 引号内 # 保留", r == {"name": "a # b"}, r)

# P7 闭引号后接注释（mapping 级注释态收束于 }）
r = N._parse_flow_mapping("{name: \"US\" # c, server: s.invalid}")
check("P7 闭引号后注释不报错", r == {"name": "US"}, r)

# P8 转义引号不影响同映射后续字段
r = N._parse_flow_mapping("{name: \"a\\\"b\", server: s.invalid, port: 443}")
check("P8 转义引号后多字段完整", r == {"name": 'a"b', "server": "s.invalid", "port": "443"}, r)

# P9 双反斜杠还原为字面反斜杠
r = N._parse_flow_mapping("{name: \"C:\\\\x\", server: s.invalid}")
check("P9 双反斜杠还原", r == {"name": "C:\\x", "server": "s.invalid"}, r)

# P10 单引号内反斜杠是字面量（YAML 单引号无转义）
r = N._parse_flow_mapping("{name: 'a\\\"b'}")
check("P10 单引号内反斜杠字面保留", r == {"name": "a\\\"b"}, r)

# P11 制表符后 # 同样起注释（buf[-1].isspace() 覆盖 \t）
r = N._parse_flow_mapping("{name: a\t# c}")
check("P11 制表符后 # 起注释", r == {"name": "a"}, r)

# P12 注释态不跨行泄漏：flow 注释行后接 block 节点仍可解析
text12 = (
    "proxies:\n"
    "  - {name: flow-c, server: f.invalid, type: ss, port: 1 # tail}\n"
    "  - name: block-after\n"
    "    server: b.invalid\n"
    "    type: ss\n"
    "    port: 2\n"
)
r = N._simple_clash_proxies(text12)
check(
    "P12 注释态不跨行泄漏",
    len(r) == 2 and r[0]["name"] == "flow-c" and r[0]["port"] == "1"
    and r[1]["name"] == "block-after" and r[1]["port"] == "2",
    r,
)

# P13 强制无 PyYAML 的 load_nodes 集成：注释 flow 行转出可转 int 的端口
cfg = os.path.join(HERE, "_wf_tmp", "probe13.yaml")
os.makedirs(os.path.dirname(cfg), exist_ok=True)
with open(cfg, "w", encoding="utf-8") as fh:
    fh.write(
        "proxies:\n"
        "  - {name: US-Int, server: int.invalid, type: ss, port: 443 # edge}\n"
    )
saved_yaml = {k: v for k, v in sys.modules.items() if k == "yaml" or k.startswith("yaml.")}
for k in list(saved_yaml):
    del sys.modules[k]
sys.modules["yaml"] = None  # 强制 import yaml 失败 -> 内置子集解析器
try:
    nodes = N.load_nodes(cfg)  # load_nodes 只收文件路径；传目录会 OSError 静默返回 []
finally:
    del sys.modules["yaml"]
    sys.modules.update(saved_yaml)
ok13 = (
    len(nodes) == 1
    and nodes[0].name == "US-Int"
    and N._to_int(nodes[0].raw.get("port", "")) == 443
)
check("P13 无 PyYAML 集成：注释行 port 可转 int", ok13, nodes)
os.remove(cfg)
os.rmdir(os.path.dirname(cfg))

print(f"SUMMARY {len(passed)}/{len(passed) + len(failed)} FAILS: {failed}")
sys.exit(1 if failed else 0)
