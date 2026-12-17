# -*- coding: utf-8 -*-
"""复核 WorkBuddy 对 v02-dns 的扣分；仅离线调用，不访问网络或修改系统。"""
from pathlib import Path
import importlib.util
import sys
import types

DNS_PY = Path(__file__).resolve().parent.parent.parent / "us-env" / "us_env" / "dns.py"
module_name = "doubao_closeout_dns_exception"
module = types.ModuleType(module_name)
sys.modules[module_name] = module
spec = importlib.util.spec_from_file_location(module_name, DNS_PY)
dns = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dns)

name = "a" * 64
try:
    dns._encode_qname(name)
except Exception as exc:
    direct_type = type(exc).__name__
    print(f"direct__encode_qname={direct_type}: {exc}")
else:
    raise AssertionError("64 字节标签未被拒绝")
assert direct_type in {"UnicodeError", "UnicodeEncodeError"}, direct_type

opened = []
def forbidden_opener(*args, **kwargs):
    opened.append((args, kwargs))
    raise AssertionError("不应发起网络打开")

try:
    result = dns.query_doh(name=name, opener=forbidden_opener, message_id=1)
except Exception as exc:
    query_type = type(exc).__name__
    print(f"query_doh={query_type}: {exc}")
else:
    raise AssertionError(f"query_doh 意外返回而非抛出：{result!r}")
assert query_type in {"UnicodeError", "UnicodeEncodeError"}, query_type
assert opened == [], opened
print("opener_calls=0（异常发生在 opener/try 之前）")
print("=== 复核 2/2：扣分成立；query_doh 也向外抛 UnicodeError 家族异常（非 DnsError） ===")
