#!/usr/bin/env python3
"""第三轮 preflight 静态契约复核；只读源码，不执行 PowerShell、网络或系统修改。"""
from __future__ import annotations

import ast
import inspect
import sys
from dataclasses import fields, is_dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "us-env") not in sys.path:
    sys.path.insert(0, str(ROOT / "us-env"))

from us_env import preflight as module

source_path = ROOT / "us-env" / "us_env" / "preflight.py"
source = source_path.read_text(encoding="utf-8")
tree = ast.parse(source)

assert module.REPORT_FIELDS == (
    "ok", "dry_run", "os_edition", "build_number", "os_architecture",
    "is_admin", "virtualization", "slat", "sandbox_feature",
    "sandbox_executable", "proxy_path", "checked_at", "errors",
)
assert is_dataclass(module.QueryResult)
assert [item.name for item in fields(module.QueryResult)] == ["stdout", "stderr", "returncode"]
signature = inspect.signature(module.preflight)
assert signature.parameters["backend"].default is None
assert signature.parameters["networking"].default is True
assert signature.parameters["platform"].default is None
assert list(signature.parameters) == ["backend", "networking", "platform"]
print("CONTRACT report fields/backend signature: PASS")

queries = module._PS_QUERIES
assert tuple(queries) == ("os", "processor", "hypervisor", "feature", "executable")
assert "Win32_OperatingSystem" in queries["os"]
assert "OperatingSystemSKU" in queries["os"] and "BuildNumber" in queries["os"]
assert "Win32_Processor" in queries["processor"]
assert "VirtualizationFirmwareEnabled" in queries["processor"]
assert "SecondLevelAddressTranslationExtensions" in queries["processor"]
assert "Win32_ComputerSystem" in queries["hypervisor"] and "HypervisorPresent" in queries["hypervisor"]
assert "Get-WindowsOptionalFeature" in queries["feature"]
assert "Containers-DisposableClientVM" in queries["feature"]
assert "Get-Command WindowsSandbox.exe" in queries["executable"]
assert all("ConvertTo-Json" in query for query in queries.values())
print("CONTRACT exactly five fixed read-only JSON queries: PASS")

for forbidden in (
    "Enable-WindowsOptionalFeature", "Restart-Computer", "Stop-Computer",
    "Start-Process", "Invoke-Expression", "cmd /c", "Set-DnsClient",
    "New-NetFirewallRule", "Remove-NetFirewallRule",
):
    assert forbidden.casefold() not in source.casefold(), forbidden
assert '"VERIFIED"' not in source and "'VERIFIED'" not in source
print("STATIC no enable/restart/launch/network-write or proxy VERIFIED implementation: PASS")

parents = {child: parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}
subprocess_runs = []
for node in ast.walk(tree):
    if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
        continue
    if isinstance(node.func.value, ast.Name) and node.func.value.id == "subprocess" and node.func.attr == "run":
        subprocess_runs.append(node)
assert len(subprocess_runs) == 1
run_call = subprocess_runs[0]
ancestor = parents[run_call]
enclosing = []
while ancestor in parents:
    if isinstance(ancestor, (ast.FunctionDef, ast.ClassDef)):
        enclosing.append(ancestor.name)
    ancestor = parents[ancestor]
assert "run" in enclosing and "PowerShellBackend" in enclosing, enclosing
keywords = {item.arg: item.value for item in run_call.keywords}
assert keywords.get("shell") is None
assert isinstance(keywords["capture_output"], ast.Constant) and keywords["capture_output"].value is True
assert isinstance(keywords["check"], ast.Constant) and keywords["check"].value is False
assert isinstance(keywords["encoding"], ast.Constant) and keywords["encoding"].value == "utf-8"
assert isinstance(keywords["errors"], ast.Constant) and keywords["errors"].value == "strict"
print("STATIC subprocess only fixed PowerShellBackend.run; no shell; strict UTF-8: PASS")

imports: set[str] = set()
for node in ast.walk(tree):
    if isinstance(node, ast.Import):
        imports.update(alias.name.split(".")[0] for alias in node.names)
    elif isinstance(node, ast.ImportFrom) and node.module:
        imports.add(node.module.split(".")[0])
assert not imports & {"socket", "urllib", "http", "requests", "winreg", "ctypes"}
assert imports & {"json", "ntpath", "subprocess", "datetime"}
print("STATIC no network/registry/ctypes imports: PASS")

selftest = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "_selftest")
assert not any(isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
               and node.func.id == "PowerShellBackend" for node in ast.walk(selftest))
assert not any(isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
               and node.func.attr in {"run", "Popen", "system", "startfile"}
               and isinstance(node.func.value, ast.Name) and node.func.value.id == "subprocess"
               for node in ast.walk(selftest))
assert source.index("if backend is None and dry_run:") < source.index("backend = PowerShellBackend()")
print("STATIC selftest no real backend/process; dry-run return precedes real backend: PASS")

for marker in (
    "SANDBOX_FEATURE_DISABLED", "SANDBOX_EXECUTABLE_UNKNOWN", "RESTART_REQUIRED",
    "VIRTUALIZATION_EVIDENCE_CONFLICT", "PROXY_PATH_UNKNOWN", "DRY_RUN",
    'report["is_admin"] = None', 'report["virtualization"] = None', 'report["slat"] = None',
    '"proxy_path": "UNKNOWN"', 'datetime.now(timezone.utc)',
):
    assert marker in source, marker
print("STATIC stable errors/UTC/dry-run UNKNOWN/proxy fail-closed markers: PASS")
print("PREFLIGHT_CONTRACT=PASS")
