#!/usr/bin/env python3
"""第三轮 spec-wsb 静态契约复核；只读源码，不访问网络或修改系统。"""
from __future__ import annotations

import ast
import inspect
import sys
from dataclasses import fields, is_dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "us-env") not in sys.path:
    sys.path.insert(0, str(ROOT / "us-env"))

from us_env import sandbox_spec as module

source_path = ROOT / "us-env" / "us_env" / "sandbox_spec.py"
source = source_path.read_text(encoding="utf-8")
tree = ast.parse(source)

assert is_dataclass(module.SandboxSpec) and is_dataclass(module.SandboxReport)
assert [item.name for item in fields(module.SandboxSpec)] == [
    "name", "executable", "mapped_folders", "networking"]
assert [item.name for item in fields(module.SandboxReport)] == [
    "ok", "dry_run", "sandbox_id", "errors", "note"]
assert callable(module.validate_spec) and callable(module.generate_wsb)
print("CONTRACT dataclasses/functions: PASS")

signature = inspect.signature(module.generate_wsb)
assert signature.parameters["proxy_path"].default == "UNKNOWN"
assert signature.parameters["state_dir"].default is None
assert "PROXY_PATH_NOT_VERIFIED" in source
print("CONTRACT networking fail-closed/default UNKNOWN: PASS")

banned_imports = {"subprocess", "socket", "urllib", "http", "requests", "winreg"}
imports: set[str] = set()
for node in ast.walk(tree):
    if isinstance(node, ast.Import):
        imports.update(alias.name.split(".")[0] for alias in node.names)
    elif isinstance(node, ast.ImportFrom) and node.module:
        imports.add(node.module.split(".")[0])
assert not imports & banned_imports, imports & banned_imports
print("STATIC process/network/registry imports absent: PASS")

banned_calls = {"system", "popen", "startfile", "run", "Popen", "check_output"}
called_names = {node.func.attr for node in ast.walk(tree) if isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)}
assert not called_names & banned_calls, called_names & banned_calls
print("STATIC process/system-modification call names absent: PASS")

for forbidden in ("WindowsSandbox.exe", "Enable-WindowsOptionalFeature", "cmd /c", "powershell -"):
    assert forbidden.lower() not in source.lower(), forbidden
assert not any(isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
               and node.name in {"apply", "restore", "preflight"}
               for node in tree.body)
print("STATIC no Sandbox launch/preflight/apply/restore implementation: PASS")

# ctypes 仅用于 Linux renameat2(RENAME_NOREPLACE) 自有文件原子改名；不含系统配置调用。
assert "renameat2" in source and "os.fsync" in source and "hashlib.sha256" in source
assert source.index("ET.parse(temporary)") < source.index("hashlib.sha256(temporary.read_bytes())")
assert source.index("hashlib.sha256(temporary.read_bytes())") < source.index("_rename_noreplace(temporary, target)")
print("STATIC temporary->XML parse->SHA-256->atomic no-replace order: PASS")

assert "USENV_STATE_DIR" in source and 'session_dir / "session.wsb"' in source
assert "ReadOnly>true" in source and "PrinterRedirection>Disable" in source
assert "ClipboardRedirection>Disable" in source
print("STATIC redirected state/fixed safety/read-only markers: PASS")
print("SANDBOX_SPEC_CONTRACT=PASS")
