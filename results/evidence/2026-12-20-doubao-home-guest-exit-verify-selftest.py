#!/usr/bin/env python3
"""home-guest-exit-verify 续编号离线自测 [127]-[145]；禁止真实外部命令。"""
from pathlib import Path
import copy
import json
import os
import subprocess
import sys
import tempfile
import uuid

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "us-env"))
from us_env import apply as apply_engine  # noqa: E402
from us_env import dns as dns_core  # noqa: E402
from us_env import home_isolation as home  # noqa: E402
from us_env import sandboxie_backend as s  # noqa: E402
from us_env.nodes import Node  # noqa: E402

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
START = r"C:\Program Files\Sandboxie-Plus\Start.exe"
INI = r"C:\Program Files\Sandboxie-Plus\SbieIni.exe"
TOOLS = {"start_exe": START, "sbieini_exe": INI}
HOST_IP = "198.51.100.10"
GUEST_IP = "203.0.113.8"
NODE = Node("DRY-US", "dry-run.invalid", 443, "ss", "US", "America/New_York")
LAST = 145
results = []


def make_spec():
    return s.make_transaction_spec(
        str(uuid.uuid4()), "chrome", CHROME,
        r"C:\Users\Test\AppData\Local\UsEnv\home-isolation\txn\ChromeUserData",
        r"C:\Users\Test\AppData\Local", r"C:\Users\Test",
    )


def active_payload(spec, **changes):
    value = {
        "SchemaVersion": 1, "TransactionId": spec.transaction_id, "BoxName": spec.box_name,
        "Source": "sandboxie_start", "Phase": "proxy_active", "ExitIP": GUEST_IP,
        "CountryCode": "US", "ViaProxy": True, "DNSViaProxy": True,
        "DoHDirectBlocked": True, "TCP53DirectBlocked": True, "UDP53DirectBlocked": True,
    }
    value.update(changes)
    return value


def stopped_payload(spec, **changes):
    value = {
        "SchemaVersion": 1, "TransactionId": spec.transaction_id, "BoxName": spec.box_name,
        "Source": "sandboxie_start", "Phase": "proxy_stopped", "ProxyStopConfirmed": True,
        "ProxyRestartConfirmed": True, "DirectConnectObserved": False,
        "DirectDNSObserved": False, "DirectExitIP": None,
    }
    value.update(changes)
    return value


def encoded(value):
    return value if isinstance(value, str) else json.dumps(value)


def run_real_verify(spec=None, active=None, stopped=None, active_error=None, stopped_error=None,
                    recovery=None, recovery_error=None):
    spec = spec or make_spec()
    active = active_payload(spec) if active is None else active
    stopped = stopped_payload(spec) if stopped is None else stopped
    recovery = copy.deepcopy(active) if recovery is None else recovery
    commands = []
    labels = []
    active_calls = [0]
    life = home.SandboxieLifecycle()

    def fake_run(command):
        commands.append(command)
        if command == s.guest_active_probe_command(spec, START):
            active_calls[0] += 1
            if active_calls[0] == 1:
                labels.append("active")
                if active_error is not None:
                    raise active_error
                return encoded(active)
            labels.append("recovery")
            if recovery_error is not None:
                raise recovery_error
            return encoded(recovery)
        if command == s.guest_proxy_stopped_probe_command(spec, START):
            labels.append("stopped")
            if stopped_error is not None:
                raise stopped_error
            return encoded(stopped)
        raise AssertionError("UNPLANNED_COMMAND")

    life._run = fake_run
    try:
        report = life.verify_guest_network(spec=spec, tools=TOOLS, host_exit_ip=HOST_IP)
    except home.HomeIsolationError as exc:
        report = exc
    return report, commands, labels


def check(number, name, condition):
    results.append((number, name, bool(condition)))
    print(f"CHECK [{number}/{LAST}] {name}={'PASS' if condition else 'FAIL'}")


def good_preflight(inspector, *, deployment_record=None):
    return {"ok": True, "dry_run": True, "errors": [], "browser": "chrome",
            "browser_path": CHROME, **TOOLS}


class EngageLifecycle(home.DryRunLifecycle):
    def __init__(self, log, mode="pass"):
        self.log = log
        self.mode = mode

    def configure(self, *, spec, tools):
        self.log.append("configure")
        return {"steps": ["sandbox_configure"]}

    def launch(self, *, spec, tools):
        self.log.append("launch")
        return {"steps": ["browser_launch"], "pids": [4321]}

    def verify_guest_network(self, *, spec, tools, host_exit_ip):
        self.log.append("verify")
        if self.mode == "unknown":
            raise home.HomeIsolationError(
                "GUEST_NETWORK_VERIFY_FAILED", unknowns=["GUEST_ACTIVE_OUTPUT_UNKNOWN"],
            )
        if self.mode == "malformed":
            return {"ok": True}
        return {
            "ok": True, "source": "dry_run_synthetic", "host_source": "dry_run_synthetic",
            "checks": {name: True for name in home._GUEST_CHECK_NAMES},
            "steps": ["dry_guest_network_verified"], "errors": [], "unknowns": [],
        }

    def cleanup(self, *, spec, tools):
        self.log.append("cleanup")
        return {"steps": ["sandbox_terminate", "sandbox_delete_readback"],
                "errors": [], "unknowns": []}


class MissingVerifier:
    def __init__(self, log):
        self.log = log

    def configure(self, *, spec, tools):
        self.log.append("configure")
        return {"steps": ["sandbox_configure"]}

    def launch(self, *, spec, tools):
        self.log.append("launch")
        return {"steps": ["browser_launch"], "pids": [4321]}

    def cleanup(self, *, spec, tools):
        self.log.append("cleanup")
        return {"steps": ["sandbox_terminate", "sandbox_delete_readback"],
                "errors": [], "unknowns": []}


def reset():
    apply_engine._DRY_BACKEND = apply_engine.DryRunBackend()
    dns_core._DRY_BACKEND = dns_core.DryRunBackend()
    home._LAST_REPORT = {}


def main():
    original_run = subprocess.run
    subprocess.run = lambda *a, **k: (_ for _ in ()).throw(AssertionError("REAL_COMMAND_FORBIDDEN"))
    try:
        spec = make_spec()
        active_cmd = s.guest_active_probe_command(spec, START)
        stopped_cmd = s.guest_proxy_stopped_probe_command(spec, START)
        check(127, "START_BOX_COMMAND_AND_PROXY_RECOVERY_PLAN",
              active_cmd[:3] == [START, "/box:" + spec.box_name, "/wait"]
              and active_cmd[3] == "powershell.exe"
              and stopped_cmd[0] == "powershell.exe"
              and '& $start ("/box:" + $box)' in s._PS_GUEST_PROXY_STOP_WRAPPER
              and "finally" in s._PS_GUEST_PROXY_STOP_WRAPPER
              and "Stop-Process" in s._PS_GUEST_PROXY_STOP_WRAPPER
              and "WScript.Shell" in s._PS_GUEST_PROXY_STOP_WRAPPER)

        active = s.parse_guest_active_probe(encoded(active_payload(spec)), spec, HOST_IP)
        stopped = s.parse_guest_stopped_probe(encoded(stopped_payload(spec)), spec)
        combined = dict(active["checks"])
        combined.update(stopped["checks"])
        check(128, "FIVE_GUEST_CHECKS_PASS_AND_NO_RAW_IP_REPORT",
              active["ok"] and stopped["ok"] and set(combined) == set(home._GUEST_CHECK_NAMES)
              and all(combined.values())
              and GUEST_IP not in json.dumps(active) and HOST_IP not in json.dumps(active))

        same_host = active_payload(spec, ExitIP=HOST_IP, ViaProxy=False)
        parsed = s.parse_guest_active_probe(encoded(same_host), spec, HOST_IP)
        check(129, "SAME_HOST_WITHOUT_PROXY_ATTRIBUTION_FAILS",
              not parsed["ok"] and "GUEST_EXIT_IP_UNATTRIBUTED" in parsed["errors"]
              and not parsed["checks"]["exit_ip"])

        parsed = s.parse_guest_active_probe(
            encoded(active_payload(spec, DNSViaProxy=False)), spec, HOST_IP,
        )
        check(130, "GUEST_DNS_NOT_PROXY_FAILS",
              not parsed["ok"] and "GUEST_DNS_PROXY_UNCONFIRMED" in parsed["errors"])

        parsed = s.parse_guest_active_probe(
            encoded(active_payload(spec, DoHDirectBlocked=False)), spec, HOST_IP,
        )
        check(131, "DOH_DIRECT_AVAILABLE_FAILS",
              not parsed["ok"] and "GUEST_DOH_DIRECT_NOT_BLOCKED" in parsed["errors"])

        tcp = s.parse_guest_active_probe(
            encoded(active_payload(spec, TCP53DirectBlocked=False)), spec, HOST_IP,
        )
        udp = s.parse_guest_active_probe(
            encoded(active_payload(spec, UDP53DirectBlocked=False)), spec, HOST_IP,
        )
        check(132, "TCP_OR_UDP_53_DIRECT_AVAILABLE_FAILS",
              "GUEST_PORT_53_DIRECT_NOT_BLOCKED" in tcp["errors"]
              and "GUEST_PORT_53_DIRECT_NOT_BLOCKED" in udp["errors"]
              and not tcp["checks"]["port_53_direct_blocked"]
              and not udp["checks"]["port_53_direct_blocked"])

        fallback_reports = [
            s.parse_guest_stopped_probe(encoded(stopped_payload(spec, DirectConnectObserved=True)), spec),
            s.parse_guest_stopped_probe(encoded(stopped_payload(spec, DirectDNSObserved=True)), spec),
            s.parse_guest_stopped_probe(encoded(stopped_payload(spec, DirectExitIP=HOST_IP)), spec),
        ]
        check(133, "ANY_DIRECT_FALLBACK_FAILS",
              all("GUEST_DIRECT_FALLBACK_OBSERVED" in report["errors"]
                  and not report["checks"]["proxy_stop_no_direct"] for report in fallback_reports))

        stop_unknown = s.parse_guest_stopped_probe(
            encoded(stopped_payload(spec, ProxyStopConfirmed=False)), spec,
        )
        restart_unknown = s.parse_guest_stopped_probe(
            encoded(stopped_payload(spec, ProxyRestartConfirmed=False)), spec,
        )
        check(134, "PROXY_STOP_OR_RESTART_UNCONFIRMED_IS_UNKNOWN",
              "GUEST_PROXY_STOP_UNCONFIRMED" in stop_unknown["unknowns"]
              and "GUEST_PROXY_RESTART_UNCONFIRMED" in restart_unknown["unknowns"]
              and not stop_unknown["ok"] and not restart_unknown["ok"])

        malformed = [None, "", "not-json", "[]", {"unexpected": True}]
        check(135, "ACTIVE_OUTPUT_STRICT_UNKNOWN",
              all(s.parse_guest_active_probe(item, spec, HOST_IP) is None for item in malformed))

        bad_bool = active_payload(spec, ViaProxy=1)
        bad_ip = active_payload(spec, ExitIP="not-an-ip")
        extra = active_payload(spec, HostExitIP=HOST_IP)
        host_unknown = s.parse_guest_active_probe(encoded(active_payload(spec)), spec, "DRY-RUN")
        check(136, "STRICT_TYPES_IP_AND_HOST_UNKNOWN",
              s.parse_guest_active_probe(encoded(bad_bool), spec, HOST_IP) is None
              and s.parse_guest_active_probe(encoded(bad_ip), spec, HOST_IP) is None
              and s.parse_guest_active_probe(encoded(extra), spec, HOST_IP) is None
              and host_unknown is not None and not host_unknown["ok"]
              and "GUEST_HOST_EXIT_UNKNOWN" in host_unknown["unknowns"])

        host_source = active_payload(spec, Source="host")
        foreign = active_payload(spec, BoxName="UsEnv_FOREIGN")
        stopped_host = stopped_payload(spec, Source="host")
        check(137, "HOST_OR_FOREIGN_TRANSACTION_CANNOT_IMPERSONATE_GUEST",
              s.parse_guest_active_probe(encoded(host_source), spec, HOST_IP) is None
              and s.parse_guest_active_probe(encoded(foreign), spec, HOST_IP) is None
              and s.parse_guest_stopped_probe(encoded(stopped_host), spec) is None)

        report, commands, labels = run_real_verify()
        check(138, "REAL_LIFECYCLE_FIVE_CHECKS_AND_COMMAND_ORDER",
              isinstance(report, dict) and report["ok"] and labels == ["active", "stopped", "recovery"]
              and report["source"] == "sandboxie_start"
              and report["host_source"] == "core_apply_live_geo"
              and all(report["checks"][name] is True for name in home._GUEST_CHECK_NAMES)
              and GUEST_IP not in json.dumps(report) and HOST_IP not in json.dumps(report)
              and len(commands) == 3)

        report, _, labels = run_real_verify(spec=spec, active=active_payload(spec, DNSViaProxy=False))
        check(139, "ACTIVE_FAILURE_SKIPS_STOPPED_PHASE",
              isinstance(report, home.HomeIsolationError)
              and "GUEST_DNS_PROXY_UNCONFIRMED" in report.errors and labels == ["active"])

        report, _, labels = run_real_verify(
            stopped_error=home.HomeIsolationError("SANDBOX_COMMAND_FAILED"),
        )
        check(140, "STOPPED_COMMAND_FAILURE_PRESERVES_RECOVERY_UNKNOWN",
              isinstance(report, home.HomeIsolationError)
              and "GUEST_STOPPED_PROBE_UNKNOWN" in report.unknowns
              and "GUEST_PROXY_RECOVERY_UNKNOWN" in report.unknowns
              and labels == ["active", "stopped"])

        with tempfile.TemporaryDirectory(prefix="guest-exit-selftest-") as temp:
            os.environ["USENV_STATE_DIR"] = str(Path(temp) / "state")
            os.environ["USENV_DRY_RUN"] = "1"
            reset()
            log = []
            engaged = home.engage(NODE, preflight_fn=good_preflight,
                                  lifecycle=EngageLifecycle(log))
            check(141, "ENGAGE_VERIFIES_BEFORE_ISOLATED_AND_RECORDS_SOURCES",
                  engaged["ok"] and engaged["phase"] == "isolated"
                  and log == ["configure", "launch", "verify"]
                  and engaged["guest_network_verified"] is True
                  and engaged["guest_network_source"] == "dry_run_synthetic"
                  and engaged["guest_host_source"] == "dry_run_synthetic"
                  and set(engaged["guest_network_checks"]) == set(home._GUEST_CHECK_NAMES))

            reset()
            log = []
            missing = home.engage(NODE, preflight_fn=good_preflight,
                                  lifecycle=MissingVerifier(log))
            check(142, "MISSING_VERIFY_METHOD_NEVER_SILENTLY_ISOLATES",
                  not missing["ok"] and missing["phase"] == "unknown"
                  and "GUEST_NETWORK_VERIFY_UNAVAILABLE" in missing["errors"]
                  and "GUEST_NETWORK_VERIFY_UNAVAILABLE" in missing["unknowns"]
                  and log == ["configure", "launch", "cleanup"])

            reset()
            log = []
            malformed_report = home.engage(
                NODE, preflight_fn=good_preflight,
                lifecycle=EngageLifecycle(log, mode="malformed"),
            )
            check(143, "MALFORMED_VERIFY_REPORT_FAILS_CLOSED",
                  not malformed_report["ok"]
                  and "GUEST_NETWORK_REPORT_INVALID" in malformed_report["errors"]
                  and "GUEST_NETWORK_REPORT_INVALID" in malformed_report["unknowns"]
                  and log[-1] == "cleanup")

            reset()
            log = []
            unknown = home.engage(
                NODE, preflight_fn=good_preflight,
                lifecycle=EngageLifecycle(log, mode="unknown"),
            )
            check(144, "ENGAGE_UNKNOWN_SURVIVES_ROLLBACK_AND_NOT_ISOLATED",
                  not unknown["ok"] and unknown["phase"] == "unknown"
                  and "GUEST_ACTIVE_OUTPUT_UNKNOWN" in unknown["unknowns"]
                  and log == ["configure", "launch", "verify", "cleanup"]
                  and unknown["core_restored"] is True)

        report, _, labels = run_real_verify(
            spec=spec, recovery=active_payload(spec, DNSViaProxy=False),
        )
        check(145, "POST_RESTART_ACTIVE_PROBE_MUST_PASS_AGAIN",
              isinstance(report, home.HomeIsolationError)
              and "GUEST_DNS_PROXY_UNCONFIRMED" in report.errors
              and labels == ["active", "stopped", "recovery"])

        passed = sum(item[2] for item in results)
        print(f"GUEST_EXIT_VERIFY_SUMMARY={passed}/{len(results)} PASS · failures={len(results)-passed}")
        print("OFFLINE_BOUNDARY=全部网络、进程与Sandboxie结果均为合成注入；未执行PowerShell、Start、代理停止/恢复、网络/DNS或系统修改")
        return 0 if passed == len(results) else 1
    finally:
        subprocess.run = original_run


if __name__ == "__main__":
    raise SystemExit(main())
