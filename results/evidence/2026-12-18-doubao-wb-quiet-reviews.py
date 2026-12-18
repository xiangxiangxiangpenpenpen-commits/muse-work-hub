#!/usr/bin/env python3
"""WorkBuddy 两份存量评审的离线交叉复核；不访问真实节点或修改系统。"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
ENV = os.environ.copy()
ENV.update({
    "USENV_DRY_RUN": "1",
    "USENV_PROBE_LIVE": "0",
    "PYTHONDONTWRITEBYTECODE": "1",
    "PYTHONIOENCODING": "utf-8",
})
failures: list[str] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    status = "PASS" if condition else "FAIL"
    print(f"STATIC {name}: {status}" + (f" · {detail}" if detail else ""))
    if not condition:
        failures.append(name)


def git_show(revision: str, relative: str) -> str:
    proc = subprocess.run(
        ["git", "show", f"{revision}:{relative}"], cwd=ROOT,
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
    )
    if proc.returncode:
        raise RuntimeError(f"git show failed: {revision}:{relative}: {proc.stderr.strip()}")
    return proc.stdout


print("== 1. mihomo 隐藏重启：72c7d0b 与当前 HEAD ==")
apply_old = git_show("72c7d0b", "us-env/us_env/apply.py")
apply_now = (ROOT / "us-env/us_env/apply.py").read_text(encoding="utf-8")
for label, source in (("72c7d0b", apply_old), ("HEAD", apply_now)):
    restart = source.split("    def _restart_core(self)", 1)[1].split("    def _mutate_file_and_restart", 1)[0]
    check(f"{label} hidden WScript launch", "WScript.Shell" in restart and ", 0, $false" in restart)
    check(f"{label} no WMI visible create", "Invoke-CimMethod" not in restart)
    check(
        f"{label} stop/wait/launch/readback",
        restart.index("Stop-Process") < restart.index("Start-Sleep -Seconds 2")
        < restart.index("$shell.Run") < restart.index("$alive=")
        and "no process after hidden launch" in restart,
    )
check("HEAD rejects GUI frontend as core", 'Path(core).name.lower() == "clash-verge.exe"' in apply_now)
check("HEAD PowerShell hidden", "creationflags=_NO_WINDOW" in apply_now)
subscription = (ROOT / "us-env/us_env/subscription.py").read_text(encoding="utf-8")
check("HEAD direct core hidden", "creationflags=_NO_WINDOW" in subscription)
for label, source in (("72c7d0b", apply_old), ("HEAD", apply_now)):
    windows_source = source.split("class WindowsBackend", 1)[1]
    region_source = windows_source.split("    def set_region(self, node:", 1)[1].split("    def flush_dns_cache", 1)[0]
    check(
        f"{label} set_region is outside core restart fallback",
        "Set-TimeZone" in region_source and "_mutate_file_and_restart" not in region_source,
        "结果文件把 set_region 一并写入 Clash 降级重启链，表述过宽",
    )
gui_history = subprocess.run(
    ["git", "log", "-p", "--all", "--", "us-env/us_env/gui.py"], cwd=ROOT,
    capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
).stdout
check(
    "task gui.py pointer is not where restart fix lives",
    "CREATE_NO_WINDOW" not in gui_history and "STARTUPINFO" not in gui_history,
    "实际修复位于 apply.py；后续直连启动位于 subscription.py",
)

print("\n== 2. 72c7d0b 评审漏项与已确认 GAP 对照 ==")
docs_old = git_show("72c7d0b", "us-env/PROJECT_DOCS.md")
gui_old = git_show("72c7d0b", "us-env/us_env/gui.py")
apply_old_region = apply_old.index('("set_region", lambda: backend.set_region(node))')
apply_old_killswitch = apply_old.index('("enable_kill_switch", backend.enable_kill_switch)')
check(
    "GAP-1 docs/order mismatch existed",
    'H --> I["启用 Kill Switch + Clear-DnsClientCache 清缓存"]' in docs_old
    and 'J --> K["Set-TimeZone 对齐真实出口时区 + 准备独立浏览器档案"]' in docs_old
    and apply_old_region < apply_old_killswitch,
    "原评审“文档与代码一致”过度概括",
)
windows_old = apply_old.split("class WindowsBackend", 1)[1]
old_backend_restore = windows_old.split("    def restore(self, snapshot:", 1)[1].split("    def verify(", 1)[0]
old_rollback = apply_old.split("    except Exception as exc:\n        rollback_errors:", 1)[1].split("        raise ApplyError(detail)", 1)[0]
check(
    "GAP-2 failure rollback had no DNS flush",
    "flush_dns_cache" not in old_backend_restore and "flush_dns_cache" not in old_rollback,
    "原评审未记录该事务差异",
)
check(
    "GAP-3 original deduction was valid",
    "auto_tz_var = tk.BooleanVar(value=True)" in gui_old
    and "isolation_active" not in gui_old
    and "def sync_timezone_to_exit()" in apply_old
    and "apply_timezone_only" not in apply_old,
)
gui_now = (ROOT / "us-env/us_env/gui.py").read_text(encoding="utf-8")
time_now = (ROOT / "us-env/us_env/time_sync.py").read_text(encoding="utf-8")
check("GAP-3 is fixed at HEAD", "isolation_active" in gui_now and "def apply_timezone_only" in time_now)

print("\n== 3. 后续审计证据 SHA-256 抽 3 项复算 ==")
expected_hashes = {
    "2026-12-18-doubao-project-docs-audit-selftests-final.txt": "bfa81626eb32ba38c73ec370da5a54827722054b587b42e1d9662ed2a5c7f8ef",
    "2026-12-18-doubao-project-docs-audit-probe.py": "4a290a12eda699f1c093c991efbef76e6eadaad7287eee32505e05963a1a41f2",
    "2026-12-18-doubao-project-docs-audit-board-regression.py": "ec2a0d06eb926e54757ef64f22cf461534da8e457307a4fa455eec314621d9b7",
}
for name, expected in expected_hashes.items():
    data = (ROOT / "results/evidence" / name).read_bytes()
    actual = hashlib.sha256(data).hexdigest()
    check(f"sha256 {name}", actual == expected and b"\r\n" not in data, actual)
preverify = ROOT / "results/evidence/2026-12-18-workbuddy-project-docs-preverify.md"
print(
    "ORIGINAL_EVIDENCE_NOTE: oneclick-clean-review 与 preverify 未申报 SHA-256；"
    "上述 3 项复算对象是用于判断漏项的后续审计证据，不冒充原评审哈希。"
)
print(f"PREVERIFY_CURRENT_SHA256={hashlib.sha256(preverify.read_bytes()).hexdigest()}")
print("PREVERIFY_LIMIT=仅有汇总表；无逐命令原始 stdout/stderr、63 节点原始快照或 pythonw/快捷方式原始输出。")

commands = [
    ("nodes", ["python", "-m", "us_env.nodes"], "自测通过：10/10"),
    ("health", ["python", "-m", "us_env.health"], "自测通过：4/4"),
    ("apply", ["python", "-m", "us_env.apply", "--selftest"], "自测通过 9/9"),
    ("dns", ["python", "-m", "us_env.dns", "--selftest"], "自测通过 9/9"),
    ("time_sync", ["python", "-m", "us_env.time_sync", "--selftest"], "自测通过 11/11"),
    ("browser_profile", ["python", "-m", "us_env.browser_profile", "--selftest"], "自测通过 10/10"),
    ("tray", ["python", "-m", "us_env.tray"], "通过"),
    ("main_v03", ["python", "-m", "us_env.main", "--selftest-v03"], "26/26"),
    ("gui", ["python", "-m", "us_env.gui", "--selftest"], "自检通过：6/6"),
    ("gui_v03", ["python", "-m", "us_env.gui", "--selftest-v03-gui"], "接线自测通过 9/9"),
    ("verify", ["python", "tools/verify_v01.py"], "FAIL 0"),
]
print("\n== 4. 当前 HEAD Linux dry-run 11 项回归 ==")
passed = 0
for name, command, expected in commands:
    print("\n" + "=" * 72)
    print(f"CASE={name}\nCOMMAND={' '.join(command)}")
    proc = subprocess.run(command, cwd=ROOT / "us-env", env=ENV, capture_output=True, text=True, errors="replace")
    print("--- STDOUT ---")
    print(proc.stdout, end="" if proc.stdout.endswith("\n") else "\n")
    print("--- STDERR ---")
    print(proc.stderr, end="" if proc.stderr.endswith("\n") else "\n")
    ok = proc.returncode == 0 and expected in proc.stdout
    print(f"CASE_RESULT={name} rc={proc.returncode} expected={expected!r} {'PASS' if ok else 'FAIL'}")
    if ok:
        passed += 1
    else:
        failures.append(f"command:{name}")
print(f"\nCOMMAND_SUMMARY PASS {passed}/{len(commands)}")
print(f"REVIEW_REPLAY_SUMMARY {'PASS' if not failures else 'FAIL'} · failures={len(failures)}")
if failures:
    print("FAILED=" + ", ".join(failures))
    sys.exit(1)
