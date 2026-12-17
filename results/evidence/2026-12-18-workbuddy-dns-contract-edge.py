# -*- coding: utf-8 -*-
"""WorkBuddy 独立边界实测：DNS 异常契约统一（2026-12-18-doubao-dns-exception-contract）。

对照 tasks/2026-12-18-doubao-dns-exception-contract.md 验收口径：
- 超长标签两入口均抛 DnsError（含"超长标签"语义），不外溢 UnicodeError 家族；
- 传输/响应失败仍按契约返回失败 DohResult（不被误转成异常）；
- 顺带实证申报契约外的疑点（message_id 越界、空标签/连续点）。
仅离线：注入 opener / 显式 message_id，无真实网络与系统调用。
"""
from __future__ import annotations

import importlib
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = HERE.parent.parent / "us-env"

# dataclass 注册顺序坑：先注册 sys.modules 再 exec_module（历史教训）。
pkg = types.ModuleType("us_env")
pkg.__path__ = [str(PKG / "us_env")]
sys.modules["us_env"] = pkg
dns = importlib.import_module("us_env.dns")

PASS: list[str] = []
FAIL: list[str] = []


def check(name: str, fn) -> None:
    try:
        fn()
    except AssertionError as exc:
        FAIL.append(f"{name}: {exc}")
        print(f"[FAIL] {name}: {exc}")
    except Exception as exc:  # 意外异常也算失败
        FAIL.append(f"{name}: 意外异常 {type(exc).__name__}: {exc}")
        print(f"[FAIL] {name}: 意外异常 {type(exc).__name__}: {exc}")
    else:
        PASS.append(name)
        print(f"[PASS] {name}")


def w1():
    try:
        dns._encode_qname("a" * 64)
    except dns.DnsError as exc:
        assert "超长标签" in str(exc), f"消息缺'超长标签'语义: {exc}"
        assert not isinstance(exc, UnicodeError), "DnsError 不应继承 UnicodeError"
        assert isinstance(exc.__cause__, UnicodeError), f"__cause__ 应保留原始异常: {exc.__cause__!r}"
        return
    raise AssertionError("64 字符标签未抛 DnsError")


def w2():
    try:
        dns._encode_qname("")
    except dns.DnsError:
        return
    except UnicodeError as exc:
        raise AssertionError(f"空名仍外溢 UnicodeError: {exc}") from exc
    raise AssertionError("空名未被拒绝")


def w3():
    try:
        dns._encode_qname("a..b")
    except dns.DnsError:
        return
    except UnicodeError as exc:
        raise AssertionError(f"连续点仍外溢 UnicodeError: {exc}") from exc
    raise AssertionError("连续点未被拒绝")


def w4():
    assert dns._encode_qname("example.com") == b"\x07example\x03com\x00"


def w5():
    opened = []

    def forbidden(*a, **k):
        opened.append((a, k))
        raise AssertionError("不应触发网络打开")

    try:
        dns.query_doh(name="a" * 64, opener=forbidden, message_id=1)
    except dns.DnsError as exc:
        assert "超长标签" in str(exc), str(exc)
    except UnicodeError as exc:
        raise AssertionError(f"query_doh 仍外溢 UnicodeError: {exc}") from exc
    else:
        raise AssertionError("query_doh 超长标签未抛 DnsError")
    assert opened == [], f"opener 被调用 {len(opened)} 次"


def w6():
    """契约另一半：合法输入 + 传输失败必须返回失败 DohResult，不得改成抛异常。"""
    def transport_down(*a, **k):
        raise ValueError("模拟传输层崩溃（非 OSError 家族）")

    r = dns.query_doh(name="example.com", opener=transport_down, message_id=2)
    assert isinstance(r, dns.DohResult), type(r)
    assert not r.ok and r.rcode == -1, (r.ok, r.rcode)
    assert "ValueError" in r.error, r.error


def w7():
    """合法 IDNA 名称不得被新契约误拒：应走到网络（opener 恰好 1 次）。"""
    calls = []

    def transport_down(*a, **k):
        calls.append(1)
        raise ValueError("down")

    r = dns.query_doh(name="例え.com", opener=transport_down, message_id=3)
    assert isinstance(r, dns.DohResult) and not r.ok, r
    assert len(calls) == 1, f"合法非 ASCII 名应到达网络层，实际 opener 调用 {len(calls)} 次"


def w8():
    """疑点实证：message_id 越界（>65535）走 _build_query struct.pack('!H')。"""
    try:
        dns.query_doh(name="example.com", opener=lambda *a, **k: None, message_id=70000)
    except dns.DnsError:
        return  # 契约内
    except UnicodeError as exc:
        raise AssertionError(f"不该是 UnicodeError") from exc
    except Exception as exc:
        raise AssertionError(
            f"message_id=70000 外溢 {type(exc).__name__}（非 DnsError，违申报契约'构造错误抛 DnsError'）"
        ) from exc
    raise AssertionError("message_id=70000 既未抛 DnsError 也未失败")


def w9():
    """负 message_id 同理。"""
    try:
        dns.query_doh(name="example.com", opener=lambda *a, **k: None, message_id=-1)
    except dns.DnsError:
        return
    except Exception as exc:
        raise AssertionError(f"message_id=-1 外溢 {type(exc).__name__}") from exc
    raise AssertionError("message_id=-1 未被拒绝")


for n, f in [("W1 超长标签→DnsError(语义+__cause__)", w1),
             ("W2 空名→DnsError 不外溢", w2),
             ("W3 连续点→DnsError 不外溢", w3),
             ("W4 正常名编码保真", w4),
             ("W5 query_doh 超长标签→DnsError+opener零调用", w5),
             ("W6 传输失败仍返回失败 DohResult", w6),
             ("W7 合法 IDNA 名不被误拒(达网络层)", w7),
             ("W8 message_id=70000 契约归属", w8),
             ("W9 message_id=-1 契约归属", w9)]:
    check(n, f)

print(f"\n=== WorkBuddy 独立边界实测：{len(PASS)} PASS / {len(FAIL)} FAIL（共 {len(PASS)+len(FAIL)}）===")
if FAIL:
    print("FAILED_CASES:")
    for x in FAIL:
        print(f"  - {x}")
sys.exit(1 if FAIL else 0)
