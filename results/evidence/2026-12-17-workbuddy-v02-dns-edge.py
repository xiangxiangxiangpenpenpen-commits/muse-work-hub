# -*- coding: utf-8 -*-
"""WorkBuddy 独立边界实测：us_env/dns.py（v02-dns 交付 3add897）。

Windows 本机离线运行；不访问网络、不调用系统命令、不修改系统。
13 组独立边界（与豆包自测七组不重叠或口径不同）。
"""
import copy
import importlib.util
import io
import json
import os
import ssl
import struct
import sys
import tempfile
import types
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
DNS_PY = HERE.parent.parent / "us-env" / "us_env" / "dns.py"

# importlib 直接按路径加载，避免包依赖；dataclass 需先注册 sys.modules。
mod = types.ModuleType("us_env_dns_edge")
sys.modules["us_env_dns_edge"] = mod
spec = importlib.util.spec_from_file_location("us_env_dns_edge", DNS_PY)
dns = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dns)

results = []


def case(name, fn):
    try:
        fn()
        results.append((name, True, ""))
    except Exception as exc:  # noqa: BLE001
        results.append((name, False, f"{type(exc).__name__}: {exc}"))


# ---- A. wire 编解码边界 -----------------------------------------------------

def a1():
    # 指针成环（指向自己）必须拒绝
    packet = b"\x03www" + b"\xc0\x00" + b"\x00"
    try:
        dns._decode_name(packet, 0)
    except dns.DnsError as exc:
        assert "成环" in str(exc)
        return
    raise AssertionError("自指指针未拒绝")


case("A1 压缩指针自环拒绝", a1)


def a2():
    # 指针指向前方（前向引用）在合法 DNS 中非法，且未落任何标签就跳 -> 仍应终止或报错，不死循环
    packet = b"\xc0\x02" + b"\x03www\x00"
    name, end = dns._decode_name(packet, 0)
    assert name == "www", name
    assert end == 2


case("A2 前向指针解析不死循环", a2)


def a3():
    # 名称总长 >253 拒绝
    long_name = ".".join(["a" * 50] * 6)
    try:
        dns._encode_qname(long_name)
    except dns.DnsError:
        return
    raise AssertionError("超长名未拒绝")


case("A3 qname 超 253 拒绝", a3)


def a4():
    # 2026-12-18 按 tasks/2026-12-18-doubao-dns-exception-contract.md 统一为 DnsError。
    # 旧实现下 Windows 的 UnicodeEncodeError 与 17/17 历史输出不改；新契约不再接受该异常。
    try:
        dns._encode_qname("a" * 64)
    except dns.DnsError as exc:
        assert "超长标签" in str(exc), str(exc)
        return
    raise AssertionError("64 字符标签未按新契约以 DnsError 拒绝")


case("A4 标签超 63 拒绝", a4)


def a5():
    # 尾点名称合法；IDN 标签可编码
    q = dns._encode_qname("example.com.")
    assert q == b"\x07example\x03com\x00", q
    q2 = dns._encode_qname("中国.com")
    assert b"xn--fiqs8s" in q2


case("A5 尾点与 IDN 编码", a5)


def a6():
    # 非查询类型拒绝
    try:
        dns._build_query("example.com", "TXT", 1)
    except dns.DnsError:
        return
    raise AssertionError("TXT 未拒绝")


case("A6 仅 A/AAAA", a6)


# ---- B. 响应解析严格性 -------------------------------------------------------

def make_resp(mid, flags, qtype=1, answers=(), question_name=b"\x07example\x03com\x00"):
    header = struct.pack("!HHHHHH", mid, flags, 1, len(answers), 0, 0)
    body = question_name + struct.pack("!HH", qtype, 1)
    ans = b""
    for rtype, rdata in answers:
        ans += b"\xc0\x0c" + struct.pack("!HHIH", rtype, 1, 30, len(rdata)) + rdata
    return header + body + ans


def b1():
    # TC 位拒绝
    try:
        dns._parse_response(make_resp(1, 0x8380 | 0x0200), 1, "A")
    except dns.DnsError:
        return
    raise AssertionError("TC 位未拒绝")


case("B1 TC 位拒绝", b1)


def b2():
    # rcode=2 (SERVFAIL) 报错而非静默
    try:
        dns._parse_response(make_resp(1, 0x8180 | 2), 1, "A")
    except dns.DnsError as exc:
        assert "RCODE=2" in str(exc)
        return
    raise AssertionError("SERVFAIL 未报错")


case("B2 SERVFAIL 报错", b2)


def b3():
    # 问题段 qtype 与请求不符 -> 拒绝
    try:
        dns._parse_response(make_resp(1, 0x8180, qtype=28), 1, "A")
    except dns.DnsError:
        return
    raise AssertionError("qtype 不匹配未拒绝")


case("B3 问题段 qtype 不匹配拒绝", b3)


def b4():
    # CNAME-only 响应不崩溃、地址为空 -> ok=False
    packet = make_resp(1, 0x8180, answers=[(5, b"\x03www\x07example\x03com\x00")])
    rcode, addrs = dns._parse_response(packet, 1, "A")
    assert rcode == 0 and addrs == [], (rcode, addrs)


case("B4 CNAME-only 不崩溃且不误判成功", b4)


def b5():
    # 64KiB 上限：注入超限响应必须失败
    class BigResp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self, limit):
            return b"\x00" * (limit)

    r = dns.query_doh(opener=lambda req, timeout, context: BigResp(), message_id=1)
    assert not r.ok and "64 KiB" in r.error, (r.ok, r.error)


case("B5 超限响应拒绝", b5)


def b6():
    # NXDOMAIN 返回 ok=False 且 error=NXDOMAIN
    class NX:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self, limit):
            return make_resp(1, 0x8183)

    r = dns.query_doh(opener=lambda req, timeout, context: NX(), message_id=1)
    assert not r.ok and r.rcode == 3 and r.error == "NXDOMAIN", (r.ok, r.error)


case("B6 NXDOMAIN 明确失败", b6)


# ---- C. 快照校验与状态机 -----------------------------------------------------

def good_snapshot():
    return {
        "state_version": 1, "created_at": "2026-12-17T00:00:00+00:00",
        "interfaces": ["Ethernet"],
        "dns": [{"interface": "Ethernet", "servers": ["192.0.2.1"], "automatic": False}],
        "existing_doh": [], "rule_count": 0,
    }


def c1():
    # 篡改变体逐一拒绝：未知字段 / 坏版本 / 非 list / 非法 IP / 非本模块 DoH 服务器
    bad = copy.deepcopy(good_snapshot()); bad["extra"] = 1
    for mutate in (
        lambda s: s.update(extra=1),
        lambda s: s.update(state_version=99),
        lambda s: s.update(interfaces="Ethernet"),
        lambda s: s["dns"][0].update(servers=["999.1.1.1"]),
        lambda s: s["dns"][0].update(automatic="yes"),
        lambda s: s.update(existing_doh=[{"server": "8.8.8.8", "template": "https://x",
                                          "auto_upgrade": True, "udp_fallback": False}]),
        lambda s: s.update(rule_count=-1),
    ):
        s = copy.deepcopy(good_snapshot())
        mutate(s)
        try:
            dns._validate_snapshot(s)
        except dns.DnsError:
            continue
        raise AssertionError(f"篡改快照未被拒绝: {s}")


case("C1 七种篡改快照全部拒绝", c1)


def c2():
    # WindowsBackend 快照校验：save_snapshot 拒绝坏快照（绕过 __init__，仅测逻辑）
    probe = object.__new__(dns.WindowsBackend)
    probe.state_path = Path(tempfile.mkdtemp()) / "state.json"
    try:
        probe.save_snapshot({"state_version": 1})
    except dns.DnsError:
        pass
    else:
        raise AssertionError("坏快照未拒绝")
    probe.save_snapshot(good_snapshot())
    on_disk = json.loads(probe.state_path.read_text(encoding="utf-8"))
    assert on_disk == good_snapshot()


case("C2 save_snapshot 校验与原子落盘", c2)


def c3():
    # dry-run 全程在 Windows 上零系统调用：apply/restore round-trip
    os.environ["USENV_DRY_RUN"] = "1"
    try:
        report = dns.apply()
        assert report.ok and report.dry_run and report.steps == [
            "snapshot", "probe_doh", "configure_doh", "block_plaintext_and_ipv6_dns", "verify"]
        r2 = dns.restore()
        assert r2.ok and r2.dry_run
        # 无状态时再次 restore 必须明确失败
        try:
            dns.restore()
        except dns.DnsError:
            return
        raise AssertionError("空状态 restore 未拒绝")
    finally:
        os.environ.pop("USENV_DRY_RUN", None)


case("C3 dry-run apply/restore 往返 + 空状态拒绝", c3)


def c4():
    # apply 在已有状态（模拟跨进程残留）时拒绝覆盖 —— Windows 分支逻辑用 dry 后端不可直达，
    # 直接验证状态存在性检查函数与 dry-run 路径互不影响：删除状态后可再 apply。
    os.environ["USENV_DRY_RUN"] = "1"
    try:
        dns.apply()
        dns.restore()
        report = dns.apply()  # 第二轮同样成功
        assert report.ok
        dns.restore()
    finally:
        os.environ.pop("USENV_DRY_RUN", None)
        dns._DRY_BACKEND = None


case("C4 二轮 apply/restore 无残留", c4)


def c5():
    # _ps_quote 转义边界
    assert dns._ps_quote("a'b\"c") == "'a''b\"c'"
    assert dns._ps_quote("") == "''"
    assert dns._ps_quote("UsEnv_v0.2_DnsGuard") == "'UsEnv_v0.2_DnsGuard'"


case("C5 PowerShell 引号转义", c5)


def main():
    buf = io.StringIO()
    with redirect_stdout(buf):
        pass
    for name, ok, err in results:
        print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" — {err}" if err else ""))
    passed = sum(1 for _, ok, _ in results if ok)
    print(f"=== WorkBuddy 边界实测 {passed}/{len(results)} ===")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
