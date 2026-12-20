"""Windows 11 家庭版 Sandboxie-Plus 适配器 spike（只读预检 + 命令计划）。

本模块不会安装软件、写 Sandboxie.ini、启动浏览器或删除沙箱。``preflight`` 仅执行
固定 PowerShell JSON 查询；配置与生命周期接口只返回参数数组，真实执行器留待后续
Windows 实验。不得把 dry-run、合成 inspector 或命令计划当成真实隔离成功。

官方语法依据：
- ClosedFilePath / ClosedKeyPath：拒绝包括 read 在内的访问。
- SbieIni：set / append / query；退出码零不代表写入或重载成功。
- Start：/box:、/listpids、/terminate、delete_sandbox；终止与删除均需独立回读。
"""
from __future__ import annotations

import ipaddress
import json
import math
import ntpath
import os
import re
import subprocess
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable, Mapping, Sequence
from urllib.parse import urlsplit

FAQ_URL = "https://sandboxie-plus.github.io/sandboxie-docs/Content/FrequentlyAskedQuestions/"
SBIEINI_URL = "https://sandboxie-plus.github.io/sandboxie-docs/Content/SbieIniCommandLine/"
START_URL = "https://sandboxie-plus.github.io/sandboxie-docs/Content/StartCommandLine/"
CLOSED_FILE_URL = "https://sandboxie-plus.github.io/sandboxie-docs/Content/ClosedFilePath/"
CLOSED_KEY_URL = "https://sandboxie-plus.github.io/sandboxie-docs/Content/ClosedKeyPath/"
ENABLED_URL = "https://sandboxie-plus.github.io/sandboxie-docs/Content/Enabled/"

_QUERY_TIMEOUT = 12.0
_VERSION_RE = re.compile(r"[0-9]+(?:\.[0-9]+){1,3}(?:[-+][A-Za-z0-9.-]+)?\Z", re.ASCII)
_PROFILE_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z", re.ASCII)
_BUILD_RE = re.compile(r"[0-9]{5,6}\Z", re.ASCII)
PROCESS_START_TIME_TOLERANCE_SECONDS = 1.0
_REGISTRY_RE = re.compile(
    r"HKEY_(?:CURRENT_USER|LOCAL_MACHINE|CLASSES_ROOT|USERS|CURRENT_CONFIG)\\.+",
    re.IGNORECASE | re.ASCII,
)
_RECORD_KEYS = {
    "schema_version", "windows_build", "sandboxie_version", "license_tier",
    "license_verified", "evidence_url",
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _dry_forced() -> bool:
    return os.environ.get("USENV_DRY_RUN", "").casefold() in {"1", "true", "yes"}


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _add(report: dict[str, Any], code: str) -> None:
    if code not in report["errors"]:
        report["errors"].append(code)


def _valid_version(value: Any) -> bool:
    return isinstance(value, str) and bool(_VERSION_RE.fullmatch(value.strip()))


def _safe_windows_path(value: Any, expected_name: str | None = None) -> bool:
    if not isinstance(value, str) or not value or value != value.strip():
        return False
    if any(ord(char) < 0x20 for char in value) or any(char in value for char in "/,*?!"):
        return False
    drive, _ = ntpath.splitdrive(value)
    if not drive or not ntpath.isabs(value) or ntpath.normpath(value) != value:
        return False
    if expected_name is not None and ntpath.basename(value).casefold() != expected_name.casefold():
        return False
    return True


@dataclass(frozen=True)
class QueryResult:
    stdout: str = ""
    stderr: str = ""
    returncode: int = 0


# 固定查询：只读取 OS、程序版本/签名、服务和浏览器信息，不写入注册表或文件。
_PS_INSPECTION = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$roots = @("$env:ProgramFiles\Sandboxie-Plus", "$env:ProgramFiles\Sandboxie")
$start = @($roots | ForEach-Object { Join-Path $_ 'Start.exe' } | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf }) | Select-Object -First 1
$ini = @($roots | ForEach-Object { Join-Path $_ 'SbieIni.exe' } | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf }) | Select-Object -First 1
$driver = Join-Path $env:SystemRoot 'System32\drivers\SbieDrv.sys'
function SignatureStatus([string]$path) {
    if ($path -and (Test-Path -LiteralPath $path -PathType Leaf)) {
        return (Get-AuthenticodeSignature -LiteralPath $path).Status.ToString()
    }
    return $null
}
function FileVersion([string]$path) {
    if ($path -and (Test-Path -LiteralPath $path -PathType Leaf)) {
        return (Get-Item -LiteralPath $path).VersionInfo.ProductVersion
    }
    return $null
}
$browserPaths = @(
    [pscustomobject]@{ Browser='chrome'; Path="$env:ProgramFiles\Google\Chrome\Application\chrome.exe" },
    [pscustomobject]@{ Browser='chrome'; Path="${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe" },
    [pscustomobject]@{ Browser='chrome'; Path="$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe" },
    [pscustomobject]@{ Browser='edge'; Path="${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe" },
    [pscustomobject]@{ Browser='edge'; Path="$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe" }
)
$browsers = @($browserPaths | Where-Object { $_.Path -and (Test-Path -LiteralPath $_.Path -PathType Leaf) } | ForEach-Object {
    [pscustomobject]@{ Browser=$_.Browser; Path=$_.Path; Version=(FileVersion $_.Path); Signature=(SignatureStatus $_.Path) }
})
$os = Get-CimInstance Win32_OperatingSystem
$service = Get-CimInstance Win32_Service -Filter "Name='SbieSvc'" -ErrorAction SilentlyContinue
[pscustomobject]@{
    Caption=$os.Caption; BuildNumber=[string]$os.BuildNumber; OSArchitecture=$os.OSArchitecture;
    StartExe=$start; SbieIniExe=$ini; SandboxieVersion=(FileVersion $start);
    StartSignature=(SignatureStatus $start); DriverPath=$driver;
    DriverSignature=(SignatureStatus $driver); ServiceState=$service.State;
    Browsers=$browsers
} | ConvertTo-Json -Compress -Depth 5
"""


class PowerShellInspector:
    """真实 Windows 只读查询器；没有动态命令输入。"""

    dry_run = False
    platform = "nt"

    def run(self, timeout: float = _QUERY_TIMEOUT) -> QueryResult:
        no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        completed = subprocess.run(
            ["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", _PS_INSPECTION],
            capture_output=True, text=True, encoding="utf-8", errors="strict",
            timeout=timeout, check=False, creationflags=no_window,
        )
        return QueryResult(completed.stdout, completed.stderr, completed.returncode)


def _new_report(dry_run: bool, platform: str) -> dict[str, Any]:
    return {
        "ok": False, "dry_run": dry_run, "platform": platform,
        "os_edition": None, "windows_build": None, "os_architecture": None,
        "sandboxie_version": None, "license_tier": "UNKNOWN",
        "start_exe": None, "sbieini_exe": None, "start_signature": "UNKNOWN",
        "driver_path": None, "driver_signature": "UNKNOWN", "service_state": "UNKNOWN",
        "browser": None, "browser_path": None, "browser_version": None,
        "browser_signature": "UNKNOWN", "checked_at": "", "errors": [],
    }


def _official_evidence_url(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    try:
        parsed = urlsplit(value)
    except ValueError:
        return False
    host = (parsed.hostname or "").casefold()
    if parsed.scheme != "https" or parsed.username or parsed.password or not host:
        return False
    if host in {"sandboxie-plus.com", "www.sandboxie-plus.com", "sandboxie-plus.github.io"}:
        return True
    return host == "github.com" and parsed.path.casefold().startswith("/sandboxie-plus/sandboxie")


def _validate_record(record: Any) -> dict[str, Any] | None:
    if not isinstance(record, Mapping) or set(record) != _RECORD_KEYS:
        return None
    if type(record.get("schema_version")) is not int or record.get("schema_version") != 1:
        return None
    if record.get("license_verified") is not True:
        return None
    build = record.get("windows_build")
    if not isinstance(build, str) or not _BUILD_RE.fullmatch(build):
        return None
    if not _valid_version(record.get("sandboxie_version")):
        return None
    tier = _text(record.get("license_tier"))
    if not tier or tier.casefold() in {"unknown", "unverified", "待定", "未确认"}:
        return None
    if not _official_evidence_url(record.get("evidence_url")):
        return None
    return dict(record)


def preflight(inspector: Any = None, *, deployment_record: Mapping[str, Any] | None = None,
              platform: str | None = None) -> dict[str, Any]:
    """返回只读能力报告；任何缺失证据均为 UNKNOWN/错误并失败关闭。

    合成 inspector 必须显式声明 ``dry_run=False`` 才能走完整解析分支；测试输出仍只是
    fixture，不是 Windows 实跑证据。真实许可必须另附匹配 build/版本的部署记录。
    """
    current_platform = platform or getattr(inspector, "platform", os.name)
    is_windows = current_platform == "nt"
    dry_run = not is_windows or _dry_forced()
    if inspector is not None:
        dry_run = dry_run or getattr(inspector, "dry_run", True) is not False
    report = _new_report(dry_run, current_platform)
    if not is_windows:
        _add(report, "UNSUPPORTED_OS")
        report["checked_at"] = _utc_now()
        _add(report, "DRY_RUN")
        return report
    if inspector is None and dry_run:
        report["checked_at"] = _utc_now()
        _add(report, "DRY_RUN")
        return report
    if inspector is None:
        inspector = PowerShellInspector()
    try:
        result = inspector.run(timeout=_QUERY_TIMEOUT)
    except FileNotFoundError:
        result = None
        _add(report, "INSPECTOR_NOT_FOUND")
    except subprocess.TimeoutExpired:
        result = None
        _add(report, "INSPECTOR_TIMEOUT")
    except (OSError, UnicodeError):
        result = None
        _add(report, "INSPECTION_FAILED")
    except Exception:
        result = None
        _add(report, "INSPECTION_FAILED")
    if result is not None:
        if not isinstance(result, QueryResult) or type(result.returncode) is not int:
            _add(report, "INSPECTION_PARSE_FAILED")
            observation = None
        elif result.returncode != 0:
            _add(report, "INSPECTION_FAILED")
            observation = None
        else:
            try:
                observation = json.loads(result.stdout)
                if not isinstance(observation, dict):
                    raise ValueError("inspection root")
            except (ValueError, TypeError, json.JSONDecodeError):
                _add(report, "INSPECTION_PARSE_FAILED")
                observation = None
    else:
        observation = None

    if observation is not None:
        caption = _text(observation.get("Caption"))
        build = _text(observation.get("BuildNumber"))
        architecture = _text(observation.get("OSArchitecture"))
        report.update(os_edition=caption or None, windows_build=build or None,
                      os_architecture=architecture or None)
        if "windows 11" not in caption.casefold() or "64" not in architecture:
            _add(report, "WINDOWS_11_64_REQUIRED")
        if not _BUILD_RE.fullmatch(build) or int(build) < 22000:
            _add(report, "BUILD_UNKNOWN")

        start = observation.get("StartExe")
        ini = observation.get("SbieIniExe")
        version = _text(observation.get("SandboxieVersion"))
        report.update(start_exe=start if isinstance(start, str) else None,
                      sbieini_exe=ini if isinstance(ini, str) else None,
                      sandboxie_version=version or None)
        if not _safe_windows_path(start, "Start.exe"):
            _add(report, "START_EXE_MISSING")
        if not _safe_windows_path(ini, "SbieIni.exe"):
            _add(report, "SBIEINI_EXE_MISSING")
        if not _valid_version(version):
            _add(report, "SANDBOXIE_VERSION_UNKNOWN")
        start_signature = _text(observation.get("StartSignature")) or "UNKNOWN"
        report["start_signature"] = start_signature
        if start_signature.casefold() != "valid":
            _add(report, "START_SIGNATURE_INVALID")

        driver = observation.get("DriverPath")
        driver_signature = _text(observation.get("DriverSignature")) or "UNKNOWN"
        report.update(driver_path=driver if isinstance(driver, str) else None,
                      driver_signature=driver_signature)
        if not _safe_windows_path(driver, "SbieDrv.sys"):
            _add(report, "DRIVER_MISSING")
        if driver_signature.casefold() != "valid":
            _add(report, "DRIVER_SIGNATURE_INVALID")
        service_state = _text(observation.get("ServiceState")) or "UNKNOWN"
        report["service_state"] = service_state
        if service_state.casefold() != "running":
            _add(report, "SERVICE_NOT_RUNNING")

        raw_browsers = observation.get("Browsers")
        if isinstance(raw_browsers, dict):
            raw_browsers = [raw_browsers]
        candidates = []
        if isinstance(raw_browsers, list):
            for item in raw_browsers:
                if not isinstance(item, dict):
                    continue
                browser = item.get("Browser")
                path = item.get("Path")
                browser_version = _text(item.get("Version"))
                signature = _text(item.get("Signature"))
                expected = "chrome.exe" if browser == "chrome" else "msedge.exe" if browser == "edge" else ""
                if (expected and _safe_windows_path(path, expected) and _valid_version(browser_version)
                        and signature.casefold() == "valid"):
                    candidates.append((browser, path, browser_version, signature))
        if not candidates:
            _add(report, "BROWSER_UNAVAILABLE")
        else:
            chosen = next((item for item in candidates if item[0] == "chrome"), candidates[0])
            report.update(browser=chosen[0], browser_path=chosen[1],
                          browser_version=chosen[2], browser_signature=chosen[3])

        if deployment_record is None:
            _add(report, "LICENSE_UNKNOWN")
        else:
            record = _validate_record(deployment_record)
            if record is None:
                _add(report, "LICENSE_RECORD_INVALID")
            else:
                report["license_tier"] = record["license_tier"].strip()
                if record["windows_build"] != build:
                    _add(report, "LICENSE_BUILD_MISMATCH")
                if record["sandboxie_version"].strip() != version:
                    _add(report, "LICENSE_VERSION_MISMATCH")
    elif deployment_record is not None and _validate_record(deployment_record) is None:
        _add(report, "LICENSE_RECORD_INVALID")

    if dry_run:
        _add(report, "DRY_RUN")
    report["ok"] = not dry_run and not report["errors"]
    report["checked_at"] = _utc_now()
    return report


@dataclass(frozen=True)
class SandboxSpec:
    transaction_id: str
    browser: str
    browser_path: str
    user_data_dir: str
    profile_name: str
    closed_file_paths: tuple[str, ...]
    closed_key_paths: tuple[str, ...]

    @property
    def box_name(self) -> str:
        # 30 字符以内，96 bit 事务命名空间；完整 UUID 仍由外层状态保存。
        return "UsEnv_" + uuid.UUID(self.transaction_id).hex[:24]


def default_closed_file_paths(local_app_data: str, user_profile: str) -> tuple[str, ...]:
    if not _safe_windows_path(local_app_data) or not _safe_windows_path(user_profile):
        raise ValueError("LOCALAPPDATA/USERPROFILE 必须是规范绝对 Windows 路径")
    return (
        ntpath.join(local_app_data, "Google", "Chrome", "User Data"),
        ntpath.join(local_app_data, "Microsoft", "Edge", "User Data"),
        ntpath.join(user_profile, "Desktop"),
        ntpath.join(user_profile, "Documents"),
        ntpath.join(user_profile, "Downloads"),
    )


def default_closed_key_paths() -> tuple[str, ...]:
    return (
        r"HKEY_CURRENT_USER\Software\Google\Chrome",
        r"HKEY_CURRENT_USER\Software\Microsoft\Edge",
    )


def make_transaction_spec(transaction_id: str, browser: str, browser_path: str,
                          user_data_dir: str, local_app_data: str, user_profile: str,
                          profile_name: str = "UsEnv-US") -> SandboxSpec:
    """生成带默认个人目录闭路径的事务规格；不探测或复制日常档案。"""
    return SandboxSpec(
        transaction_id=transaction_id, browser=browser, browser_path=browser_path,
        user_data_dir=user_data_dir, profile_name=profile_name,
        closed_file_paths=default_closed_file_paths(local_app_data, user_profile),
        closed_key_paths=default_closed_key_paths(),
    )


def _under(path: str, parent: str) -> bool:
    try:
        return ntpath.commonpath((path.casefold(), parent.casefold())) == parent.casefold()
    except ValueError:
        return False


def validate_spec(spec: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(spec, SandboxSpec):
        return ["SPEC_INVALID"]
    try:
        parsed = uuid.UUID(spec.transaction_id)
        if str(parsed) != spec.transaction_id:
            errors.append("TRANSACTION_ID_INVALID")
    except (ValueError, TypeError, AttributeError):
        errors.append("TRANSACTION_ID_INVALID")
    expected = {"chrome": "chrome.exe", "edge": "msedge.exe"}.get(spec.browser)
    if expected is None:
        errors.append("BROWSER_UNSUPPORTED")
    elif not _safe_windows_path(spec.browser_path, expected):
        errors.append("BROWSER_PATH_INVALID")
    if not _safe_windows_path(spec.user_data_dir) or ntpath.dirname(spec.user_data_dir) == spec.user_data_dir:
        errors.append("USER_DATA_DIR_INVALID")
    if not isinstance(spec.profile_name, str) or not _PROFILE_RE.fullmatch(spec.profile_name):
        errors.append("PROFILE_NAME_INVALID")
    if not isinstance(spec.closed_file_paths, tuple) or not spec.closed_file_paths:
        errors.append("CLOSED_FILE_PATHS_REQUIRED")
        files = ()
    else:
        files = spec.closed_file_paths
    if not isinstance(spec.closed_key_paths, tuple) or not spec.closed_key_paths:
        errors.append("CLOSED_KEY_PATHS_REQUIRED")
        keys = ()
    else:
        keys = spec.closed_key_paths
    normalized_files = []
    for path in files:
        if not _safe_windows_path(path) or ntpath.dirname(path) == path:
            errors.append("CLOSED_FILE_PATH_INVALID")
        else:
            normalized_files.append(ntpath.normpath(path).casefold())
    if len(normalized_files) != len(set(normalized_files)):
        errors.append("CLOSED_FILE_PATH_DUPLICATE")
    normalized_keys = []
    for key in keys:
        if (not isinstance(key, str) or not _REGISTRY_RE.fullmatch(key)
                or any(char in key for char in "\r\n,*?!")):
            errors.append("CLOSED_KEY_PATH_INVALID")
        else:
            normalized_keys.append(key.casefold())
    if len(normalized_keys) != len(set(normalized_keys)):
        errors.append("CLOSED_KEY_PATH_DUPLICATE")
    if _safe_windows_path(spec.user_data_dir) and any(_under(spec.user_data_dir, path) for path in files if isinstance(path, str)):
        errors.append("PROFILE_PATH_CLOSED")
    return list(dict.fromkeys(errors))


def _checked_tools(start_exe: str, sbieini_exe: str) -> None:
    if not _safe_windows_path(start_exe, "Start.exe"):
        raise ValueError("START_EXE_INVALID")
    if not _safe_windows_path(sbieini_exe, "SbieIni.exe"):
        raise ValueError("SBIEINI_EXE_INVALID")


def _checked_spec(spec: SandboxSpec) -> None:
    errors = validate_spec(spec)
    if errors:
        raise ValueError(",".join(errors))


def configuration_plan(spec: SandboxSpec, sbieini_exe: str) -> list[list[str]]:
    """SbieIni 参数计划；执行前后必须分别确认 box 不存在及逐值回读。"""
    _checked_spec(spec)
    _checked_tools(r"C:\Program Files\Sandboxie-Plus\Start.exe", sbieini_exe)
    commands = [[sbieini_exe, "set", spec.box_name, "Enabled", "y"]]
    commands.extend([sbieini_exe, "append", spec.box_name, "ClosedFilePath", path]
                    for path in spec.closed_file_paths)
    commands.extend([sbieini_exe, "append", spec.box_name, "ClosedKeyPath", key]
                    for key in spec.closed_key_paths)
    return commands


def configuration_readback_plan(spec: SandboxSpec, sbieini_exe: str) -> list[list[str]]:
    _checked_spec(spec)
    _checked_tools(r"C:\Program Files\Sandboxie-Plus\Start.exe", sbieini_exe)
    return [[sbieini_exe, "query", spec.box_name, setting]
            for setting in ("Enabled", "ClosedFilePath", "ClosedKeyPath")]


def box_inventory_command(sbieini_exe: str) -> list[str]:
    _checked_tools(r"C:\Program Files\Sandboxie-Plus\Start.exe", sbieini_exe)
    return [sbieini_exe, "query", "*"]


def box_inventory_contains(output: str, box_name: str) -> bool:
    """严格解析配置节枚举；空输出或无 GlobalSettings 均不能证明目标节不存在。"""
    if not isinstance(output, str) or not re.fullmatch(r"UsEnv_[0-9a-f]{24}", box_name, re.ASCII):
        raise ValueError("BOX_INVENTORY_INVALID")
    sections = [line.strip() for line in output.splitlines() if line.strip()]
    # 官方文档说明空输出也可能是查询失败；必须看到 GlobalSettings 才能确认枚举有回应。
    if not sections or sections[0].casefold() != "globalsettings":
        raise ValueError("BOX_INVENTORY_UNKNOWN")
    if any(not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", section, re.ASCII) for section in sections):
        raise ValueError("BOX_INVENTORY_INVALID")
    return box_name.casefold() in {section.casefold() for section in sections}


def assert_box_absent(output: str, box_name: str) -> None:
    if box_inventory_contains(output, box_name):
        raise ValueError("BOX_ALREADY_EXISTS")


def readback_matches(setting: str, expected: Sequence[str], output: str) -> bool:
    if setting not in {"Enabled", "ClosedFilePath", "ClosedKeyPath"} or not isinstance(output, str):
        return False
    actual = [line.strip() for line in output.splitlines() if line.strip()]
    if len(actual) != len(expected) or not actual:
        return False
    if setting == "Enabled":
        return len(expected) == 1 and expected[0].casefold() == "y" and actual[0].casefold() == "y"
    normalize = (lambda value: ntpath.normpath(value).casefold()) if setting == "ClosedFilePath" else str.casefold
    return sorted(map(normalize, actual)) == sorted(map(normalize, expected))


def browser_launch_command(spec: SandboxSpec, start_exe: str) -> list[str]:
    _checked_spec(spec)
    _checked_tools(start_exe, r"C:\Program Files\Sandboxie-Plus\SbieIni.exe")
    return [
        start_exe, "/box:" + spec.box_name, spec.browser_path,
        "--user-data-dir=" + spec.user_data_dir,
        "--profile-directory=" + spec.profile_name,
        "--no-first-run", "--no-default-browser-check", "--disable-sync",
        "--disable-extensions", "about:blank",
    ]


def process_list_command(spec: SandboxSpec, start_exe: str) -> list[str]:
    _checked_spec(spec)
    _checked_tools(start_exe, r"C:\Program Files\Sandboxie-Plus\SbieIni.exe")
    return [start_exe, "/box:" + spec.box_name, "/listpids"]


_PS_GUEST_NETWORK_PROBE = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$tid = [string]$args[0]
$box = [string]$args[1]
$phase = [string]$args[2]

function Read-Json([string]$Url, [bool]$UseProxy, [bool]$DnsJson = $false) {
    $handler = $null
    $client = $null
    try {
        $handler = [System.Net.Http.HttpClientHandler]::new()
        $handler.UseProxy = $UseProxy
        $client = [System.Net.Http.HttpClient]::new($handler)
        $client.Timeout = [TimeSpan]::FromSeconds(8)
        if ($DnsJson) {
            $client.DefaultRequestHeaders.Accept.Add(
                [System.Net.Http.Headers.MediaTypeWithQualityHeaderValue]::new('application/dns-json'))
        }
        return $client.GetStringAsync($Url).GetAwaiter().GetResult()
    } catch {
        return $null
    } finally {
        if ($null -ne $client) { $client.Dispose() }
        if ($null -ne $handler) { $handler.Dispose() }
    }
}

function Convert-JsonObject($Raw) {
    if ($null -eq $Raw) { return $null }
    try { return ($Raw | ConvertFrom-Json -ErrorAction Stop) } catch { return $null }
}

function Test-ViaProxy([string]$Url) {
    try {
        $uri = [System.Uri]$Url
        $proxy = [System.Net.WebRequest]::GetSystemWebProxy().GetProxy($uri)
        return ($proxy.AbsoluteUri -ne $uri.AbsoluteUri)
    } catch { return $false }
}

function Test-TcpDirect([string]$Server, [int]$Port) {
    $client = $null
    try {
        $client = [System.Net.Sockets.TcpClient]::new()
        $connected = $client.ConnectAsync($Server, $Port).Wait(1500)
        return [bool]($connected -and $client.Connected)
    } catch { return $false } finally {
        if ($null -ne $client) { $client.Dispose() }
    }
}

function Test-Udp53Direct([string]$Server) {
    $udp = $null
    try {
        [byte[]]$query = @(
            0x12,0x34,0x01,0x00,0x00,0x01,0x00,0x00,0x00,0x00,0x00,0x00,
            0x07,0x65,0x78,0x61,0x6d,0x70,0x6c,0x65,0x03,0x63,0x6f,0x6d,0x00,
            0x00,0x01,0x00,0x01)
        $udp = [System.Net.Sockets.UdpClient]::new()
        $udp.Client.ReceiveTimeout = 1500
        $udp.Connect($Server, 53)
        [void]$udp.Send($query, $query.Length)
        $remote = [System.Net.IPEndPoint]::new([System.Net.IPAddress]::Any, 0)
        $response = $udp.Receive([ref]$remote)
        return [bool]($null -ne $response -and $response.Length -ge 12)
    } catch { return $false } finally {
        if ($null -ne $udp) { $udp.Dispose() }
    }
}

$exitUrl = 'https://ipwho.is/'
$dohUrl = 'https://1.1.1.1/dns-query?name=example.com&type=A'
$directExitRaw = Read-Json $exitUrl $false
$directExit = Convert-JsonObject $directExitRaw
$dohDirect = Convert-JsonObject (Read-Json $dohUrl $false $true)
$tcp53 = Test-TcpDirect '1.1.1.1' 53
$udp53 = Test-Udp53Direct '1.1.1.1'

if ($phase -eq 'proxy_active') {
    $exit = Convert-JsonObject (Read-Json $exitUrl $true)
    $dnsProxy = Convert-JsonObject (Read-Json $dohUrl $true $true)
    $viaProxy = Test-ViaProxy $exitUrl
    $dnsViaProxy = (Test-ViaProxy $dohUrl) -and $null -ne $dnsProxy -and @($dnsProxy.Answer).Count -gt 0
    [pscustomobject]@{
        SchemaVersion=1; TransactionId=$tid; BoxName=$box;
        Source='sandboxie_start'; Phase='proxy_active';
        ExitIP=[string]$exit.ip; CountryCode=[string]$exit.country_code;
        ViaProxy=[bool]$viaProxy; DNSViaProxy=[bool]$dnsViaProxy;
        DoHDirectBlocked=[bool]($null -eq $dohDirect);
        TCP53DirectBlocked=[bool](-not $tcp53); UDP53DirectBlocked=[bool](-not $udp53)
    } | ConvertTo-Json -Compress
} elseif ($phase -eq 'proxy_stopped') {
    # 这两个布尔值固定为 false，只能由宿主包装器在停止/恢复回读后覆盖。
    [pscustomobject]@{
        SchemaVersion=1; TransactionId=$tid; BoxName=$box;
        Source='sandboxie_start'; Phase='proxy_stopped';
        ProxyStopConfirmed=$false; ProxyRestartConfirmed=$false;
        DirectConnectObserved=[bool]($null -ne $directExitRaw);
        DirectDNSObserved=[bool]($null -ne $dohDirect -or $tcp53 -or $udp53);
        DirectExitIP=$(if ($null -ne $directExitRaw -and $null -ne $directExit) { [string]$directExit.ip } else { $null })
    } | ConvertTo-Json -Compress
} else {
    throw 'GUEST_PROBE_PHASE_INVALID'
}
"""

_PS_GUEST_PROXY_STOP_WRAPPER = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$start = [string]$args[0]
$tid = [string]$args[1]
$box = [string]$args[2]
$probe = [string]$args[3]
$cores = @(Get-CimInstance Win32_Process | Where-Object {
    $_.Name -match '^(verge-mihomo|mihomo|clash-meta|clash)(\.exe)?$' -and
    $_.ExecutablePath -and $_.CommandLine
})
if ($cores.Count -ne 1) { throw 'GUEST_PROXY_CORE_IDENTITY_UNKNOWN' }
$core = $cores[0]
$corePath = [string]$core.ExecutablePath
$coreCommand = [string]$core.CommandLine
$stopConfirmed = $false
$restartConfirmed = $false
$restartNeeded = $false
$observation = $null
try {
    $restartNeeded = $true
    Stop-Process -Id $core.ProcessId -Force -ErrorAction Stop
    for ($i = 0; $i -lt 20; $i++) {
        if (-not (Get-Process -Id $core.ProcessId -ErrorAction SilentlyContinue)) { break }
        Start-Sleep -Milliseconds 250
    }
    $stopConfirmed = -not [bool](Get-Process -Id $core.ProcessId -ErrorAction SilentlyContinue)
    if (-not $stopConfirmed) { throw 'GUEST_PROXY_STOP_UNCONFIRMED' }
    $raw = & $start ("/box:" + $box) '/wait' 'powershell.exe' '-NoLogo' '-NoProfile' `
        '-NonInteractive' '-Command' $probe $tid $box 'proxy_stopped' 2>$null
    if ($LASTEXITCODE -ne 0) { throw 'GUEST_STOPPED_PROBE_FAILED' }
    $observation = ($raw -join "`n") | ConvertFrom-Json -ErrorAction Stop
} finally {
    if ($restartNeeded) {
        try {
            $alive = @(Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -eq $corePath })
            if ($alive.Count -gt 0) {
                # 停止失败或原进程仍存活时绝不重复启动第二份核心。
                $restartConfirmed = $true
            } else {
                $shell = New-Object -ComObject WScript.Shell
                [void]$shell.Run($coreCommand, 0, $false)
                for ($i = 0; $i -lt 20; $i++) {
                    $alive = @(Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -eq $corePath })
                    if ($alive.Count -gt 0) { $restartConfirmed = $true; break }
                    Start-Sleep -Milliseconds 500
                }
            }
        } catch { $restartConfirmed = $false }
    }
}
if ($null -eq $observation) { throw 'GUEST_STOPPED_PROBE_OUTPUT_UNKNOWN' }
$observation.ProxyStopConfirmed = [bool]$stopConfirmed
$observation.ProxyRestartConfirmed = [bool]$restartConfirmed
$observation | ConvertTo-Json -Compress
"""


def guest_active_probe_command(spec: SandboxSpec, start_exe: str) -> list[str]:
    """在本事务 box 内等待网络探针结束；原始出口仅存在命令 stdout。"""
    _checked_spec(spec)
    _checked_tools(start_exe, r"C:\Program Files\Sandboxie-Plus\SbieIni.exe")
    return [
        start_exe, "/box:" + spec.box_name, "/wait", "powershell.exe",
        "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", _PS_GUEST_NETWORK_PROBE,
        spec.transaction_id, spec.box_name, "proxy_active",
    ]


def guest_proxy_stopped_probe_command(spec: SandboxSpec, start_exe: str) -> list[str]:
    """宿主包装器只停止唯一核心并在 finally 恢复；实际直连探针仍经 Start /box 执行。"""
    _checked_spec(spec)
    _checked_tools(start_exe, r"C:\Program Files\Sandboxie-Plus\SbieIni.exe")
    return [
        "powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive",
        "-Command", _PS_GUEST_PROXY_STOP_WRAPPER,
        start_exe, spec.transaction_id, spec.box_name, _PS_GUEST_NETWORK_PROBE,
    ]


def normalize_exit_ip(value: Any) -> str | None:
    """规范化出口 IP；本机/未指定/组播/链路本地地址不能作为公网出口证据。"""
    if not isinstance(value, str) or not value.strip() or "%" in value:
        return None
    try:
        address = ipaddress.ip_address(value.strip())
    except ValueError:
        return None
    if address.is_unspecified or address.is_loopback or address.is_multicast or address.is_link_local:
        return None
    return address.compressed


def _probe_object(output: Any, spec: SandboxSpec, phase: str, keys: set[str]) -> dict[str, Any] | None:
    _checked_spec(spec)
    if not isinstance(output, str) or not output.strip() or len(output) > 65536:
        return None
    try:
        value = json.loads(output)
    except (ValueError, TypeError, json.JSONDecodeError):
        return None
    if not isinstance(value, dict) or set(value) != keys:
        return None
    if (type(value.get("SchemaVersion")) is not int or value.get("SchemaVersion") != 1
            or value.get("TransactionId") != spec.transaction_id
            or value.get("BoxName") != spec.box_name
            or value.get("Source") != "sandboxie_start"
            or value.get("Phase") != phase):
        return None
    return value


_GUEST_ACTIVE_KEYS = {
    "SchemaVersion", "TransactionId", "BoxName", "Source", "Phase", "ExitIP", "CountryCode",
    "ViaProxy", "DNSViaProxy", "DoHDirectBlocked", "TCP53DirectBlocked", "UDP53DirectBlocked",
}
_GUEST_STOPPED_KEYS = {
    "SchemaVersion", "TransactionId", "BoxName", "Source", "Phase", "ProxyStopConfirmed",
    "ProxyRestartConfirmed", "DirectConnectObserved", "DirectDNSObserved", "DirectExitIP",
}


def parse_guest_active_probe(output: Any, spec: SandboxSpec, host_exit_ip: Any) -> dict[str, Any] | None:
    """严格解析来宾 active 证据；宿主 IP 仅参与比较，不随报告返回。"""
    value = _probe_object(output, spec, "proxy_active", _GUEST_ACTIVE_KEYS)
    if value is None:
        return None
    flags = [value.get(key) for key in (
        "ViaProxy", "DNSViaProxy", "DoHDirectBlocked", "TCP53DirectBlocked", "UDP53DirectBlocked",
    )]
    if any(type(flag) is not bool for flag in flags):
        return None
    guest_ip = normalize_exit_ip(value.get("ExitIP"))
    host_ip = normalize_exit_ip(host_exit_ip)
    country = value.get("CountryCode")
    if guest_ip is None or not isinstance(country, str) or not re.fullmatch(r"[A-Z]{2}", country, re.ASCII):
        return None
    errors: list[str] = []
    unknowns: list[str] = []
    if host_ip is None:
        unknowns.append("GUEST_HOST_EXIT_UNKNOWN")
    exit_ok = host_ip is not None and (guest_ip != host_ip or value["ViaProxy"])
    if host_ip is not None and not exit_ok:
        errors.append("GUEST_EXIT_IP_UNATTRIBUTED")
    if country != "US":
        errors.append("GUEST_EXIT_COUNTRY_MISMATCH")
    if not value["DNSViaProxy"]:
        errors.append("GUEST_DNS_PROXY_UNCONFIRMED")
    if not value["DoHDirectBlocked"]:
        errors.append("GUEST_DOH_DIRECT_NOT_BLOCKED")
    if not value["TCP53DirectBlocked"] or not value["UDP53DirectBlocked"]:
        errors.append("GUEST_PORT_53_DIRECT_NOT_BLOCKED")
    checks = {
        "exit_ip": exit_ok,
        "dns_proxy": bool(value["DNSViaProxy"]),
        "doh_direct_blocked": bool(value["DoHDirectBlocked"]),
        "port_53_direct_blocked": bool(value["TCP53DirectBlocked"] and value["UDP53DirectBlocked"]),
    }
    return {
        "ok": not errors and not unknowns, "source": "sandboxie_start",
        "host_source": "core_apply_live_geo", "checks": checks,
        "errors": errors, "unknowns": unknowns,
    }


def parse_guest_stopped_probe(output: Any, spec: SandboxSpec) -> dict[str, Any] | None:
    """代理停止和恢复必须经包装器回读；任何直连/DNS 回落均明确失败。"""
    value = _probe_object(output, spec, "proxy_stopped", _GUEST_STOPPED_KEYS)
    if value is None:
        return None
    flags = [value.get(key) for key in (
        "ProxyStopConfirmed", "ProxyRestartConfirmed", "DirectConnectObserved", "DirectDNSObserved",
    )]
    direct_ip = value.get("DirectExitIP")
    if any(type(flag) is not bool for flag in flags):
        return None
    if direct_ip is not None and normalize_exit_ip(direct_ip) is None:
        return None
    errors: list[str] = []
    unknowns: list[str] = []
    if not value["ProxyStopConfirmed"]:
        unknowns.append("GUEST_PROXY_STOP_UNCONFIRMED")
    if not value["ProxyRestartConfirmed"]:
        unknowns.append("GUEST_PROXY_RESTART_UNCONFIRMED")
    direct_observed = (value["DirectConnectObserved"] or value["DirectDNSObserved"]
                       or direct_ip is not None)
    if direct_observed:
        errors.append("GUEST_DIRECT_FALLBACK_OBSERVED")
    no_direct = not direct_observed and value["ProxyStopConfirmed"] and value["ProxyRestartConfirmed"]
    return {
        "ok": not errors and not unknowns, "source": "sandboxie_start",
        "checks": {"proxy_stop_no_direct": bool(no_direct)},
        "errors": errors, "unknowns": unknowns,
    }


_PS_PROCESS_IDENTITY = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$pids = @($args | ForEach-Object { [uint32][string]$_ })
$rows = @($pids | ForEach-Object {
    $process = Get-CimInstance Win32_Process -Filter ("ProcessId=" + $_) -ErrorAction SilentlyContinue
    if ($null -ne $process) {
        $created = ([DateTimeOffset]$process.CreationDate).ToUniversalTime()
        [pscustomobject]@{
            ProcessId=[uint32]$process.ProcessId;
            ExecutablePath=$process.ExecutablePath;
            StartTime=$created.ToString("yyyy-MM-ddTHH:mm:ss.fffffffZ")
        }
    }
})
ConvertTo-Json -InputObject @($rows) -Compress -Depth 3
"""


def process_identity_command(pids: Iterable[int]) -> list[str]:
    """固定 PowerShell 只读身份查询计划；PID 仅作为整数参数传入，不拼接脚本。"""
    try:
        values = tuple(pids)
    except TypeError as exc:
        raise ValueError("PROCESS_IDENTITY_PID_INVALID") from exc
    if (not values or len(values) > 4096
            or any(type(pid) is not int or pid <= 0 or pid > 0xFFFFFFFF for pid in values)
            or len(set(values)) != len(values)):
        raise ValueError("PROCESS_IDENTITY_PID_INVALID")
    return [
        "powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive",
        "-Command", _PS_PROCESS_IDENTITY, *(str(pid) for pid in values),
    ]


def parse_process_identities(output: Any) -> dict[int, dict[str, Any]] | None:
    """解析身份 JSON；查询/结构失败返回 None，单条缺路径或时间留给 UNKNOWN 判定。"""
    if not isinstance(output, str) or not output.strip():
        return None
    try:
        value = json.loads(output)
    except (ValueError, TypeError, json.JSONDecodeError):
        return None
    rows = [value] if isinstance(value, dict) else value
    if not isinstance(rows, list):
        return None
    identities: dict[int, dict[str, Any]] = {}
    for row in rows:
        if not isinstance(row, dict):
            return None
        pid = row.get("ProcessId")
        if type(pid) is not int or pid <= 0 or pid > 0xFFFFFFFF or pid in identities:
            return None
        identities[pid] = {
            "image_path": row.get("ExecutablePath"),
            "start_time": row.get("StartTime"),
        }
    return identities


def terminate_command(spec: SandboxSpec, start_exe: str) -> list[str]:
    _checked_spec(spec)
    _checked_tools(start_exe, r"C:\Program Files\Sandboxie-Plus\SbieIni.exe")
    return [start_exe, "/box:" + spec.box_name, "/terminate"]


def delete_contents_command(spec: SandboxSpec, start_exe: str) -> list[str]:
    _checked_spec(spec)
    _checked_tools(start_exe, r"C:\Program Files\Sandboxie-Plus\SbieIni.exe")
    return [start_exe, "/box:" + spec.box_name, "delete_sandbox"]


def content_root_query_command(spec: SandboxSpec, sbieini_exe: str) -> list[str]:
    """由 Sandboxie 展开本事务 FileRootPath；不猜测默认 C:\\Sandbox。"""
    _checked_spec(spec)
    _checked_tools(r"C:\Program Files\Sandboxie-Plus\Start.exe", sbieini_exe)
    return [sbieini_exe, "queryex", spec.box_name, "FileRootPath"]


def parse_content_root(output: Any, spec: SandboxSpec) -> str | None:
    """只接受一个已展开、规范且以本事务 box 命名的绝对内容根。"""
    _checked_spec(spec)
    if not isinstance(output, str):
        return None
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    if len(lines) != 1:
        return None
    root = lines[0]
    if "%" in root or not _safe_windows_path(root, spec.box_name):
        return None
    return root


_PS_CONTENT_ROOT_READBACK = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$root = [string]$args[0]
$box = [string]$args[1]
$rootPresent = Test-Path -LiteralPath $root -ErrorAction Stop
$parent = Split-Path -Parent $root
$prefix = '__Delete_' + $box + '_'
$pending = @()
if ($parent -and (Test-Path -LiteralPath $parent -PathType Container -ErrorAction Stop)) {
    $pending = @(Get-ChildItem -LiteralPath $parent -Force -Directory -ErrorAction Stop |
        Where-Object { $_.Name.StartsWith($prefix, [System.StringComparison]::OrdinalIgnoreCase) })
}
[pscustomobject]@{
    RootPresent=[bool]$rootPresent;
    PendingCount=[int]$pending.Count
} | ConvertTo-Json -Compress
"""


def content_root_readback_command(spec: SandboxSpec, content_root: str) -> list[str]:
    """固定只读 PowerShell 计划；根路径与 box 仅作为参数传入，不拼接脚本。"""
    _checked_spec(spec)
    if not _safe_windows_path(content_root, spec.box_name):
        raise ValueError("SANDBOX_CONTENT_ROOT_INVALID")
    return [
        "powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive",
        "-Command", _PS_CONTENT_ROOT_READBACK, content_root, spec.box_name,
    ]


def parse_content_root_readback(output: Any) -> dict[str, Any] | None:
    """严格解析根目录和同事务 __Delete_<box>_* 待删除目录计数。"""
    if not isinstance(output, str) or not output.strip():
        return None
    try:
        value = json.loads(output)
    except (ValueError, TypeError, json.JSONDecodeError):
        return None
    if not isinstance(value, dict) or set(value) != {"RootPresent", "PendingCount"}:
        return None
    present = value.get("RootPresent")
    pending = value.get("PendingCount")
    if type(present) is not bool or type(pending) is not int or not 0 <= pending <= 4096:
        return None
    return {"root_present": present, "pending_count": pending}


def remove_box_section_command(spec: SandboxSpec, sbieini_exe: str) -> list[str]:
    """官方 SbieIni 整节移除形式；仅作用于 spec 事务上下文中的 box_name。"""
    _checked_spec(spec)
    _checked_tools(r"C:\Program Files\Sandboxie-Plus\Start.exe", sbieini_exe)
    return [sbieini_exe, "set", spec.box_name, "*", ""]


def parse_pid_list(output: str) -> tuple[int, ...]:
    """严格解析 Start /listpids：行数、数量、范围、唯一性全部吻合。"""
    if not isinstance(output, str) or not output.strip():
        raise ValueError("PID_OUTPUT_INVALID")
    lines = [line.strip() for line in output.strip().splitlines()]
    if any(not line or not re.fullmatch(r"[0-9]+", line, re.ASCII) for line in lines):
        raise ValueError("PID_OUTPUT_INVALID")
    count = int(lines[0])
    if count > 4096 or len(lines) != count + 1:
        raise ValueError("PID_OUTPUT_INVALID")
    pids = tuple(int(line) for line in lines[1:])
    if len(set(pids)) != len(pids) or any(pid <= 0 or pid > 0xFFFFFFFF for pid in pids):
        raise ValueError("PID_OUTPUT_INVALID")
    return pids


def _process_image(value: Any) -> str | None:
    """返回可比较的规范化绝对映像路径；非法或缺失路径一律 UNKNOWN。"""
    if not _safe_windows_path(value):
        return None
    return ntpath.normcase(ntpath.normpath(value))


def _process_start_time(value: Any) -> float | None:
    """把合成/注入的 UTC 时间转为 Unix 秒；无时区或非法值不猜测本地时区。"""
    dt: datetime | None = None
    if type(value) in {int, float}:
        try:
            seconds = float(value)
        except (OverflowError, ValueError):
            return None
        return seconds if math.isfinite(seconds) and seconds > 0 else None
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, str) and value.strip():
        text = value.strip()
        # WMI/CIM CreationDate：yyyymmddHHMMSS.ffffff+UUU，尾部是 UTC 偏移分钟。
        cim = re.fullmatch(
            r"(?P<base>[0-9]{14})(?:\.(?P<fraction>[0-9]{1,6}))?(?P<offset>Z|[+-][0-9]{3})",
            text, re.ASCII,
        )
        if cim:
            try:
                base = datetime.strptime(cim.group("base"), "%Y%m%d%H%M%S")
                offset = cim.group("offset")
                minutes = 0 if offset == "Z" else int(offset[:1] + offset[1:])
                dt = base.replace(tzinfo=timezone(timedelta(minutes=minutes)))
                fraction = cim.group("fraction")
                if fraction:
                    dt = dt.replace(microsecond=int(fraction.ljust(6, "0")))
            except (ValueError, OverflowError):
                return None
        elif re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", text, re.ASCII):
            # 14 位整数前缀是缺少 UTC 偏移的 WMI/CIM 同形外观，不是合理的
            # 当代 Unix 秒证据；即使基线与观测同形一致，也必须 UNKNOWN。
            if re.fullmatch(r"[0-9]{14}(?:\.[0-9]+)?", text, re.ASCII):
                return None
            seconds = float(text)
            return seconds if math.isfinite(seconds) and seconds > 0 else None
        else:
            # ISO 8601 必须带 Z 或显式偏移；超过 6 位的小数只截断精度，不做四舍五入。
            iso = text[:-1] + "+00:00" if text.endswith(("Z", "z")) else text
            iso = re.sub(r"(\.[0-9]{6})[0-9]+(?=[+-][0-9]{2}:[0-9]{2}\Z)", r"\1", iso)
            try:
                dt = datetime.fromisoformat(iso)
            except ValueError:
                return None
    if dt is None or dt.tzinfo is None or dt.utcoffset() is None:
        return None
    try:
        seconds = dt.timestamp()
    except (ValueError, OverflowError, OSError):
        return None
    return seconds if math.isfinite(seconds) and seconds > 0 else None


def process_identity_report(spec: SandboxSpec, start_exe: str, output: str,
                            expected_pids: Iterable[int],
                            expected_identities: Mapping[int, Mapping[str, Any]] | None,
                            observed_identities: Mapping[int, Mapping[str, Any]] | None,
                            ) -> dict[str, Any]:
    """核验 PID + 映像路径 + StartTime，并返回不泄露身份正文的结构化报告。

    ``expected_identities`` 是启动时基线，``observed_identities`` 是本次注入/枚举观测；
    两者均按 PID 键控，记录字段为 ``image_path`` 与 ``start_time``。StartTime 接受带时区
    的 ISO 8601、WMI/CIM CreationDate、UTC datetime 或 Unix 秒。固定容差 1.0 秒只用于
    兼容整秒 WMI/工具输出与带小数的 Windows API 表示及截断误差，不允许更大偏差放行。
    任一要素缺失、路径非法或时间无法确定均写入 ``unknowns``；不匹配写入 ``errors``。
    """
    report: dict[str, Any] = {
        "ok": False, "mode": "pid_image_start_time", "checked_pids": [],
        "errors": [], "unknowns": [],
        "tolerance_seconds": PROCESS_START_TIME_TOLERANCE_SECONDS,
    }
    errors: list[str] = report["errors"]
    unknowns: list[str] = report["unknowns"]
    spec_image = _process_image(spec.browser_path) if isinstance(spec, SandboxSpec) else None
    if (not isinstance(spec, SandboxSpec) or validate_spec(spec)
            or not _safe_windows_path(start_exe, "Start.exe") or spec_image is None):
        errors.append("PROCESS_IDENTITY_INPUT_INVALID")
        return report
    try:
        expected = tuple(expected_pids)
    except TypeError:
        errors.append("PROCESS_IDENTITY_INPUT_INVALID")
        return report
    if not expected or any(type(pid) is not int or pid <= 0 for pid in expected):
        errors.append("PROCESS_IDENTITY_INPUT_INVALID")
        return report
    report["checked_pids"] = list(expected)
    try:
        actual = parse_pid_list(output)
    except ValueError:
        unknowns.append("PROCESS_PID_ENUM_UNKNOWN")
        return report
    if not isinstance(expected_identities, Mapping):
        unknowns.append("PROCESS_IDENTITY_EXPECTED_UNKNOWN")
    if not isinstance(observed_identities, Mapping):
        unknowns.append("PROCESS_IDENTITY_OBSERVED_UNKNOWN")
    if unknowns:
        return report
    for pid in expected:
        if pid not in actual:
            errors.append(f"PROCESS_PID_MISMATCH:{pid}")
        baseline = expected_identities.get(pid)
        observed = observed_identities.get(pid)
        if not isinstance(baseline, Mapping):
            unknowns.append(f"PROCESS_IDENTITY_EXPECTED_UNKNOWN:{pid}")
            continue
        if not isinstance(observed, Mapping):
            unknowns.append(f"PROCESS_IDENTITY_OBSERVED_UNKNOWN:{pid}")
            continue
        expected_image = _process_image(baseline.get("image_path"))
        observed_image = _process_image(observed.get("image_path"))
        if expected_image is None or observed_image is None:
            unknowns.append(f"PROCESS_IMAGE_UNKNOWN:{pid}")
        elif expected_image != observed_image or observed_image != spec_image:
            errors.append(f"PROCESS_IMAGE_MISMATCH:{pid}")
        expected_start = _process_start_time(baseline.get("start_time"))
        observed_start = _process_start_time(observed.get("start_time"))
        if expected_start is None or observed_start is None:
            unknowns.append(f"PROCESS_START_TIME_UNKNOWN:{pid}")
        elif abs(expected_start - observed_start) > PROCESS_START_TIME_TOLERANCE_SECONDS:
            errors.append(f"PROCESS_START_TIME_MISMATCH:{pid}")
    report["ok"] = not errors and not unknowns
    return report


def process_identity_confirmed(spec: SandboxSpec, start_exe: str, output: str,
                               expected_pids: Iterable[int], *,
                               expected_identities: Mapping[int, Mapping[str, Any]] | None = None,
                               observed_identities: Mapping[int, Mapping[str, Any]] | None = None,
                               ) -> bool:
    """旧四参数调用保持仅 PID 子集语义；传入任一身份表即启用严格三要素核验。

    需要 UNKNOWN 原因码的调用方应使用 :func:`process_identity_report`；本兼容布尔入口
    只返回其 ``ok``，不会把缺失证据当成匹配，也不会执行任何进程查询命令。
    """
    if expected_identities is not None or observed_identities is not None:
        return process_identity_report(
            spec, start_exe, output, expected_pids, expected_identities, observed_identities,
        )["ok"]
    if validate_spec(spec) or not _safe_windows_path(start_exe, "Start.exe"):
        return False
    try:
        expected = tuple(expected_pids)
    except TypeError:
        return False
    if not expected or any(type(pid) is not int or pid <= 0 for pid in expected):
        return False
    try:
        actual = parse_pid_list(output)
    except ValueError:
        return False
    return set(expected).issubset(actual)
