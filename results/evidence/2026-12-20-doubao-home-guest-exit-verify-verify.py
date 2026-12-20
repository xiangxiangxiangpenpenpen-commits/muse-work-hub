#!/usr/bin/env python3
"""home-guest-exit-verify 交付只读核验器；不执行任何探针或外部命令。"""
from pathlib import Path
import ast
import hashlib
import inspect
import json
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "us-env"))
from us_env import home_isolation as home  # noqa: E402
from us_env import sandboxie_backend as s  # noqa: E402

EVIDENCE = ROOT / "results" / "evidence"
START = r"C:\Program Files\Sandboxie-Plus\Start.exe"
INI = r"C:\Program Files\Sandboxie-Plus\SbieIni.exe"
TOOLS = {"start_exe": START, "sbieini_exe": INI}
HOST = "198.51.100.10"
GUEST = "203.0.113.8"
checks = []
TOTAL = 37


def sha(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")).hexdigest()


def committed_blob(path):
    """只读取 HEAD 提交 blob，显式定位仓库，不依赖工作树换行或当前目录。"""
    relative = path.relative_to(ROOT).as_posix()
    proc = subprocess.run(
        ["git", "-C", str(ROOT), "show", f"HEAD:{relative}"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False, timeout=30,
    )
    return proc.stdout if proc.returncode == 0 else None


def check(name, condition):
    checks.append((name, bool(condition)))
    print(f"VERIFY [{len(checks):02d}/{TOTAL}] {name}={'PASS' if condition else 'FAIL'}")


def spec():
    return s.make_transaction_spec(
        str(uuid.uuid4()), "chrome", r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Users\Test\AppData\Local\UsEnv\BrowserUserData",
        r"C:\Users\Test\AppData\Local", r"C:\Users\Test",
    )


def active(box, **changes):
    value = {
        "SchemaVersion": 1, "TransactionId": box.transaction_id, "BoxName": box.box_name,
        "Source": "sandboxie_start", "Phase": "proxy_active", "ExitIP": GUEST,
        "CountryCode": "US", "ViaProxy": True, "DNSViaProxy": True,
        "DoHDirectBlocked": True, "TCP53DirectBlocked": True, "UDP53DirectBlocked": True,
    }
    value.update(changes)
    return value


def stopped(box, **changes):
    value = {
        "SchemaVersion": 1, "TransactionId": box.transaction_id, "BoxName": box.box_name,
        "Source": "sandboxie_start", "Phase": "proxy_stopped", "ProxyStopConfirmed": True,
        "ProxyRestartConfirmed": True, "DirectConnectObserved": False,
        "DirectDNSObserved": False, "DirectExitIP": None,
    }
    value.update(changes)
    return value


def run_verify(box, active_changes=None, stopped_error=False, recovery_changes=None):
    labels = []
    life = home.SandboxieLifecycle()
    active_calls = [0]

    def fake(command):
        if command == s.guest_active_probe_command(box, START):
            active_calls[0] += 1
            labels.append("active" if active_calls[0] == 1 else "recovery")
            changes = active_changes if active_calls[0] == 1 else recovery_changes
            return json.dumps(active(box, **(changes or {})))
        if command == s.guest_proxy_stopped_probe_command(box, START):
            labels.append("stopped")
            if stopped_error:
                raise home.HomeIsolationError("SANDBOX_COMMAND_FAILED")
            return json.dumps(stopped(box))
        raise AssertionError("UNPLANNED")

    life._run = fake
    try:
        report = life.verify_guest_network(spec=box, tools=TOOLS, host_exit_ip=HOST)
    except home.HomeIsolationError as exc:
        report = exc
    return report, labels


def method_hashes():
    path = ROOT / "us-env/us_env/home_isolation.py"
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    wanted = {"launch", "cleanup", "disengage", "_disengage_locked", "configure"}
    values = []
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.FunctionDef) and node.name in wanted:
            raw = "\n".join(lines[node.lineno - 1:node.end_lineno]).encode("utf-8")
            values.append((node.name, hashlib.sha256(raw).hexdigest()))
    return sorted(values)


def main():
    task = (ROOT / "tasks/2026-12-20-doubao-home-guest-exit-verify.md").read_text(encoding="utf-8")
    check("TASK_DONE_AND_CLAIMED", "status: done" in task and "claimed_by: doubao" in task)
    checklist = (ROOT / "us-env/REAL_MACHINE_CHECKLIST_HOME.md").read_text(encoding="utf-8")
    check("CHECKLIST_ITEM_3_IMPLEMENTED_PENDING_REAL",
          "代码补证与来宾出口校验已实现、待真机复核" in checklist
          and "proxy-stopped" in checklist and "再次执行 active 探针" in checklist)

    # 监工提醒每轮授权高频更新，静态哈希没有防篡改意义；仅断言文件存在且非空。
    protected = {
        "us-env/us_env/apply.py": "45d0298020578c11b7af12ca9e3ac5b6ec2f927b124547c941b57f38e01913c6",
        "us-env/us_env/gui.py": "4e086233d562d034b38a3accb5c712611818022491ec8106f1e41c11aadc728b",
        "us-env/us_env/diagnostics.py": "3db49dd49c526b4de69d56bc569efe8a5edcae7c4b277d1c9df196506d7657bd",
        "us-env/DESIGN_V04_HOME_ISOLATION.md": "9be4a1801cb9f9850bb0e11859436eca46e6ee979f4742144637fd05a7df5ca6",
        "results/evidence/2026-12-20-doubao-home-isolation-orchestration-test.py": "0cbed354a13836d138886208a21eaf64f24f32ad6a0ffb0477432940c8d4d82e",
        "results/evidence/2026-12-20-doubao-home-isolation-fault-injection-matrix.py": "5c08e81a999b4861203525f443b34a938decbfaa78be4435ebb132698453c424",
        "results/evidence/2026-12-20-doubao-home-identity-wiring-matrix-replay.py": "1d05a3ae4565d03540cee4ed6c5af33af2ae097251882a0773b93d09967f0597",
        "results/evidence/2026-12-20-doubao-home-cleanup-readback-matrix-replay.py": "86c1ce0a6cf615bf6a12c24ff76d46d43737bc99f81737087eea7153de172b57",
        "results/evidence/2026-12-20-doubao-home-isolation-adapter-spike-test.py": "585a110862a0bcbf7c40170a356533e0f1cc7a042b8e667cb46250b937ec5240",
        "results/evidence/2026-12-20-doubao-home-cleanup-readback-selftest.py": "f4b75e47220f4d9925f18b5c2586f974d4d1924b3f881d1c2db66616705a7934",
    }
    ordered = list(protected)
    for label, rel in zip(("APPLY", "GUI", "DIAGNOSTICS", "DESIGN"), ordered[:4]):
        check(label + "_PROTECTED_HASH", sha(ROOT / rel) == protected[rel])
    expected_methods = sorted([
        ("_disengage_locked", "87e7c50664b309c3a8761d6305bcad271656b5af58049906e6af891f9303e511"),
        ("cleanup", "29729890f7911f4b30510ae66cc800499a42366a12a692d5397204bda5a0a6e5"),
        ("cleanup", "4fe5c05b4d1f9f4a3631ecbe28a1f800e034da399a243aebddc5965c0e0257a3"),
        ("configure", "47695d2235a392c6fe6bf3b39ca6ce1150772289826309233ac55bfdf24f53d7"),
        ("configure", "c95d91da14612066bfd11011f60f7ca755131b9706416a43ebc0c1d00a14d431"),
        ("disengage", "4cff1d271cb22d71f757f7b4fed9e8861874eea350055324e1c6c41f700e01f8"),
        ("launch", "00d2053c8378b019d59c2c6f02c8bacdf696d767523c361b72f20c3f8097126e"),
        ("launch", "4ad6a122f363b4670c100841c9f3a8eb4ed4647d9786aa1059d321ca396c44d2"),
    ])
    check("LAUNCH_CLEANUP_DISENGAGE_CONFIGURE_HASHES", method_hashes() == expected_methods)
    for label, rel in zip(("BASE_46", "MATRIX_65", "IDENTITY_REPLAY", "CLEANUP_REPLAY",
                           "SANDBOXIE_90", "CLEANUP_SELFTEST"), ordered[4:]):
        check(label + "_PROTECTED_HASH", sha(ROOT / rel) == protected[rel])
    message = ROOT / "agent-hub/MESSAGE_TO_DOUBAO.md"
    check("AGENT_HUB_MESSAGE_PRESENT_NONEMPTY",
          message.is_file() and bool(message.read_text(encoding="utf-8").strip()))

    box = spec()
    command = s.guest_active_probe_command(box, START)
    check("ACTIVE_START_BOX_WAIT_COMMAND",
          command[:4] == [START, "/box:" + box.box_name, "/wait", "powershell.exe"]
          and command[-3:] == [box.transaction_id, box.box_name, "proxy_active"])
    wrapper = s._PS_GUEST_PROXY_STOP_WRAPPER
    check("STOP_WRAPPER_FINALLY_AND_NO_DUPLICATE_CORE",
          '& $start ("/box:" + $box)' in wrapper and "finally" in wrapper
          and "Stop-Process" in wrapper and "WScript.Shell" in wrapper
          and "停止失败或原进程仍存活时绝不重复启动第二份核心" in wrapper)

    active_report = s.parse_guest_active_probe(json.dumps(active(box)), box, HOST)
    stopped_report = s.parse_guest_stopped_probe(json.dumps(stopped(box)), box)
    combined = dict(active_report["checks"])
    combined.update(stopped_report["checks"])
    check("FIVE_PASS_CHECKS", active_report["ok"] and stopped_report["ok"]
          and set(combined) == set(home._GUEST_CHECK_NAMES) and all(combined.values()))
    check("RAW_IP_NOT_IN_PARSED_REPORT",
          HOST not in json.dumps(active_report) and GUEST not in json.dumps(active_report))
    same = s.parse_guest_active_probe(json.dumps(active(box, ExitIP=HOST, ViaProxy=False)), box, HOST)
    check("EXIT_IP_FAIL_CLOSED", "GUEST_EXIT_IP_UNATTRIBUTED" in same["errors"] and not same["ok"])
    dns = s.parse_guest_active_probe(json.dumps(active(box, DNSViaProxy=False)), box, HOST)
    check("DNS_PROXY_FAIL_CLOSED", "GUEST_DNS_PROXY_UNCONFIRMED" in dns["errors"] and not dns["ok"])
    doh = s.parse_guest_active_probe(json.dumps(active(box, DoHDirectBlocked=False)), box, HOST)
    check("DOH_FAIL_CLOSED", "GUEST_DOH_DIRECT_NOT_BLOCKED" in doh["errors"] and not doh["ok"])
    tcp = s.parse_guest_active_probe(json.dumps(active(box, TCP53DirectBlocked=False)), box, HOST)
    udp = s.parse_guest_active_probe(json.dumps(active(box, UDP53DirectBlocked=False)), box, HOST)
    check("PORT_53_FAIL_CLOSED", "GUEST_PORT_53_DIRECT_NOT_BLOCKED" in tcp["errors"]
          and "GUEST_PORT_53_DIRECT_NOT_BLOCKED" in udp["errors"])
    direct = s.parse_guest_stopped_probe(json.dumps(stopped(box, DirectDNSObserved=True)), box)
    check("DIRECT_FALLBACK_FAIL_CLOSED", "GUEST_DIRECT_FALLBACK_OBSERVED" in direct["errors"])
    stop = s.parse_guest_stopped_probe(json.dumps(stopped(box, ProxyStopConfirmed=False)), box)
    restart = s.parse_guest_stopped_probe(json.dumps(stopped(box, ProxyRestartConfirmed=False)), box)
    check("STOP_RESTART_UNKNOWN", "GUEST_PROXY_STOP_UNCONFIRMED" in stop["unknowns"]
          and "GUEST_PROXY_RESTART_UNCONFIRMED" in restart["unknowns"])
    check("STRICT_JSON_TYPES_AND_FIELDS",
          s.parse_guest_active_probe("not-json", box, HOST) is None
          and s.parse_guest_active_probe(json.dumps(active(box, ViaProxy=1)), box, HOST) is None
          and s.parse_guest_active_probe(json.dumps(active(box, Extra=True)), box, HOST) is None
          and s.parse_guest_active_probe(json.dumps(active(box, ExitIP="bad")), box, HOST) is None)
    check("SOURCE_AND_TRANSACTION_OWNERSHIP",
          s.parse_guest_active_probe(json.dumps(active(box, Source="host")), box, HOST) is None
          and s.parse_guest_active_probe(json.dumps(active(box, BoxName="FOREIGN")), box, HOST) is None
          and s.parse_guest_stopped_probe(json.dumps(stopped(box, Source="host")), box) is None)

    report, labels = run_verify(box)
    check("ACTIVE_STOPPED_RECOVERY_SEQUENCE",
          isinstance(report, dict) and report["ok"] and labels == ["active", "stopped", "recovery"]
          and "guest_exit_recovery_probe" in report["steps"])
    report, labels = run_verify(box, active_changes={"DNSViaProxy": False})
    check("ACTIVE_FAILURE_SKIPS_STOPPED", isinstance(report, home.HomeIsolationError)
          and labels == ["active"] and "GUEST_DNS_PROXY_UNCONFIRMED" in report.errors)
    report, labels = run_verify(box, stopped_error=True)
    check("STOPPED_FAILURE_RECOVERY_UNKNOWN", isinstance(report, home.HomeIsolationError)
          and labels == ["active", "stopped"]
          and "GUEST_PROXY_RECOVERY_UNKNOWN" in report.unknowns)
    report, labels = run_verify(box, recovery_changes={"DNSViaProxy": False})
    check("RECOVERY_ACTIVE_MUST_PASS", isinstance(report, home.HomeIsolationError)
          and labels == ["active", "stopped", "recovery"]
          and "GUEST_DNS_PROXY_UNCONFIRMED" in report.errors)

    engage_source = inspect.getsource(home.engage)
    status_source = inspect.getsource(home.status)
    check("ENGAGE_VERIFY_BEFORE_ISOLATED_AND_SOURCE_FIELDS",
          engage_source.index("verify_guest_network") < engage_source.index('phase="isolated"')
          and "guest_network_verified" in status_source
          and "guest_network_source" in status_source and "guest_host_source" in status_source)
    check("MISSING_INVALID_REPORT_AND_UNKNOWN_PROPAGATION",
          "GUEST_NETWORK_VERIFY_UNAVAILABLE" in engage_source
          and "GUEST_NETWORK_REPORT_INVALID" in engage_source
          and "unknowns = _unique(injected_unknowns" in engage_source)

    selftest = (EVIDENCE / "2026-12-20-doubao-home-guest-exit-verify-selftest.txt").read_text(encoding="utf-8")
    check("SELFTEST_19_PASS", "GUEST_EXIT_VERIFY_SUMMARY=19/19 PASS" in selftest
          and "CHECK [145/145]" in selftest and "OFFLINE_BOUNDARY=" in selftest)
    matrix = (EVIDENCE / "2026-12-20-doubao-home-guest-exit-verify-matrix.txt").read_text(encoding="utf-8")
    check("THIRD_MATRIX_65_PASS_AND_LOCKED", "MATRIX_SUMMARY=65/65 PASS" in matrix
          and "THIRD_MIGRATED_MATRIX_REPLAY=PASS" in matrix
          and "LOCKED_HISTORICAL_FILES_UNCHANGED=PASS" in matrix)
    regressions = (EVIDENCE / "2026-12-20-doubao-home-guest-exit-verify-regressions.txt").read_text(encoding="utf-8")
    check("REGRESSIONS_10_AND_SANDBOXIE_90", "REGRESSION_SUMMARY PASS 10/10 FAIL 0" in regressions
          and "SUMMARY=90/90 PASS" in regressions)

    text_paths = [
        ROOT / "us-env/us_env/sandboxie_backend.py", ROOT / "us-env/us_env/home_isolation.py",
        ROOT / "us-env/REAL_MACHINE_CHECKLIST_HOME.md",
        ROOT / "tasks/2026-12-20-doubao-home-guest-exit-verify.md",
        *sorted(EVIDENCE.glob("2026-12-20-doubao-home-guest-exit-verify-*")),
        ROOT / "results/2026-12-20-doubao-home-guest-exit-verify.result.md",
        ROOT / "results/2026-12-20-doubao-home-guest-exit-verify.review.md",
    ]
    check("LF_ONLY_DELIVERY_TEXT", all(
        (blob := committed_blob(path)) is not None and b"\r" not in blob
        for path in text_paths if path.is_file()
    ))
    check("OFFLINE_AND_ACTUAL_PLATFORM_DISCLOSED",
          "ACTUAL_REPLAY_PLATFORM=Linux" in matrix
          and "零真实网络/代理/系统/Sandboxie调用" in matrix
          and "未执行PowerShell、Start、代理停止/恢复、网络/DNS或系统修改" in selftest)

    passed = sum(value for _, value in checks)
    print(f"VERIFY_SUMMARY={passed}/{len(checks)} PASS · failures={len(checks)-passed}")
    print("REAL_MACHINE_EXECUTED=False")
    print("REAL_NETWORK_PROBE_EXECUTED=False")
    print("REAL_PROXY_STOP_EXECUTED=False")
    print("DELIVERED=False")
    return 0 if passed == TOTAL and len(checks) == TOTAL else 1


if __name__ == "__main__":
    raise SystemExit(main())
