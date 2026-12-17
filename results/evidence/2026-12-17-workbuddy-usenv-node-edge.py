"""WorkBuddy 独立边界实测（Windows 原生路径，不走 _expand 的 POSIX 替换分支）。
对应任务：2026-12-17-doubao-usenv-node-discovery-fix 独立评审。
夹具用 block 风格 YAML：本机无 PyYAML，走内置子集解析器（与真实精简环境一致）。
"""
from __future__ import annotations

import importlib.util
import os
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("nodes_edge", REPO / "us-env" / "us_env" / "nodes.py")
nodes = importlib.util.module_from_spec(spec)
sys.modules["nodes_edge"] = nodes
spec.loader.exec_module(nodes)

ok = 0


def check(name: str, cond: bool) -> None:
    global ok
    print(("PASS " if cond else "FAIL ") + name)
    ok += bool(cond)


PROFILE_YAML = (
    "proxies:\n"
    "  - name: US San Jose Node\n"
    "    type: ss\n"
    "    server: 1.2.3.4\n"
    "    port: 443\n"
    "  - name: Japan Tokyo Node\n"
    "    type: ss\n"
    "    server: 5.6.7.8\n"
    "    port: 443\n"
)

with tempfile.TemporaryDirectory() as td:
    appdata = Path(td)
    # 夹具1：真实 Roaming 布局（profiles 混美国/日本节点）
    p = appdata / "io.github.clash-verge-rev.clash-verge-rev" / "profiles"
    p.mkdir(parents=True)
    (p / "sub.yaml").write_text(PROFILE_YAML, encoding="utf-8")
    # 夹具2：主配置无 proxies 段
    (appdata / "io.github.clash-verge-rev.clash-verge-rev" / "clash-verge.yaml").write_text(
        "mixed-port: 7897\n", encoding="utf-8"
    )
    old_env = os.environ.get("APPDATA")
    os.environ["APPDATA"] = td
    try:
        all_srcs = nodes.discover_configs()
        check("Roaming profiles 源被发现", any("profiles" in str(s.path) for s in all_srcs))
        profile_srcs = [s for s in all_srcs if "profiles" in str(s.path)]
        ns = nodes.load_nodes(str(profile_srcs[0].path)) if profile_srcs else []
        us = [n for n in ns if n.region.startswith("US")]
        check(f"load_nodes 只筛出美国节点（实际 {len(ns)} 个，全 US）", len(ns) == 1 and len(us) == 1)
        main_srcs = [s for s in all_srcs if str(s.path).endswith("clash-verge.yaml")]
        check(
            "主配置无 proxies 返回空且不报错",
            bool(main_srcs) and all(len(nodes.load_nodes(s.path)) == 0 for s in main_srcs),
        )
        # clash.meta 空格修复：Roaming 建 clash.meta 夹具
        pm = appdata / "clash.meta" / "profiles"
        pm.mkdir(parents=True)
        (pm / "m.yaml").write_text(
            "proxies:\n  - name: US Dallas Node\n    type: ss\n    server: 9.9.9.9\n    port: 443\n",
            encoding="utf-8",
        )
        kinds = [s.kind for s in nodes.discover_configs()]
        check("clash.meta 空格修复后可发现", "clash-meta" in kinds)
    finally:
        if old_env is not None:
            os.environ["APPDATA"] = old_env
        else:
            os.environ.pop("APPDATA", None)

print(f"SUMMARY {ok}/4")
sys.exit(0 if ok == 4 else 1)
