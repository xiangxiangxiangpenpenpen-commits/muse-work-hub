# -*- coding: utf-8 -*-
"""WorkBuddy 独立边界探针（22:05 档）：home-guest-exit-verify 解析器严格性与失败关闭。"""
import json
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "us-env"))

from us_env import sandboxie_backend as sb  # noqa: E402

SPEC = sb.SandboxSpec(
    transaction_id=str(uuid.uuid4()), browser="chrome",
    browser_path=r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    user_data_dir=r"C:\Users\test\AppData\Local\UsEnvProfile",
    profile_name="probe",
    closed_file_paths=(r"C:\Users\test\AppData\Local\UsEnvProfile\cookies",),
    closed_key_paths=(r"HKEY_CURRENT_USER\Software\UsEnvProbe",),
)
START = r"C:\Program Files\Sandboxie-Plus\Start.exe"

results = []


def check(name, cond):
    results.append((name, bool(cond)))
    print(f"EDGE [{'%02d' % len(results)}/{len(results) + 0}] {name}={'PASS' if cond else 'FAIL'}")


def active_raw(**over):
    base = {
        "SchemaVersion": 1, "TransactionId": SPEC.transaction_id, "BoxName": SPEC.box_name,
        "Source": "sandboxie_start", "Phase": "proxy_active",
        "ExitIP": "203.0.113.7", "CountryCode": "US", "ViaProxy": True,
        "DNSViaProxy": True, "DoHDirectBlocked": True, "TCP53DirectBlocked": True,
        "UDP53DirectBlocked": True,
    }
    for k, v in over.items():
        if v is _DEL:
            base.pop(k, None)
        else:
            base[k] = v
    return json.dumps(base)


def stopped_raw(**over):
    base = {
        "SchemaVersion": 1, "TransactionId": SPEC.transaction_id, "BoxName": SPEC.box_name,
        "Source": "sandboxie_start", "Phase": "proxy_stopped",
        "ProxyStopConfirmed": False, "ProxyRestartConfirmed": False,
        "DirectConnectObserved": False, "DirectDNSObserved": False, "DirectExitIP": None,
    }
    for k, v in over.items():
        if v is _DEL:
            base.pop(k, None)
        else:
            base[k] = v
    return json.dumps(base)


_DEL = object()

# A. normalize_exit_ip
check("A1_zone_suffix_rejected", sb.normalize_exit_ip("fe80::1%12") is None)
check("A2_loopback_multicast_linklocal_rejected",
      sb.normalize_exit_ip("127.0.0.1") is None and sb.normalize_exit_ip("224.0.0.1") is None
      and sb.normalize_exit_ip("169.254.1.1") is None and sb.normalize_exit_ip("0.0.0.0") is None)
check("A3_valid_compressed", sb.normalize_exit_ip("203.0.113.7") == "203.0.113.7"
      and sb.normalize_exit_ip(" 203.0.113.7 ") == "203.0.113.7")

# B. parse_guest_active_probe 严格性
r = sb.parse_guest_active_probe(active_raw(), SPEC, "198.51.100.1")
check("B1_valid_all_pass", r is not None and r["ok"] is True
      and set(r["checks"]) == {"exit_ip", "dns_proxy", "doh_direct_blocked", "port_53_direct_blocked"}
      and all(v is True for v in r["checks"].values())
      and r["source"] == "sandboxie_start" and r["host_source"] == "core_apply_live_geo"
      and "203.0.113" not in json.dumps(r) and "198.51.100" not in json.dumps(r))
check("B2_extra_field_rejected", sb.parse_guest_active_probe(
    active_raw(Extra="x"), SPEC, "198.51.100.1") is None)
check("B3_missing_field_rejected", sb.parse_guest_active_probe(
    active_raw(DNSViaProxy=_DEL), SPEC, "198.51.100.1") is None)
check("B4_host_source_forgery_rejected", sb.parse_guest_active_probe(
    active_raw(Source="host_core"), SPEC, "198.51.100.1") is None)
check("B5_transaction_mismatch_rejected", sb.parse_guest_active_probe(
    active_raw(TransactionId=str(uuid.uuid4())), SPEC, "198.51.100.1") is None)
check("B6_non_strict_bool_rejected", sb.parse_guest_active_probe(
    active_raw(ViaProxy=1), SPEC, "198.51.100.1") is None)
check("B7_bad_ip_rejected", sb.parse_guest_active_probe(
    active_raw(ExitIP="999.9.9.9"), SPEC, "198.51.100.1") is None
    and sb.parse_guest_active_probe(active_raw(ExitIP="127.0.0.1"), SPEC, "198.51.100.1") is None)
check("B8_lowercase_country_rejected", sb.parse_guest_active_probe(
    active_raw(CountryCode="us"), SPEC, "198.51.100.1") is None)
r = sb.parse_guest_active_probe(active_raw(), SPEC, "not-an-ip")
check("B9_host_ip_unknown_fail_closed", r is not None and r["ok"] is False
      and "GUEST_HOST_EXIT_UNKNOWN" in r["unknowns"])
r = sb.parse_guest_active_probe(active_raw(ViaProxy=False, ExitIP="198.51.100.1"), SPEC, "198.51.100.1")
check("B10_same_ip_no_proxy_unattributed", r is not None and r["ok"] is False
      and "GUEST_EXIT_IP_UNATTRIBUTED" in r["errors"])
r = sb.parse_guest_active_probe(active_raw(CountryCode="GB"), SPEC, "198.51.100.1")
check("B11_country_mismatch_error", r is not None and "GUEST_EXIT_COUNTRY_MISMATCH" in r["errors"])
check("B12_non_json_output_rejected", sb.parse_guest_active_probe(
    "junk\n" + active_raw(), SPEC, "198.51.100.1") is None
    and sb.parse_guest_active_probe(None, SPEC, "198.51.100.1") is None)

# C. parse_guest_stopped_probe：停止/恢复不可由来宾自称
r = sb.parse_guest_stopped_probe(stopped_raw(), SPEC)
check("C1_guest_cannot_self_claim_stop", r is not None and r["ok"] is False
      and "GUEST_PROXY_STOP_UNCONFIRMED" in r["unknowns"]
      and "GUEST_PROXY_RESTART_UNCONFIRMED" in r["unknowns"])
r = sb.parse_guest_stopped_probe(stopped_raw(ProxyStopConfirmed=True, ProxyRestartConfirmed=True), SPEC)
check("C2_host_overridden_recovery_pass", r is not None and r["ok"] is True
      and r["checks"] == {"proxy_stop_no_direct": True})
r = sb.parse_guest_stopped_probe(
    stopped_raw(ProxyStopConfirmed=True, ProxyRestartConfirmed=True, DirectExitIP="203.0.113.9"), SPEC)
check("C3_direct_ip_observed_error", r is not None and r["ok"] is False
      and "GUEST_DIRECT_FALLBACK_OBSERVED" in r["errors"])
r = sb.parse_guest_stopped_probe(
    stopped_raw(ProxyStopConfirmed=True, ProxyRestartConfirmed=True, DirectDNSObserved=True), SPEC)
check("C4_direct_dns_observed_error", r is not None and "GUEST_DIRECT_FALLBACK_OBSERVED" in r["errors"])
check("C5_invalid_direct_ip_rejected", sb.parse_guest_stopped_probe(
    stopped_raw(DirectExitIP="not-ip"), SPEC) is None)

# D. 命令构建边界
cmd = sb.guest_active_probe_command(SPEC, START)
check("D1_active_command_shape", cmd[0] == START and cmd[1] == "/box:" + SPEC.box_name
      and cmd[2] == "/wait" and cmd[-3] == SPEC.transaction_id and cmd[-2] == SPEC.box_name
      and cmd[-1] == "proxy_active")
cmd = sb.guest_proxy_stopped_probe_command(SPEC, START)
check("D2_stopped_command_wrapper_shape", cmd[0] == "powershell.exe" and START in cmd
      and SPEC.transaction_id in cmd and SPEC.box_name in cmd)

fails = [n for n, ok in results if not ok]
print(f"EDGE_SUMMARY={len(results) - len(fails)}/{len(results)} PASS · failures={len(fails)}")
sys.exit(1 if fails else 0)
