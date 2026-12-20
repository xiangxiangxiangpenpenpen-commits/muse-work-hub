#!/usr/bin/env python3
"""us-env v0.2 真机验收只读预检与记录框架。

默认执行只读环境采集，并在 results/evidence/real-machine/ 新建 UTC 记录。
绝不调用 apply/restore、修改 DNS、创建防火墙规则或访问代理节点。
`--selftest` 仅在临时目录写测试记录，不采集本机真实状态。
"""

from __future__ import annotations

import argparse
import contextlib
import ctypes
import hashlib
import io
import json
import os
import platform
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

US_ENV_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = US_ENV_ROOT.parent
DEFAULT_OUTPUT = REPO_ROOT / "results" / "evidence" / "real-machine"
if str(US_ENV_ROOT) not in sys.path:
    sys.path.insert(0, str(US_ENV_ROOT))

from us_env import apply as apply_engine  # noqa: E402
from us_env import sandboxie_backend  # noqa: E402


CHECK_ITEMS = (
    ("01", "管理员 apply/restore"),
    ("02", "断网或命令失败回滚"),
    ("03", "重启后恢复"),
    ("04", "Clash TUN 联调"),
    ("05", "TCP/UDP 53 实测"),
    ("06", "DoH 443 实测"),
    ("07", "独立 DNS 归属探针"),
)

# 只读查询：不取进程路径、命令行、MAC、订阅、节点或 secret。
POWERSHELL_SNAPSHOT = r"""
$ErrorActionPreference = 'Stop'
# 仅设置本次子进程的输出编码，避免 Python 按 GBK 等区域代码页猜测并产生 U+FFFD。
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[Console]::OutputEncoding = $utf8NoBom
$OutputEncoding = $utf8NoBom
$os = Get-CimInstance Win32_OperatingSystem
$adapters = @(Get-NetAdapter -IncludeHidden | ForEach-Object {
  @{ name=$_.Name; description=$_.InterfaceDescription; status=[string]$_.Status }
})
$dns = @(Get-DnsClientServerAddress | ForEach-Object {
  @{ interface=$_.InterfaceAlias; address_family=[string]$_.AddressFamily;
     servers=@($_.ServerAddresses | ForEach-Object { $_.ToString() }) }
})
$clash = @(Get-CimInstance Win32_Process | Where-Object {
  $_.Name -match '^(verge-mihomo|mihomo|clash-meta|clash|clash-verge)(\.exe)?$'
} | ForEach-Object { @{ name=$_.Name; process_id=$_.ProcessId } })
$tun = @($adapters | Where-Object {
  $_.status -eq 'Up' -and $_.description -match 'TUN|TAP|Mihomo|Clash|Wintun'
})
@{
  windows=@{ caption=$os.Caption; version=$os.Version; build=$os.BuildNumber }
  adapters=$adapters; dns=$dns; clash_processes=$clash; tun_adapters=$tun
} | ConvertTo-Json -Depth 6 -Compress
"""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def sha256_lf(path: Path) -> str:
    """只统一换行，不改其它字节；哈希口径为 CRLF/CR → LF 后的 SHA-256。"""
    normalized = path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    return hashlib.sha256(normalized).hexdigest()


def is_admin() -> bool | None:
    if os.name != "nt":
        return None
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (AttributeError, OSError):
        return None


def load_windows_snapshot(*, runner: Callable[..., Any] | None = None) -> dict[str, Any]:
    """运行一次只读 PowerShell；子进程与 Python 均显式使用 UTF-8，禁止替换式误解码。"""
    run = subprocess.run if runner is None else runner
    proc = run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", POWERSHELL_SNAPSHOT],
        capture_output=True, text=True, encoding="utf-8", errors="strict",
        timeout=30, check=False,
    )
    result: dict[str, Any] = {
        "returncode": proc.returncode,
        "raw_stdout": proc.stdout,
        "raw_stderr": proc.stderr,
        "text_encoding": "utf-8",
        "decode_errors": "strict",
        "data": None,
    }
    if proc.returncode != 0:
        raise RuntimeError(f"只读 PowerShell 失败，rc={proc.returncode}；详见 raw_stderr")
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("只读 PowerShell 输出不是 JSON；原始输出已保留") from exc
    if not isinstance(data, dict):
        raise RuntimeError("只读 PowerShell JSON 顶层不是对象")
    result["data"] = data
    return result


def collect_home_sandboxie(
    *, probe: Callable[[], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """家庭版 Sandboxie 只读部署探测；READY 也不代表真机验收或通过许可接线。"""
    run = sandboxie_backend.preflight if probe is None else probe
    try:
        report = run()
        if not isinstance(report, dict):
            raise TypeError("home Sandboxie preflight root is not an object")
    except Exception as exc:
        return {
            "status": "HOME_COLLECTION_INCOMPLETE",
            "ready_for_manual_acceptance": False,
            "acceptance_passed": False,
            "install_detected": None,
            "start_exe_present": None,
            "sbieini_exe_present": None,
            "sandboxie_version": None,
            "errors": ["HOME_SANDBOXIE_INSPECTION_FAILED"],
            "exception_type": type(exc).__name__,
            "report": None,
        }
    errors = [str(item) for item in report.get("errors") or []]
    start = report.get("start_exe") if isinstance(report.get("start_exe"), str) else ""
    ini = report.get("sbieini_exe") if isinstance(report.get("sbieini_exe"), str) else ""
    version = report.get("sandboxie_version") if isinstance(report.get("sandboxie_version"), str) else ""
    driver = report.get("driver_path") if isinstance(report.get("driver_path"), str) else ""
    ready = report.get("ok") is True and report.get("dry_run") is False and not errors
    return {
        "status": "HOME_READY_FOR_MANUAL_ACCEPTANCE" if ready else "HOME_NOT_READY",
        "ready_for_manual_acceptance": ready,
        "acceptance_passed": False,
        "install_detected": bool(start or ini or version or driver),
        "start_exe_present": bool(start),
        "sbieini_exe_present": bool(ini),
        "sandboxie_version": version or None,
        "errors": errors,
        "report": report,
        "note": "仅只读部署探测；不含 deployment_record 时 LICENSE_UNKNOWN 必须失败关闭，GUI 真机仍待验收",
    }


def collect_precheck(
    *,
    windows: bool | None = None,
    admin: bool | None = None,
    environ: dict[str, str] | None = None,
    platform_text: str | None = None,
    snapshot_loader: Callable[[], dict[str, Any]] = load_windows_snapshot,
    tun_probe: Callable[[], bool | None] | None = None,
    home_probe: Callable[[], dict[str, Any]] | None = None,
    generated_utc: str | None = None,
) -> dict[str, Any]:
    """采集预检。status 只表示可否进入人工验收，不表示任何验收项已通过。"""
    actual_windows = os.name == "nt"
    is_windows = actual_windows if windows is None else windows
    env = os.environ if environ is None else environ
    env_present = "USENV_DRY_RUN" in env
    forced = str(env.get("USENV_DRY_RUN", "")).lower() in {"1", "true", "yes"}
    if admin is None:
        admin_value = is_admin() if is_windows and windows is None else None
    else:
        admin_value = admin

    snapshot: dict[str, Any] | None = None
    tun_detected: bool | None = None
    errors: list[str] = []
    if is_windows:
        try:
            snapshot = snapshot_loader()
        except Exception as exc:  # 预检必须如实降级为不完整，而不是假 PASS。
            errors.append(str(exc))
        try:
            probe = tun_probe or apply_engine._tun_status
            tun_detected = probe()
        except Exception as exc:
            errors.append(f"apply._tun_status 只读探测失败：{exc}")
    else:
        snapshot = None

    home_sandboxie: dict[str, Any]
    if not is_windows:
        home_sandboxie = {
            "status": "NOT_WINDOWS", "ready_for_manual_acceptance": False,
            "acceptance_passed": False, "install_detected": None,
            "start_exe_present": None, "sbieini_exe_present": None,
            "sandboxie_version": None, "errors": ["UNSUPPORTED_OS"], "report": None,
        }
    elif home_probe is not None or windows is None:
        # windows=True 的离线测试只有显式注入 home_probe 才运行；绝不借模拟参数触发真查询。
        home_sandboxie = collect_home_sandboxie(probe=home_probe)
    else:
        home_sandboxie = {
            "status": "HOME_NOT_COLLECTED", "ready_for_manual_acceptance": False,
            "acceptance_passed": False, "install_detected": None,
            "start_exe_present": None, "sbieini_exe_present": None,
            "sandboxie_version": None, "errors": [], "report": None,
        }

    if not is_windows:
        state = "NOT_WINDOWS"
    elif admin_value is not True:
        state = "NOT_ADMIN" if admin_value is False else "ADMIN_UNKNOWN"
    elif env_present:
        state = "DRY_RUN_ENV_PRESENT"
    elif errors or snapshot is None:
        state = "COLLECTION_INCOMPLETE"
    else:
        state = "READY_FOR_MANUAL_ACCEPTANCE"

    return {
        "schema_version": 1,
        "generated_utc": generated_utc or utc_now(),
        "purpose": "read-only-precheck; not real-machine acceptance",
        "platform": platform_text or platform.platform(),
        "windows": is_windows,
        "admin": admin_value,
        "usenv_dry_run": {
            "present": env_present,
            "forced": forced,
            "expected": "未设置；真实 apply 前由老大确认",
        },
        "precheck": {
            "status": state,
            "ready_for_manual_acceptance": state == "READY_FOR_MANUAL_ACCEPTANCE",
            "acceptance_passed": False,
            "note": "READY 仅表示只读预检条件齐备；七类真机结果初始均为 UNKNOWN",
        },
        "tun_detected_by_apply": tun_detected,
        "home_sandboxie": home_sandboxie,
        "snapshot": snapshot,
        "errors": errors,
        "real_apply_or_restore_executed": False,
    }


def _value(value: Any) -> str:
    if value is None:
        return "UNKNOWN"
    if value is True:
        return "是"
    if value is False:
        return "否"
    return str(value)


def _configure_windows_console(
    *, windows: bool | None = None, streams: tuple[Any, ...] | None = None
) -> None:
    """Windows 控制台改用 UTF-8；旧流或重配失败均静默降级，不阻断预检。"""
    is_windows = os.name == "nt" if windows is None else windows
    if not is_windows:
        return
    targets = (sys.stdout, sys.stderr) if streams is None else streams
    for stream in targets:
        try:
            reconfigure = getattr(stream, "reconfigure", None)
            if reconfigure is not None:
                reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            # 编码修复不能成为预检失败原因；保留原输出流继续执行。
            continue


def print_summary(report: dict[str, Any]) -> None:
    snapshot = report.get("snapshot") or {}
    data = snapshot.get("data") or {}
    windows = data.get("windows") or {}
    clash = data.get("clash_processes") or []
    tun_adapters = data.get("tun_adapters") or []
    print(f"[环境] Windows={_value(report['windows'])}；系统={windows.get('caption') or report['platform']}"
          f"；版本={windows.get('version') or 'UNKNOWN'}")
    print(f"[权限] 管理员={_value(report['admin'])}")
    dry = report["usenv_dry_run"]
    print(f"[模式] USENV_DRY_RUN 已设置={_value(dry['present'])}；强制 dry-run={_value(dry['forced'])}")
    print(f"[Clash] 进程数={len(clash) if report['windows'] and snapshot else 'UNKNOWN'}")
    print(f"[TUN] apply._tun_status={_value(report['tun_detected_by_apply'])}；"
          f"匹配适配器数={len(tun_adapters) if report['windows'] and snapshot else 'UNKNOWN'}")
    home = report.get("home_sandboxie") or {}
    print(f"[家庭版 Sandboxie] {home.get('status') or 'UNKNOWN'}；"
          f"安装探测={_value(home.get('install_detected'))}；"
          f"Start.exe={_value(home.get('start_exe_present'))}；"
          f"SbieIni.exe={_value(home.get('sbieini_exe_present'))}；"
          f"版本={home.get('sandboxie_version') or 'UNKNOWN'}")
    if home.get("errors"):
        print(f"[家庭版门禁] {','.join(home['errors'])}")
    if snapshot:
        print(f"[快照] 适配器={len(data.get('adapters') or [])}；DNS 行={len(data.get('dns') or [])}；详见记录文件")
    else:
        print("[快照] UNKNOWN（未采集或采集失败，不以空配置冒充）")
    print(f"[预检] {report['precheck']['status']}；{report['precheck']['note']}")
    for error in report["errors"]:
        print(f"[采集错误] {error}")


def _record_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# us-env v0.2 真机验收记录",
        "",
        f"- 预检时间（UTC）：{report['generated_utc']}",
        f"- 预检状态：`{report['precheck']['status']}`",
        "- 执行边界：脚本只读采集；apply/restore/防火墙命令均未由本脚本执行。",
        "- 家庭版附加项仅探测 Sandboxie 安装、Start.exe/SbieIni.exe、版本、签名、驱动、服务和浏览器；HOME_READY 仍不等于真机验收通过。",
        "- 七类验收初始结果全部为 `UNKNOWN`；dry-run、静态 IP 或运营方国家不得替代真实结果。",
        "- 证据哈希：同名 `.sha256` 文件；SHA-256 在 CRLF/CR 统一为 LF 后计算，其它字节不变。",
        "- 手工补充原始输出后，应重新计算对应文件哈希并保存命令、执行时间（含时区）及退出码。",
        "",
        "## 只读预检原始记录",
        "",
        "以下 JSON 包含按显式 UTF-8 strict 解码的 PowerShell stdout/stderr 文本；未知字段保持 null/UNKNOWN。",
        "",
        "```json",
        json.dumps(report, ensure_ascii=False, indent=2),
        "```",
        "",
        "## 七类人工验收填写区",
        "",
        "操作与预期判据见 `us-env/REAL_MACHINE_CHECKLIST.md`。每项粘贴完整原始命令输出，不只写结论。",
        "",
    ]
    for number, title in CHECK_ITEMS:
        lines.extend([
            f"### {number}. {title}",
            "",
            "- 执行时间（含时区）：待填写",
            "- 执行命令/操作：待填写",
            "- 退出码：待填写",
            "- 结果：UNKNOWN",
            "- 失败后的 restore 输出：待填写（未触发也须说明）",
            "- 原始命令输出：",
            "",
            "```text",
            "待粘贴；不得用 dry-run 输出替代",
            "```",
            "",
        ])
    return "\n".join(lines)


def _write_new(path: Path, text: str) -> bool:
    try:
        with path.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        return True
    except FileExistsError:
        return False


def create_record(report: dict[str, Any], output_dir: Path = DEFAULT_OUTPUT) -> tuple[Path, Path, bool]:
    """按 UTC 秒确定文件名；同名记录及哈希绝不覆盖，目录可重复创建。"""
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = report["generated_utc"].replace(":", "").replace("-", "")
    path = output_dir / f"precheck-{stamp}.md"
    created = _write_new(path, _record_markdown(report))
    digest = sha256_lf(path)
    sidecar = path.with_suffix(".sha256")
    _write_new(sidecar, f"{digest}  {path.name}\n")
    return path, sidecar, created


def selftest() -> int:
    try:
        observed: dict[str, Any] = {}
        fake_payload = {
            "windows": {"caption": "中文系统SELFTEST", "version": "0"},
            "adapters": [{"name": "中文网卡SELFTEST", "description": "仅模拟", "status": "Up"}],
            "dns": [], "clash_processes": [], "tun_adapters": [],
        }

        def fake_run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
            observed["command"] = command
            observed["kwargs"] = kwargs
            stdout = json.dumps(fake_payload, ensure_ascii=False).encode("utf-8").decode("utf-8", errors="strict")
            return subprocess.CompletedProcess(command, 0, stdout=stdout, stderr="")

        sample_snapshot = load_windows_snapshot(runner=fake_run)
        assert observed["kwargs"]["text"] is True
        assert observed["kwargs"]["encoding"] == "utf-8" and observed["kwargs"]["errors"] == "strict"
        assert "[Console]::OutputEncoding" in observed["command"][-1]
        assert "$OutputEncoding" in observed["command"][-1]
        assert sample_snapshot["data"]["windows"]["caption"] == "中文系统SELFTEST"
        assert sample_snapshot["text_encoding"] == "utf-8" and sample_snapshot["decode_errors"] == "strict"
        assert "\ufffd" not in sample_snapshot["raw_stdout"]
        non_windows = collect_precheck(windows=False, environ={}, platform_text="Linux-selftest",
                                       generated_utc="2026-01-01T00:00:00Z")
        assert non_windows["precheck"]["status"] == "NOT_WINDOWS"
        assert non_windows["admin"] is None and non_windows["snapshot"] is None
        assert non_windows["precheck"]["acceptance_passed"] is False
        print("[1/5] OK 非 Windows 明确 NOT_WINDOWS，不伪造管理员、快照或验收通过")

        non_admin = collect_precheck(
            windows=True, admin=False, environ={}, platform_text="Windows-selftest",
            snapshot_loader=lambda: sample_snapshot, tun_probe=lambda: False,
            generated_utc="2026-01-01T00:00:01Z",
        )
        assert non_admin["precheck"]["status"] == "NOT_ADMIN"
        assert non_admin["admin"] is False and non_admin["tun_detected_by_apply"] is False
        assert non_admin["precheck"]["ready_for_manual_acceptance"] is False
        print("[2/5] OK Windows 非管理员明确 NOT_ADMIN；TUN 未探测到不等于通过")

        with tempfile.TemporaryDirectory(prefix="us-env-realcheck-") as temp:
            output = Path(temp) / "nested" / "real-machine"
            path, sidecar, created = create_record(non_admin, output)
            assert created and path.is_file() and sidecar.is_file()
            original = path.read_bytes()
            assert sha256_lf(path) in sidecar.read_text(encoding="utf-8")
            with path.open("a", encoding="utf-8") as handle:
                handle.write("手工填写不得覆盖\n")
            path2, sidecar2, created2 = create_record(non_admin, output)
            assert path2 == path and sidecar2 == sidecar and not created2
            assert path.read_bytes() != original and path.read_text(encoding="utf-8").endswith("手工填写不得覆盖\n")
            assert len(list(output.glob("*.md"))) == 1 and len(list(output.glob("*.sha256"))) == 1
            print("[3/5] OK 目录与 UTC 记录创建幂等；同名记录和哈希不覆盖手工内容")

            text = path.read_text(encoding="utf-8")
            assert all(f"### {number}. {title}" in text for number, title in CHECK_ITEMS)
            assert text.count("- 结果：UNKNOWN") == 7
            assert "CRLF/CR 统一为 LF" in text and "不得用 dry-run 输出替代" in text
            assert non_admin["real_apply_or_restore_executed"] is False
            print("[4/5] OK 七类填写区、UNKNOWN 初始值、LF 哈希口径及只读边界齐全")

            output_buffer = io.BytesIO()
            # Windows 默认 newline=None 会把写入的 \n 翻译为 \r\n；固定模拟 console 为 LF，
            # 让本断言只验证 UTF-8 重配，避免把平台换行差异误判为编码失败。
            console = io.TextIOWrapper(output_buffer, encoding="gbk", errors="strict", newline="\n")
            _configure_windows_console(windows=True, streams=(console,))
            assert console.encoding.lower().replace("-", "") == "utf8"
            assert console.errors == "replace"
            console.write("[环境] 系统=中文输出\n")
            console.flush()
            assert "[环境] 系统=中文输出\n" in output_buffer.getvalue().decode("utf-8")

            class LegacyStream:
                pass

            class FailingStream:
                def reconfigure(self, **kwargs: Any) -> None:
                    raise OSError("simulated unsupported reconfigure")

            _configure_windows_console(windows=True, streams=(LegacyStream(), FailingStream()))
            untouched = FailingStream()
            _configure_windows_console(windows=False, streams=(untouched,))

            record_bytes = path.read_bytes()
            assert not record_bytes.startswith(b"\xef\xbb\xbf")
            record_text = record_bytes.decode("utf-8")
            assert "管理员 apply/restore" in record_text
            assert "中文系统SELFTEST" in record_text and "中文网卡SELFTEST" in record_text
            assert "\ufffd" not in record_text
            assert "手工填写不得覆盖".encode("utf-8") in record_bytes
            print("[5/5] OK Windows 流重配 UTF-8/replace，异常静默降级；记录仍按 UTF-8 写盘")

        assert non_windows["home_sandboxie"]["status"] == "NOT_WINDOWS"
        missing_home = collect_home_sandboxie(probe=lambda: {
            "ok": False, "dry_run": False, "start_exe": None, "sbieini_exe": None,
            "sandboxie_version": None, "driver_path": None,
            "errors": ["START_EXE_MISSING", "SBIEINI_EXE_MISSING", "SANDBOXIE_VERSION_UNKNOWN"],
        })
        assert missing_home["status"] == "HOME_NOT_READY"
        assert missing_home["install_detected"] is False
        assert missing_home["start_exe_present"] is False
        assert missing_home["sbieini_exe_present"] is False
        assert missing_home["sandboxie_version"] is None
        assert missing_home["acceptance_passed"] is False
        print("[6/7] OK 家庭版未安装/缺 SbieIni/版本 UNKNOWN 失败关闭，不冒充隔离通过")

        ready_report = {
            "ok": True, "dry_run": False,
            "start_exe": r"C:\Program Files\Sandboxie-Plus\Start.exe",
            "sbieini_exe": r"C:\Program Files\Sandboxie-Plus\SbieIni.exe",
            "sandboxie_version": "1.16.4",
            "driver_path": r"C:\Windows\System32\drivers\SbieDrv.sys",
            "errors": [],
        }
        home_ready = collect_precheck(
            windows=True, admin=True, environ={}, platform_text="Windows-home-selftest",
            snapshot_loader=lambda: sample_snapshot, tun_probe=lambda: True,
            home_probe=lambda: ready_report, generated_utc="2026-01-01T00:00:02Z",
        )
        home = home_ready["home_sandboxie"]
        assert home["status"] == "HOME_READY_FOR_MANUAL_ACCEPTANCE"
        assert home["install_detected"] is True
        assert home["start_exe_present"] is True and home["sbieini_exe_present"] is True
        assert home["sandboxie_version"] == "1.16.4"
        assert home["acceptance_passed"] is False
        assert home_ready["real_apply_or_restore_executed"] is False
        assert "HOME_READY" in _record_markdown(home_ready) and "1.16.4" in _record_markdown(home_ready)
        summary = io.StringIO()
        with contextlib.redirect_stdout(summary):
            print_summary(home_ready)
        assert "SbieIni.exe=是" in summary.getvalue() and "版本=1.16.4" in summary.getvalue()

        def failed_home_probe() -> dict[str, Any]:
            raise OSError("SELFTEST synthetic read failure")

        failed_home = collect_home_sandboxie(probe=failed_home_probe)
        assert failed_home["status"] == "HOME_COLLECTION_INCOMPLETE"
        assert failed_home["errors"] == ["HOME_SANDBOXIE_INSPECTION_FAILED"]
        assert failed_home["acceptance_passed"] is False
        print("[7/7] OK 家庭版只读安装/路径/版本记录与摘要齐全；查询异常明确 INCOMPLETE")
    except (AssertionError, OSError) as exc:
        print(f"[FAIL] {type(exc).__name__}: {exc}")
        return 1
    print("=== real_machine_check dry-run 自测通过 5/5（既有七类；未执行真实 apply/restore）===")
    print("=== real_machine_check 家庭版扩展自测通过 2/2（累计 7/7；仅合成探针）===")
    return 0


def main(argv: list[str] | None = None) -> int:
    _configure_windows_console()
    parser = argparse.ArgumentParser(description="us-env v0.2/v0.4 只读真机预检与 UTC 验收记录框架")
    parser.add_argument("--selftest", action="store_true", help="运行临时目录 dry-run 自测")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT, help="记录目录；默认仓库证据目录")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()
    try:
        report = collect_precheck()
        print_summary(report)
        path, sidecar, created = create_record(report, args.output_dir)
        print(f"[记录] {path}（{'新建' if created else '已存在且未覆盖'}）")
        print(f"[哈希] {sidecar}（SHA-256，LF 归一化）")
        print("[边界] 本次仅只读预检；七类真机验收仍为 UNKNOWN，家庭版 HOME_READY 也不等于验收通过。")
        return 0
    except (OSError, subprocess.SubprocessError, RuntimeError) as exc:
        print(f"预检执行失败：{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
