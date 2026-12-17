# -*- coding: utf-8 -*-
"""Linux 合成字节探针：验证显式 UTF-8 快照采集到记录/sidecar；不是 Windows 实测。"""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
RMC = ROOT / "us-env/tools/real_machine_check.py"
spec = importlib.util.spec_from_file_location("rmc_utf8_guard_probe", RMC)
assert spec is not None and spec.loader is not None
rmc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rmc)

payload = {
    "windows": {"caption": "中文系统合成探针", "version": "0", "build": "0"},
    "adapters": [{"name": "中文网卡合成探针", "description": "仅测试", "status": "Up"}],
    "dns": [], "clash_processes": [], "tun_adapters": [],
}
payload_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
observed = {}


def linux_utf8_runner(command, **kwargs):
    """保留并检查原 PowerShell 参数，实际用本地 Python 写入合成 UTF-8 字节。"""
    observed["command"] = command
    observed["kwargs"] = kwargs
    code = f"import sys; sys.stdout.buffer.write(bytes.fromhex({payload_bytes.hex()!r}))"
    return subprocess.run([sys.executable, "-c", code], **kwargs)


snapshot = rmc.load_windows_snapshot(runner=linux_utf8_runner)
assert observed["kwargs"]["text"] is True
assert observed["kwargs"]["encoding"] == "utf-8"
assert observed["kwargs"]["errors"] == "strict"
assert "[Console]::OutputEncoding" in observed["command"][-1]
assert "$OutputEncoding" in observed["command"][-1]
assert snapshot["data"]["windows"]["caption"] == "中文系统合成探针"
assert snapshot["data"]["adapters"][0]["name"] == "中文网卡合成探针"
assert snapshot["text_encoding"] == "utf-8" and snapshot["decode_errors"] == "strict"
assert "\ufffd" not in snapshot["raw_stdout"]

report = rmc.collect_precheck(
    windows=True, admin=False, environ={},
    platform_text="SYNTHETIC-Linux-UTF8-probe; NOT Windows",
    snapshot_loader=lambda: snapshot, tun_probe=lambda: False,
    generated_utc="2026-01-01T00:00:00Z",
)
assert report["precheck"]["status"] == "NOT_ADMIN"
assert report["real_apply_or_restore_executed"] is False

with tempfile.TemporaryDirectory(prefix="utf8-guard-snapshot-") as temp:
    path, sidecar, created = rmc.create_record(report, Path(temp))
    data = path.read_bytes()
    text = data.decode("utf-8")
    normalized = data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    digest = hashlib.sha256(normalized).hexdigest()
    assert created and sidecar.read_text(encoding="utf-8").split()[0] == digest
    assert "中文系统合成探针" in text and "中文网卡合成探针" in text
    assert "\ufffd" not in text
    print("# 边界：本地 Python 仅替代 PowerShell 输出合成 UTF-8 字节；不是 Windows 或真实系统验收。")
    print(f"POWERSHELL_UTF8_PREFIX_PRESENT=True; PYTHON_ENCODING={observed['kwargs']['encoding']}; ERRORS={observed['kwargs']['errors']}")
    print("SNAPSHOT_CHINESE_READABLE=True; SNAPSHOT_REPLACEMENT_CHARS=0")
    print(f"RECORD_CHINESE_READABLE=True; RECORD_REPLACEMENT_CHARS=0; SIDECAR_MATCH=True; LF_SHA256={digest}")
    print("PRECHECK_STATUS=NOT_ADMIN; REAL_APPLY_OR_RESTORE_EXECUTED=False")
    print("ALL_SNAPSHOT_CHECKS=PASS")
