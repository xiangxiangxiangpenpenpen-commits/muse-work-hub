#!/usr/bin/env python3
"""PROJECT_DOCS 接口、流程与技术细节的可重放静态/假后端审计探针。"""
from __future__ import annotations

import argparse
import contextlib
import inspect
import io
import os
from pathlib import Path
import sys

os.environ["USENV_DRY_RUN"] = "1"
os.environ["USENV_PROBE_LIVE"] = "0"
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "us-env"))

from us_env import apply, browser_profile, diagnostics, dns, gui, health, main, nodes, time_sync, tray  # noqa: E402


def line_of(obj: object) -> int | str:
    try:
        return inspect.getsourcelines(obj)[1]  # type: ignore[arg-type]
    except (OSError, TypeError):
        return "?"


def main_probe(expect_fixed: bool) -> int:
    print("MODE=" + ("post-fix assertions" if expect_fixed else "baseline observation"))
    print("说明：全部网络/系统后端均为假实现；没有公网请求、Windows 命令或真实系统修改。")
    interfaces = [
        ("tray.WindowsTray", tray.WindowsTray),
        ("tray.SingleInstanceServer", tray.SingleInstanceServer),
        ("tray.try_focus_existing", tray.try_focus_existing),
        ("nodes.discover_configs", nodes.discover_configs),
        ("nodes.load_nodes", nodes.load_nodes),
        ("nodes.is_noise_node", nodes.is_noise_node),
        ("nodes.node_purity_score", nodes.node_purity_score),
        ("health.probe", health.probe),
        ("health.rank", health.rank),
        ("health.best", health.best),
        ("health.score_breakdown", health.score_breakdown),
        ("apply.apply", apply.apply),
        ("apply.apply_clean", apply.apply_clean),
        ("apply.restore", apply.restore),
        ("apply.status", apply.status),
        ("apply.sync_timezone_to_exit", apply.sync_timezone_to_exit),
        ("dns.apply", dns.apply),
        ("dns.restore", dns.restore),
        ("dns.query_doh", dns.query_doh),
        ("time_sync.apply", time_sync.apply),
        ("time_sync.restore", time_sync.restore),
        ("time_sync.status", time_sync.status),
        ("browser_profile.apply", browser_profile.apply),
        ("browser_profile.restore", browser_profile.restore),
        ("browser_profile.status", browser_profile.status),
        ("browser_profile.launch", browser_profile.launch),
        ("gui.Backend", gui.Backend),
        ("gui.App", gui.App),
        ("gui.selftest", gui.selftest),
        ("gui.v03_selftest", gui.v03_selftest),
        ("gui.App.hide_to_tray", gui.App.hide_to_tray),
        ("gui.App._tick_auto_tz", gui.App._tick_auto_tz),
        ("diagnostics.collect", diagnostics.collect),
        ("diagnostics.doctor", getattr(diagnostics, "doctor", None)),
    ]
    print("\n== §3 接口存在性与最终源码行 ==")
    missing = []
    for name, obj in interfaces:
        exists = callable(obj)
        print(f"{name}: {'PASS' if exists else 'MISSING'}; line={line_of(obj) if exists else '-'}")
        if not exists:
            missing.append(name)
    assert missing in ([], ["diagnostics.doctor"]), missing
    if expect_fixed:
        assert not missing, missing

    print("\n== §4.1 节点关键词与评分 ==")
    doc_noise = {"剩余流量", "套餐到期", "到期", "官网", "订阅", "重置", "客服", "频道", "TRAFFIC", "EXPIRE", "RESET"}
    doc_pure = {"家宽", "住宅", "原生", "ISP", "双ISP", "静态", "纯净", "独享", "NATIVE", "RESIDENTIAL"}
    doc_dirty = {"0.1倍", "0.2倍", "0.3倍", "0.5倍", "0.1X", "公益", "免费", "共享"}
    print("documented_noise_subset=", doc_noise <= set(nodes._NOISE_HINTS))
    print("documented_pure_subset=", doc_pure <= set(nodes._PURE_HINTS))
    print("documented_dirty_subset=", doc_dirty <= set(nodes._DIRTY_HINTS))
    for name in ("美国 原生 ISP", "美国 普通", "美国 0.1倍 共享", "套餐到期"):
        print(name, "noise=", nodes.is_noise_node(name), "score=", nodes.node_purity_score(name))
    assert doc_noise <= set(nodes._NOISE_HINTS)
    assert doc_pure <= set(nodes._PURE_HINTS)
    assert doc_dirty <= set(nodes._DIRTY_HINTS)
    assert nodes.node_purity_score("美国 原生 ISP") == (95, "原生/纯净")
    assert nodes.node_purity_score("美国 普通") == (70, "常规")
    assert nodes.node_purity_score("美国 0.1倍 共享") == (30, "低倍率/共享")
    print("health_weights=", health.W_LATENCY, health.W_SPEED,
          "purity_bonus(95/70/30)=", health._purity_bonus(95), health._purity_bonus(70), health._purity_bonus(30))

    print("\n== tray / 时区 / 状态目录 / 浏览器静态契约 ==")
    print("single_instance_port=", tray.SINGLE_INSTANCE_PORT)
    print("hide_to_tray_withdraw=", "self.withdraw()" in inspect.getsource(gui.App.hide_to_tray))
    tick_source = inspect.getsource(gui.App._tick_auto_tz)
    print("auto_tz_after_45000=", "self.after(45000, self._tick_auto_tz)" in tick_source)
    print("auto_tz_calls_sync=", "sync_timezone_to_exit()" in tick_source)
    print("auto_tz_ip_change_gate=", "ip != self._last_auto_ip" in tick_source)
    print("auto_tz_timezone_only_change_can_trigger=", "or win_tz != cur_tz" in tick_source)
    print("auto_tz_explicit_isolation_gate=", any(x in tick_source for x in ("_isolated", "isolation_active", "apply_active")))
    assert tray.SINGLE_INSTANCE_PORT == 39471
    assert "self.after(45000, self._tick_auto_tz)" in tick_source
    print("iana_primary=", apply._iana_to_windows_tz("America/New_York"))
    print("iana_extra=", apply._iana_to_windows_tz("Asia/Shanghai"))
    print("dotnet_fallback_present=", "TryConvertIanaIdToWindowsId" in inspect.getsource(apply._iana_to_windows_tz))
    region_source = inspect.getsource(apply.WindowsBackend.set_region)
    print("set_region_commands=", {x: x in region_source for x in ("Set-TimeZone", "Set-Culture", "Set-WinHomeLocation")})
    sync_source = inspect.getsource(apply.sync_timezone_to_exit)
    print("sync_us_only_culture_home=", 'if country == "US"' in sync_source)
    print("apply_state_path_source_line=", line_of(apply.WindowsBackend._default_state_path))
    print("dns_state_path_source_line=", line_of(dns._default_state_path))
    print("time_state_path_source_line=", line_of(time_sync._state_path))
    print("browser_default_backend_source_line=", line_of(browser_profile._default_backend))
    print("browser_preferences=", browser_profile._preferences())

    print("\n== apply_clean / _apply_with_backend 成功链（假后端） ==")
    events: list[str] = []
    node = nodes.Node("FIXTURE-US", "fixture.invalid", 443, "ss", "US", "America/New_York")

    class FakeBackend:
        dry_run = False
        def snapshot(self):
            events.append("snapshot")
            return {"state_version": 1, "proxy": {}}
        def save_snapshot(self, snapshot):
            events.append("save_snapshot")
        def switch_node(self, value):
            events.append("switch_node")
        def set_tun(self, enabled=True):
            events.append("set_tun")
        def set_dns(self):
            events.append("backend.set_dns")
        def set_region(self, value, target_tz=None):
            events.append("set_region:" + str(target_tz or value.timezone))
        def enable_kill_switch(self):
            events.append("enable_kill_switch")
        def flush_dns_cache(self):
            events.append("flush_dns_cache")
        def verify(self, value, expected_tz=None):
            events.append("verify:" + str(expected_tz))
            return apply.ApplyReport(value, "FIXTURE", "FIXTURE", "FIXTURE", False, True, ok=True)
        def restore(self, snapshot):
            events.append("restore")
            return []
        def clear_state(self):
            events.append("clear_state")

    real_dns_apply, real_geo = dns.apply, apply._ip_geo
    try:
        dns.apply = lambda: events.append("dns_core.apply")  # type: ignore[assignment]
        def fake_geo():
            events.append("geo")
            return {"timezone": "America/Chicago"}
        apply._ip_geo = fake_geo  # type: ignore[assignment]
        report = apply._apply_with_backend(node, FakeBackend())
    finally:
        dns.apply, apply._ip_geo = real_dns_apply, real_geo
    assert report.ok
    print("events=", events)
    print("browser_profile_in_core_chain=", any("profile" in event for event in events))
    backend_apply_source = inspect.getsource(gui.Backend.apply)
    print("gui_profile_after_core_return=", backend_apply_source.index("report = apply_fn(node)") < backend_apply_source.index("self.profile_apply(browser)"))
    print("gui_profile_failure_only_logs=", "独立浏览器档案准备失败" in backend_apply_source)

    print("\n== 失败回滚顺序（继承真实 WindowsBackend.restore，其它均为假后端） ==")
    rollback_events: list[str] = []

    class FakeController:
        def select(self, group, selected):
            return True
        def patch(self, payload):
            return True

    class FakeRollbackBackend(apply.WindowsBackend):
        dry_run = False
        def __init__(self):
            self.controller = FakeController()
        def snapshot(self):
            rollback_events.append("snapshot")
            return {"timezone": "China Standard Time", "culture": "zh-CN", "home_location": 45,
                    "dns_config": {}, "tun_dns_hijack": [], "tun": False, "proxy": {}}
        def save_snapshot(self, snapshot):
            rollback_events.append("save_snapshot")
        def switch_node(self, value):
            rollback_events.append("switch_node")
        def set_tun(self, enabled=True):
            rollback_events.append("set_tun")
        def set_dns(self):
            rollback_events.append("backend.set_dns")
        def set_region(self, value, target_tz=None):
            rollback_events.append("set_region:" + str(target_tz or value.timezone))
        def enable_kill_switch(self):
            rollback_events.append("enable_kill_switch")
        def flush_dns_cache(self):
            rollback_events.append("flush_dns_cache")
        def verify(self, value, expected_tz=None):
            rollback_events.append("verify")
            return apply.ApplyReport(value, "FIXTURE", "FIXTURE", "FIXTURE", None, None,
                                     ok=False, errors=["FIXTURE_VERIFY_FAILED"])
        def disable_kill_switch(self):
            rollback_events.append("disable_kill_switch")
        def _ps(self, script, timeout=45):
            if "Set-TimeZone" in script:
                rollback_events.append("restore_region")
            return ""
        def _restore_file(self, snapshot):
            rollback_events.append("restore_clash_file")
            return False
        def clear_state(self):
            rollback_events.append("clear_state")

    real_dns_apply, real_dns_restore, real_geo = dns.apply, dns.restore, apply._ip_geo
    try:
        dns.apply = lambda: rollback_events.append("dns_core.apply")  # type: ignore[assignment]
        dns.restore = lambda: rollback_events.append("dns_core.restore")  # type: ignore[assignment]
        def fake_geo_rollback():
            rollback_events.append("geo")
            return {"timezone": "America/Chicago"}
        apply._ip_geo = fake_geo_rollback  # type: ignore[assignment]
        try:
            apply._apply_with_backend(node, FakeRollbackBackend())
        except apply.ApplyError as exc:
            print("expected_failure=", str(exc))
        else:
            raise AssertionError("verify fixture must fail")
    finally:
        dns.apply, dns.restore, apply._ip_geo = real_dns_apply, real_dns_restore, real_geo
    rollback_start = rollback_events.index("dns_core.restore")
    print("rollback_events=", rollback_events[rollback_start:])
    print("rollback_flush_after_failure=", "flush_dns_cache" in rollback_events[rollback_start:])

    print("\n== diagnostics.collect / doctor 包装 ==")
    source = nodes.ConfigSource(Path("fixture.yaml"), "fixture")
    fixture_node = nodes.Node("FIXTURE", "fixture.invalid", 443, "ss", "US", "America/New_York")
    kwargs = dict(sandbox_report={"ok": False, "dry_run": True, "errors": ["DRY_RUN"]},
                  source_loader=lambda: [source], node_loader=lambda _: [fixture_node])
    collected = diagnostics.collect(**kwargs)
    print("collect_ok/node_count/note=", collected["ok"], collected["configuration"]["us_node_count"], collected["note"])
    doctor = getattr(diagnostics, "doctor", None)
    if callable(doctor):
        with contextlib.redirect_stdout(io.StringIO()):
            via_doctor = doctor(**kwargs)
        comparable = lambda value: {k: v for k, v in value.items() if k != "checked_at"}
        print("doctor_matches_collect_except_timestamp=", comparable(via_doctor) == comparable(collected))
        if expect_fixed:
            assert comparable(via_doctor) == comparable(collected)
    else:
        print("doctor_matches_collect_except_timestamp=NOT_RUN_MISSING")
    print("main_doctor_uses_public_wrapper=", "diagnostics.doctor()" in inspect.getsource(main.main))
    print("gui_doctor_uses_public_wrapper=", '.collect()' not in inspect.getsource(gui.Backend.doctor))

    print("\n== health.score_breakdown 与纯净度排序一致性 ==")
    dirty = nodes.Node("US 0.1倍 共享", "dirty.invalid", 443, "ss", "US", "America/New_York")
    pure = nodes.Node("US 原生 ISP", "pure.invalid", 443, "ss", "US", "America/New_York")
    purity_results = {
        dirty.name: health.ProbeResult(dirty, 20.0, 50.0, True),
        pure.name: health.ProbeResult(pure, 40.0, 100.0, True),
    }
    real_probe = health.probe
    try:
        health.probe = lambda value: purity_results[value.name]  # type: ignore[assignment]
        purity_ranked = health.rank([dirty, pure])
    finally:
        health.probe = real_probe
    purity_breakdown = [health.score_breakdown(value, purity_ranked) for value in purity_ranked]
    print("purity_rank_order=", [value.node.name for value in purity_ranked])
    print("purity_breakdown_totals=", [(value["node"], value["total"]) for value in purity_breakdown])
    print("purity_breakdown_fields=", [{k: value.get(k) for k in ("purity", "purity_label", "purity_bonus")}
                                      for value in purity_breakdown])
    assert purity_ranked[0].node.name == pure.name
    if expect_fixed:
        assert purity_breakdown[0]["total"] > purity_breakdown[1]["total"]

    print("\n== health 自测强制 dry-run ==")
    health_test_source = inspect.getsource(health._selftest)
    forced = "global LIVE" in health_test_source and "LIVE = False" in health_test_source
    print("health_selftest_wrapper_forces_dry=", forced)
    if expect_fixed:
        assert forced
        old_live = health.LIVE
        health.LIVE = True
        try:
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                rc = health._selftest()
            assert rc == 0 and health.LIVE is True
            assert "模式：dry-run" in output.getvalue()
            print("health_selftest_live_true_entry_rc=0; inside_forced_dry=True; caller_live_restored=True")
        finally:
            health.LIVE = old_live
        assert health.LIVE == old_live
        print("health_live_global_restored=", health.LIVE)

    print("\n== 文档覆盖缺口 ==")
    docs = (ROOT / "us-env" / "PROJECT_DOCS.md").read_text(encoding="utf-8")
    print("project_docs_mentions_sandbox=", "sandbox" in docs.casefold() or "沙箱" in docs)
    print("sandbox_spec_exists=", (ROOT / "us-env" / "us_env" / "sandbox_spec.py").is_file())
    print("preflight_exists=", (ROOT / "us-env" / "us_env" / "preflight.py").is_file())
    print("sandbox_direction_decided_by_this_probe=False")
    print("\nAUDIT_PROBE_RC=0")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--expect-fixed", action="store_true")
    args = parser.parse_args()
    raise SystemExit(main_probe(args.expect_fixed))
