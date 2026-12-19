#!/usr/bin/env python3
"""GAP-1/2 离线故障矩阵：全部内存 fixture，禁止真实系统/网络修改。"""
from __future__ import annotations

import copy
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "us-env"))
os.environ["USENV_DRY_RUN"] = "1"

from us_env import apply, dns, time_sync  # noqa: E402

NODE = apply.Node("FAKE-US-CA", "dry-run.invalid", 443, "ss", "US-CA", "America/Los_Angeles")
EXPECTED = ["snapshot", "switch_node", "set_tun", "set_dns", "enable_kill_switch",
            "flush_dns_cache", "live_geo", "set_region", "verify"]
passed = 0


def check(condition: bool, label: str) -> None:
    global passed
    if not condition:
        raise AssertionError(label)
    passed += 1
    print(f"PASS {passed:02d} | {label}")


def fresh(cls=apply.DryRunBackend):
    dns._DRY_BACKEND = dns.DryRunBackend()
    backend = cls()
    apply._DRY_BACKEND = backend
    return backend


def original(backend):
    return copy.deepcopy(backend.current)


def expect_apply_failure(backend, label: str) -> str:
    before = original(backend)
    try:
        apply._apply_with_backend(NODE, backend)
    except apply.ApplyError as exc:
        message = str(exc)
    else:
        raise AssertionError(label + "：必须失败")
    check(backend.current == before, label + "：内存原值恢复")
    check(backend.events[-1] == "flush_dns_cache", label + "：最后仍尝试清缓存")
    return message


# 1. dry-run 九步顺序与固定公共报告字段。
backend = fresh()
report = apply._apply_with_backend(NODE, backend)
check(report.ok and report.dry_run, "dry-run 成功报告明确标注演练")
check(report.steps == EXPECTED, "九步公共 steps 顺序精确")
check(backend.events == EXPECTED[1:], "实际后端调用与九步顺序一致")
check(report.timezone == "America/Los_Angeles", "dry-run 合成时区仅用于 fixture")

# 2. 每个主步骤故障：除持续清缓存故障另测外，均应完整回滚并清恢复点。
for stage in ("switch_node", "set_tun", "set_dns", "enable_kill_switch",
              "live_geo", "set_region", "verify"):
    backend = fresh()
    backend.fail_on = stage
    message = expect_apply_failure(backend, "故障=" + stage)
    check("已执行回滚并清理 DNS 缓存" in message, "故障=" + stage + "：完整回滚口径")
    check(not backend.snapshot_data, "故障=" + stage + "：全成功后清恢复点")

# 3. 清缓存第一次失败、回滚第二次成功，不能因第一次失败跳过最后清理。
class TransientFlush(apply.DryRunBackend):
    def __init__(self):
        super().__init__()
        self.flush_calls = 0

    def flush_dns_cache(self):
        self.flush_calls += 1
        if self.flush_calls == 1:
            self.events.append("flush_dns_cache")
            raise apply.ApplyError("fixture: first flush failed")
        super().flush_dns_cache()

backend = fresh(TransientFlush)
message = expect_apply_failure(backend, "首次清缓存失败")
check(backend.flush_calls == 2, "回滚再次执行清缓存")
check(not backend.snapshot_data and "已执行回滚并清理 DNS 缓存" in message,
      "第二次清缓存成功后清恢复点")

# 4. 持续清缓存失败：其它撤销仍做，但恢复点必须保留。
backend = fresh()
backend.fail_on = "flush_dns_cache"
message = expect_apply_failure(backend, "持续清缓存失败")
check(bool(backend.snapshot_data), "清缓存失败保留恢复点")
check("回滚后 DNS 缓存清理失败" in message and "恢复未" not in message,
      "清缓存失败错误不被吞掉")

# 5. 核心恢复失败不阻断 v0.1 与最终清缓存，且保留恢复点。
backend = fresh()
backend.fail_on = "verify"
real_core_restore = dns.restore

def broken_core_restore():
    raise apply.ApplyError("fixture: core restore failed")

dns.restore = broken_core_restore
try:
    message = expect_apply_failure(backend, "核心恢复失败")
finally:
    dns.restore = real_core_restore
check(bool(backend.snapshot_data), "核心恢复失败保留 apply 恢复点")
check("DNS 核心恢复失败" in message, "核心恢复错误进入汇总")

# 6. v0.1 恢复与最终清缓存同时失败，两个错误都保留，且仍尝试所有撤销。
class DoubleRollbackFailure(apply.DryRunBackend):
    def __init__(self):
        super().__init__()
        self.fail_on = "verify"
        self.flush_calls = 0

    def restore(self, snapshot):
        self.events.extend(["disable_kill_switch", "restore_region", "restore_dns_tun_proxy"])
        self.current = {key: copy.deepcopy(snapshot[key]) for key in
                        ("timezone", "culture", "home_location", "dns", "tun", "proxy", "kill_switch")}
        return ["fixture: restore UNKNOWN"]

    def flush_dns_cache(self):
        self.flush_calls += 1
        self.events.append("flush_dns_cache")
        if self.flush_calls > 1:
            raise apply.ApplyError("fixture: rollback flush failed")

backend = fresh(DoubleRollbackFailure)
message = expect_apply_failure(backend, "恢复与清缓存双失败")
check("restore UNKNOWN" in message and "回滚后 DNS 缓存清理失败" in message,
      "双失败均进入错误汇总")
check(bool(backend.snapshot_data), "双失败保留恢复点")

# 7. clear_state 自身失败不能静默吞掉。
class ClearFailure(apply.DryRunBackend):
    def clear_state(self):
        raise apply.ApplyError("fixture: clear failed")

backend = fresh(ClearFailure)
backend.fail_on = "verify"
message = expect_apply_failure(backend, "恢复点清理失败")
check("恢复点清理失败" in message and "已执行回滚并清理 DNS 缓存" not in message,
      "clear_state 失败不伪报完整回滚")

# 8. 真路径编排使用假后端与假 GeoIP，只验证控制流，不是 Windows 验收。
class RealPathFixture(apply.DryRunBackend):
    dry_run = False

real_ip_geo = apply._ip_geo
try:
    backend = fresh(RealPathFixture)
    apply._ip_geo = lambda: {"country_code": "US", "timezone": "America/New_York",
                             "ip": "192.0.2.10", "geo": "fixture"}
    before = original(backend)
    report = apply._apply_with_backend(NODE, backend)
    check(report.steps == EXPECTED and backend.current["timezone"] == "America/New_York",
          "真实控制流按 GeoIP 而非节点名设置地区")
    check(backend.events.index("set_region") > backend.events.index("flush_dns_cache") >
          backend.events.index("enable_kill_switch") and
          report.steps.index("set_region") > report.steps.index("live_geo") >
          report.steps.index("flush_dns_cache"),
          "真实控制流地区严格位于防泄漏/清缓存/GeoIP 后")
    apply.restore()  # 只清理 dry-run 全局引用；以下各例独立 fresh。

    for label, geo in (
        ("非美国出口", {"country_code": "JP", "timezone": "Asia/Tokyo"}),
        ("出口时区缺失", {"country_code": "US", "timezone": ""}),
        ("出口时区不可映射", {"country_code": "US", "timezone": "Mars/Olympus"}),
    ):
        backend = fresh(RealPathFixture)
        apply._ip_geo = lambda geo=geo: geo
        message = expect_apply_failure(backend, label)
        check("set_region" not in backend.events, label + "：不得设置地区")
        check(not backend.snapshot_data, label + "：完整回滚后清恢复点")

    backend = fresh(RealPathFixture)
    def geo_timeout():
        raise apply.ApplyError("fixture: GeoIP timeout")
    apply._ip_geo = geo_timeout
    message = expect_apply_failure(backend, "GeoIP 异常")
    check("GeoIP timeout" in message and "set_region" not in backend.events,
          "GeoIP 异常不吞、不按节点名凑通过")
finally:
    apply._ip_geo = real_ip_geo

# 9. 手动 restore：清缓存失败仍已恢复 v0.1，保留点可重试。
backend = fresh()
apply._apply_with_backend(NODE, backend)
before = copy.deepcopy(backend.current)  # 已应用状态，仅用于确认后续确实变化。
original_snapshot = copy.deepcopy(backend.snapshot_data)
real_flush = backend.flush_dns_cache

def manual_flush_failure():
    raise apply.ApplyError("fixture: manual flush failed")

backend.flush_dns_cache = manual_flush_failure
try:
    apply.restore()
except apply.ApplyError as exc:
    manual_message = str(exc)
else:
    raise AssertionError("手动 restore 清缓存失败必须报错")
check("恢复后 DNS 缓存清理失败" in manual_message, "手动 restore 清缓存错误不吞")
check(backend.current["timezone"] == original_snapshot["timezone"] and
      backend.current["proxy"] == original_snapshot["proxy"] and
      not backend.current["kill_switch"], "手动 restore 清缓存失败不跳过 v0.1 恢复")
check(bool(backend.snapshot_data), "手动 restore 清缓存失败保留恢复点")
backend.flush_dns_cache = real_flush
restored = apply.restore()
check(restored.ok and restored.steps[-1] == "flush_dns_cache" and not backend.snapshot_data,
      "手动 restore 重试成功并清恢复点")

# 10. 手动 restore：核心失败仍恢复 v0.1 和清缓存，随后可重试核心。
backend = fresh()
apply._apply_with_backend(NODE, backend)
real_core_restore = dns.restore
dns.restore = broken_core_restore
try:
    apply.restore()
except apply.ApplyError as exc:
    manual_message = str(exc)
else:
    raise AssertionError("手动 restore 核心失败必须报错")
finally:
    dns.restore = real_core_restore
check("DNS 核心恢复失败" in manual_message and backend.events[-1] == "flush_dns_cache",
      "手动核心失败仍执行最终清缓存")
check(not backend.current["kill_switch"] and bool(backend.snapshot_data),
      "手动核心失败仍恢复 v0.1 并保留恢复点")
restored = apply.restore()
check(restored.ok and not backend.snapshot_data, "手动核心恢复重试闭环")

# 11. Windows 方法用假 _ps/假控制器验证严格信号，不调用 PowerShell。
def ps_failure(script, timeout=45):
    raise apply.ApplyError("fixture: Clear-DnsClientCache failed")

windows = apply.WindowsBackend.__new__(apply.WindowsBackend)
strict_scripts = []
windows._ps = lambda script, timeout=45: strict_scripts.append(script) or ""
windows.flush_dns_cache()
check(strict_scripts == ["Clear-DnsClientCache -ErrorAction Stop"],
      "Windows 清缓存使用 ErrorAction Stop")
windows._ps = ps_failure
try:
    windows.flush_dns_cache()
except apply.ApplyError as exc:
    check("Clear-DnsClientCache failed" in str(exc), "Windows 清缓存异常向上传递")
else:
    raise AssertionError("Windows 清缓存不得静默")

windows = apply.WindowsBackend.__new__(apply.WindowsBackend)
windows._ps = lambda script, timeout=45: check(False, "缺真实时区不得调用 _ps")
try:
    windows.set_region(NODE)
except apply.ApplyError as exc:
    check("必须提供真实出口时区" in str(exc), "Windows set_region 拒绝节点名兜底")
else:
    raise AssertionError("缺 target_tz 必须失败")

windows = apply.WindowsBackend.__new__(apply.WindowsBackend)
firewall_scripts = []
def firewall_remaining(script, timeout=45):
    firewall_scripts.append(script)
    return "1" if "Get-NetFirewallRule" in script else ""
windows._ps = firewall_remaining
try:
    windows.disable_kill_switch()
except apply.ApplyError as exc:
    check("回读仍存在" in str(exc), "Kill Switch 删除后回读非零即失败")
else:
    raise AssertionError("残留 Kill Switch 不得成功")
check("Get-NetFirewallRule -ErrorAction Stop" in firewall_scripts[-1],
      "Kill Switch 回读查询错误不被 SilentlyContinue 吞掉")

check(apply._matches_expected({"enable": True, "default": 1}, {"enable": True}),
      "Clash 回读允许新增默认字段")
check(not apply._matches_expected({"enable": False}, {"enable": True}),
      "Clash 回读拒绝原值不一致")

# 12. Windows restore 三类撤销相互独立：Kill Switch/地区失败仍进入 Clash 回读。
SNAPSHOT = {"timezone": "Pacific Standard Time", "culture": "zh-CN", "home_location": 45,
            "dns_config": {}, "tun": False, "tun_dns_hijack": [], "proxy": {}}

class FakeController:
    data = {}
    def try_request(self, method, path, payload=None):
        if (method, path) == ("GET", "/configs"):
            return {"dns": {}, "tun": {"enable": False, "dns-hijack": []}}
        return {}
    def selected(self, group):
        return ""
    def select(self, group, selected):
        return True
    def patch(self, payload):
        return True

for failure in ("kill", "region"):
    windows = apply.WindowsBackend.__new__(apply.WindowsBackend)
    windows.controller = FakeController()
    called = []
    def fake_ps(script, timeout=45, failure=failure):
        if "Get-NetFirewallRule" in script:
            return "1" if failure == "kill" else "0"
        if "Set-TimeZone" in script:
            called.append("region")
            if failure == "region":
                raise apply.ApplyError("fixture: region restore UNKNOWN")
        return ""
    windows._ps = fake_ps
    windows._restore_file = lambda snapshot: called.append("clash") or False
    errors = windows.restore(SNAPSHOT)
    check(len(errors) == 1, f"Windows {failure} 失败只保留对应错误")
    check("region" in called and "clash" in called,
          f"Windows {failure} 失败不跳过后续地区/Clash 撤销")

# 13. Windows verify 缺真实时区不能回退节点名。
real_collect = apply.collect_status
try:
    apply.collect_status = lambda **kwargs: apply.Status(
        ip="192.0.2.10", geo="fixture", timezone="America/Los_Angeles",
        dns_leak=False, tun=True, ok=True, country_code="US", latency_ms=1,
        exit_timezone="")
    windows = apply.WindowsBackend.__new__(apply.WindowsBackend)
    report = windows.verify(NODE)
    check(not report.ok and any("拒绝回退节点名称时区" in item for item in report.errors),
          "Windows verify 缺真实时区保持失败")
finally:
    apply.collect_status = real_collect

print(f"=== GAP-1/2 离线故障矩阵 {passed}/{passed} PASS ===")
print("SCOPE: 内存 DryRun + RealPathFixture + 假 PowerShell/Clash 回读；未访问真实 GeoIP，未修改 Windows。")
