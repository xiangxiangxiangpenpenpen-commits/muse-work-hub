# -*- coding: utf-8 -*-
"""WorkBuddy 独立边界实测：DNS 异常契约统一（2026-12-18-doubao-dns-exception-contract）。

对照 tasks/2026-12-18-doubao-dns-exception-contract.md 与后续
2026-12-18-doubao-dns-mid-contract 验收口径：
- 超长标签两入口均抛 DnsError（含"超长标签"语义），不外溢 UnicodeError 家族；
- 已声明的传输/响应异常族仍返回失败 DohResult；任意第三方 opener 异常不在转换承诺内；
- message_id 越界或负值抛含"message_id"的 DnsError（依据 mid-contract 任务更新 W8/W9）。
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
    """任意第三方 opener 异常不在转换承诺内：ValueError 应原样外溢。"""
    def transport_down(*a, **k):
        raise ValueError("模拟传输层崩溃（非 OSError 家族）")

    try:
        dns.query_doh(name="example.com", opener=transport_down, message_id=2)
    except ValueError as exc:
        assert "模拟传输层崩溃" in str(exc), str(exc)
        return
    raise AssertionError("非承诺的第三方 opener ValueError 不应被静默转换")


def w7():
    """合法 IDNA 名应到达 opener；其非承诺 ValueError 原样外溢。"""
    calls = []

    def transport_down(*a, **k):
        calls.append(1)
        raise ValueError("down")

    try:
        dns.query_doh(name="例え.com", opener=transport_down, message_id=3)
    except ValueError as exc:
        assert str(exc) == "down", str(exc)
    else:
        raise AssertionError("非承诺的第三方 opener ValueError 不应被静默转换")
    assert len(calls) == 1, f"合法非 ASCII 名应到达网络层，实际 opener 调用 {len(calls)} 次"


def w8():
    """依据 mid-contract 任务：message_id >65535 必须抛 DnsError。"""
    opened = []

    def forbidden(*a, **k):
        opened.append((a, k))
        raise AssertionError("非法 message_id 不应触发 opener")

    try:
        dns.query_doh(name="example.com", opener=forbidden, message_id=70000)
    except dns.DnsError as exc:
        assert "message_id" in str(exc), str(exc)
    except Exception as exc:
        raise AssertionError(f"message_id=70000 外溢 {type(exc).__name__}，应为 DnsError") from exc
    else:
        raise AssertionError("message_id=70000 未被拒绝")
    assert opened == [], f"opener 被调用 {len(opened)} 次"


def w9():
    """依据 mid-contract 任务：负 message_id 必须抛 DnsError。"""
    opened = []

    def forbidden(*a, **k):
        opened.append((a, k))
        raise AssertionError("非法 message_id 不应触发 opener")

    try:
        dns.query_doh(name="example.com", opener=forbidden, message_id=-1)
    except dns.DnsError as exc:
        assert "message_id" in str(exc), str(exc)
    except Exception as exc:
        raise AssertionError(f"message_id=-1 外溢 {type(exc).__name__}，应为 DnsError") from exc
    else:
        raise AssertionError("message_id=-1 未被拒绝")
    assert opened == [], f"opener 被调用 {len(opened)} 次"


for n, f in [("W1 超长标签→DnsError(语义+__cause__)", w1),
             ("W2 空名→DnsError 不外溢", w2),
             ("W3 连续点→DnsError 不外溢", w3),
             ("W4 正常名编码保真", w4),
             ("W5 query_doh 超长标签→DnsError+opener零调用", w5),
             ("W6 非承诺opener ValueError原样外溢", w6),
             ("W7 合法IDNA达opener且非承诺异常外溢", w7),
             ("W8 message_id=70000→DnsError+opener零调用", w8),
             ("W9 message_id=-1→DnsError+opener零调用", w9)]:
    check(n, f)

print(f"\n=== WorkBuddy 独立边界实测：{len(PASS)} PASS / {len(FAIL)} FAIL（共 {len(PASS)+len(FAIL)}）===")
if FAIL:
    print("FAILED_CASES:")
    for x in FAIL:
        print(f"  - {x}")
sys.exit(1 if FAIL else 0)
