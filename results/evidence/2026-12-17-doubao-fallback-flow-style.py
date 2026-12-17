"""flow-style 内置子集解析器专项；全部使用临时 .invalid 假节点。"""
from __future__ import annotations

import builtins
import importlib.util
import sys
import tempfile
import traceback
from pathlib import Path
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("nodes_flow_style", REPO / "us-env" / "us_env" / "nodes.py")
assert SPEC and SPEC.loader
nodes = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = nodes
SPEC.loader.exec_module(nodes)


def test_forced_fallback_load_nodes() -> None:
    text = """proxies:
  - name: US-Block-CA
    type: ss
    server: block.invalid
    port: 8388
    region: US-CA
  - {name: "US, Flow, NY", server: flow.invalid, type: ss, port: 443, region: US-NY} # 假节点
  - {name: "日本, Tokyo", server: jp.invalid, type: ss, port: 443, region: JP}
  - {name: US-Bad, server: bad.invalid, port: 443
"""
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "flow.yaml"
        path.write_text(text, encoding="utf-8")
        real_import = builtins.__import__

        def without_yaml(name: str, *args, **kwargs):
            if name == "yaml":
                raise ImportError("forced no PyYAML for fallback integration")
            return real_import(name, *args, **kwargs)

        with patch("builtins.__import__", side_effect=without_yaml):
            assert not nodes._yaml_available()
            loaded = nodes.load_nodes(path)
    assert len(loaded) == 2, loaded
    by_name = {node.name: node for node in loaded}
    assert set(by_name) == {"US-Block-CA", "US, Flow, NY"}, by_name
    flow = by_name["US, Flow, NY"]
    assert (flow.server, flow.port, flow.protocol, flow.region) == ("flow.invalid", 443, "ss", "US-NY"), flow
    assert flow.raw["region"] == "US-NY"
    print("PASS [1/3] 强制无 PyYAML：load_nodes 读出 block + flow 两个美国节点，日本与坏行均剔除")


def test_quoted_commas() -> None:
    text = """proxies:
  - {name: "US, San Jose, CA", server: "flow,ca.invalid", type: ss, port: 443, region: "US-CA"}
  - {name: 'US, New York, NY', server: 'flow,ny.invalid', type: ss, port: 8443, region: 'US-NY'}
"""
    parsed = nodes._simple_clash_proxies(text)
    assert len(parsed) == 2, parsed
    assert parsed[0]["name"] == "US, San Jose, CA" and parsed[0]["server"] == "flow,ca.invalid"
    assert parsed[1]["name"] == "US, New York, NY" and parsed[1]["server"] == "flow,ny.invalid"
    print("PASS [2/3] 双/单引号内逗号不拆分，字段值完整")


def test_bad_lines_skipped() -> None:
    text = """proxies:
  - {name: US-Missing-Brace, server: bad1.invalid, port: 443
  - {name US-No-Colon, server: bad2.invalid}
  - {name: "US-Unterminated, server: bad3.invalid, port: 443}
  - {name: US-Good-CA, server: good.invalid, type: ss, port: 443, region: US-CA}
"""
    parsed = nodes._simple_clash_proxies(text)
    assert len(parsed) == 1 and parsed[0]["server"] == "good.invalid", parsed
    print("PASS [3/3] 缺括号/缺冒号/引号未闭合 3 条坏行跳过，后续好行保留")


def main() -> int:
    tests = [test_forced_fallback_load_nodes, test_quoted_commas, test_bad_lines_skipped]
    failures = []
    for test in tests:
        try:
            test()
        except Exception as exc:
            failures.append(test.__name__)
            print(f"FAIL {test.__name__}: {type(exc).__name__}: {exc}")
            traceback.print_exc(limit=1)
    print(f"SUMMARY total={len(tests)} passed={len(tests)-len(failures)} failed={len(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
