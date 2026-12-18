"""第三轮 Windows Sandbox 只读 preflight。

默认后端仅封装 DESIGN_V02_ROUND3 §2.3 的五条 PowerShell 查询，使用固定参数和
JSON 输出，不接受调用方拼接命令。非 Windows 或 ``USENV_DRY_RUN=1`` 不触达真实
查询；测试注入的 dry-run 后端只提供合成输出，报告始终 ``ok=False``，且真实
虚拟化、SLAT、管理员和代理能力保持 ``null`` / ``UNKNOWN``。

本模块不启用功能、不重启、不启动 Sandbox、不写状态文件或注册表，也不访问网络。
``proxy_path`` 本片固定为 ``UNKNOWN``；默认 ``networking=True`` 因此始终失败关闭。
``networking=False`` 只表示不申请 Sandbox 联网，不会验证或修改任何网络配置。
"""

from __future__ import annotations

import json
import ntpath
import os
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any


REPORT_FIELDS = (
    "ok", "dry_run", "os_edition", "build_number", "os_architecture",
    "is_admin", "virtualization", "slat", "sandbox_feature",
    "sandbox_executable", "proxy_path", "checked_at", "errors",
)
_QUERY_TIMEOUT = 10.0
_ERROR_CODE_RE = re.compile(r"[A-Z][A-Z0-9_]*\Z", re.ASCII)
_PERMISSION_RE = re.compile(
    r"access[^\r\n]*denied|permission|privilege|elevat|administrator|0x80070005",
    re.IGNORECASE,
)
_NOT_FOUND_RE = re.compile(
    r"commandnotfoundexception|not recognized as|cannot find|not found",
    re.IGNORECASE,
)
_RESTART_RE = re.compile(r"restart[^\r\n]*required|reboot[^\r\n]*required|\b3010\b", re.IGNORECASE)

# 只读查询文本固定；JSON 只用于进程 stdout 的严格、跨区域设置解析。
_PS_QUERIES = {
    "os": (
        "Get-CimInstance Win32_OperatingSystem | "
        "Select-Object Caption, OperatingSystemSKU, BuildNumber, OSArchitecture | "
        "ConvertTo-Json -Compress -Depth 3"
    ),
    "processor": (
        "Get-CimInstance Win32_Processor | "
        "Select-Object VirtualizationFirmwareEnabled, SecondLevelAddressTranslationExtensions | "
        "ConvertTo-Json -Compress -Depth 3"
    ),
    "hypervisor": (
        "Get-CimInstance Win32_ComputerSystem | Select-Object HypervisorPresent | "
        "ConvertTo-Json -Compress -Depth 3"
    ),
    "feature": (
        "Get-WindowsOptionalFeature -Online -FeatureName Containers-DisposableClientVM | "
        "Select-Object FeatureName, State | ConvertTo-Json -Compress -Depth 3"
    ),
    "executable": (
        "Get-Command WindowsSandbox.exe -ErrorAction SilentlyContinue | "
        "Select-Object -ExpandProperty Source | ConvertTo-Json -Compress -Depth 3"
    ),
}
_QUERY_PREFIX = {
    "os": "OS_QUERY",
    "processor": "PROCESSOR_QUERY",
    "hypervisor": "HYPERVISOR_QUERY",
    "feature": "FEATURE_QUERY",
    "executable": "EXECUTABLE_QUERY",
}


@dataclass(frozen=True)
class QueryResult:
    """后端单条只读查询的原始结果；stderr 不进入对外报告，避免敏感回显。"""

    stdout: str = ""
    stderr: str = ""
    returncode: int = 0


class PowerShellBackend:
    """仅执行 ``_PS_QUERIES`` 白名单中的五条查询；调用自测不会实例化执行它。"""

    dry_run = False

    def run(self, name: str, timeout: float = _QUERY_TIMEOUT) -> QueryResult:
        if name not in _PS_QUERIES:
            raise ValueError("非白名单只读查询")
        # UTF8Encoding 只影响本子进程 stdout；不修改系统或用户控制台配置。
        command = (
            "$ErrorActionPreference = 'Stop'; "
            "[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false); "
            + _PS_QUERIES[name]
        )
        no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        completed = subprocess.run(
            [
                "powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive",
                "-Command", command,
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="strict",
            timeout=timeout,
            check=False,
            creationflags=no_window,
        )
        return QueryResult(completed.stdout, completed.stderr, completed.returncode)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _dry_forced() -> bool:
    return os.environ.get("USENV_DRY_RUN", "").casefold() in {"1", "true", "yes"}


def _new_report(dry_run: bool) -> dict[str, Any]:
    # 插入顺序与 §2.3 表一致；不得增加所谓“推测成功”的附加字段。
    return {
        "ok": False,
        "dry_run": dry_run,
        "os_edition": None,
        "build_number": None,
        "os_architecture": None,
        "is_admin": None,
        "virtualization": None,
        "slat": None,
        "sandbox_feature": "UNKNOWN",
        "sandbox_executable": None,
        "proxy_path": "UNKNOWN",
        "checked_at": "",
        "errors": [],
    }


def _add_error(report: dict[str, Any], code: str) -> None:
    assert _ERROR_CODE_RE.fullmatch(code), code
    if code not in report["errors"]:
        report["errors"].append(code)


def _finish(report: dict[str, Any], dry_run: bool) -> dict[str, Any]:
    if dry_run:
        _add_error(report, "DRY_RUN")
    report["ok"] = not dry_run and not report["errors"]
    report["checked_at"] = _utc_now()
    return report


def _query(backend: Any, name: str) -> tuple[str | None, str | None]:
    """执行一条白名单查询，把后端异常降为稳定的、查询粒度的错误码。"""
    prefix = _QUERY_PREFIX[name]
    try:
        result = backend.run(name, timeout=_QUERY_TIMEOUT)
    except FileNotFoundError:
        return None, prefix + "_NOT_FOUND"
    except subprocess.TimeoutExpired:
        return None, prefix + "_TIMEOUT"
    except PermissionError:
        return None, prefix + "_PERMISSION_DENIED"
    except (UnicodeError, json.JSONDecodeError):
        return None, prefix + "_PARSE_FAILED"
    except OSError:
        return None, prefix + "_FAILED"
    except Exception:
        # 第三方后端也不能让未知异常被误当成预检通过。
        return None, prefix + "_FAILED"
    if not isinstance(result, QueryResult):
        return None, prefix + "_PARSE_FAILED"
    if (type(result.returncode) is not int or not isinstance(result.stdout, str)
            or not isinstance(result.stderr, str)):
        return None, prefix + "_PARSE_FAILED"
    diagnostic = result.stderr + "\n" + result.stdout
    if result.returncode == 3010 or (result.returncode != 0 and _RESTART_RE.search(diagnostic)):
        return None, "RESTART_REQUIRED"
    if result.returncode != 0:
        if _PERMISSION_RE.search(diagnostic):
            return None, prefix + "_PERMISSION_DENIED"
        if _NOT_FOUND_RE.search(diagnostic):
            return None, prefix + "_NOT_FOUND"
        return None, prefix + "_FAILED"
    return result.stdout, None


def _json_value(raw: str | None) -> Any:
    if raw is None or not raw.strip():
        raise ValueError("empty query output")
    return json.loads(raw)


def _parse_os(raw: str | None) -> tuple[str, str, str, int]:
    value = _json_value(raw)
    if not isinstance(value, dict):
        raise ValueError("OS result is not an object")
    required = {"Caption", "OperatingSystemSKU", "BuildNumber", "OSArchitecture"}
    if not required.issubset(value):
        raise ValueError("OS fields missing")
    caption = value["Caption"]
    sku = value["OperatingSystemSKU"]
    build = value["BuildNumber"]
    architecture = value["OSArchitecture"]
    if not isinstance(caption, str) or not caption.strip():
        raise ValueError("Caption")
    if type(sku) is not int:
        raise ValueError("OperatingSystemSKU")
    if type(build) is int and not isinstance(build, bool):
        build = str(build)
    if not isinstance(build, str) or not re.fullmatch(r"[0-9]{5,6}", build):
        raise ValueError("BuildNumber")
    if not isinstance(architecture, str) or not architecture.strip():
        raise ValueError("OSArchitecture")
    return caption.strip(), build, architecture.strip(), sku


def _supported_os(caption: str, build: str, sku: int) -> bool:
    # SKU 4=Pro、6=Enterprise；Pro N、Pro for Workstations、Home/Server 均不放宽。
    return "windows 11" in caption.casefold() and int(build) >= 22000 and sku in {4, 6}


def _optional_bool(value: Any) -> bool | None:
    if value is None or type(value) is bool:
        return value
    raise ValueError("expected bool or null")


def _parse_processor(raw: str | None) -> tuple[bool | None, bool | None]:
    value = _json_value(raw)
    entries = value if isinstance(value, list) else [value]
    if not entries or any(not isinstance(entry, dict) for entry in entries):
        raise ValueError("processor result shape")
    firmware_values = []
    slat_values = []
    for entry in entries:
        if "VirtualizationFirmwareEnabled" not in entry or "SecondLevelAddressTranslationExtensions" not in entry:
            raise ValueError("processor fields missing")
        firmware_values.append(_optional_bool(entry["VirtualizationFirmwareEnabled"]))
        slat_values.append(_optional_bool(entry["SecondLevelAddressTranslationExtensions"]))

    def aggregate(values: list[bool | None]) -> bool | None:
        if any(item is False for item in values):
            return False
        if values and all(item is True for item in values):
            return True
        return None

    return aggregate(slat_values), aggregate(firmware_values)


def _parse_hypervisor(raw: str | None) -> bool | None:
    value = _json_value(raw)
    if not isinstance(value, dict) or "HypervisorPresent" not in value:
        raise ValueError("hypervisor result shape")
    return _optional_bool(value["HypervisorPresent"])


def _evaluate_virtualization(
    slat: bool | None,
    firmware: bool | None,
    hypervisor: bool | None,
) -> tuple[bool | None, bool]:
    """返回 ``(virtualization, evidence_conflict)``，严格实现 SLAT 硬前提。"""
    conflict = slat is False and hypervisor is True
    if conflict:
        virtualization = None
    elif slat is not True:
        virtualization = False if slat is False else None
    elif firmware is True or hypervisor is True:
        virtualization = True
    elif firmware is False and hypervisor is False:
        virtualization = False
    else:
        virtualization = None
    return virtualization, conflict


def _parse_feature(raw: str | None) -> tuple[str, bool]:
    value = _json_value(raw)
    if not isinstance(value, dict) or value.get("FeatureName") != "Containers-DisposableClientVM":
        raise ValueError("feature identity")
    state = value.get("State")
    if not isinstance(state, str):
        raise ValueError("feature state")
    normalized = re.sub(r"[\s_-]", "", state).casefold()
    if normalized == "enabled":
        return "Enabled", False
    if normalized == "disabled":
        return "Disabled", False
    if normalized in {"enablepending", "disablepending", "pending", "restartneeded", "restartrequired"}:
        return "UNKNOWN", True
    raise ValueError("unknown feature state")


def _parse_executable(raw: str | None) -> str | None:
    if raw is None or not raw.strip():
        return None
    value = json.loads(raw)
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ValueError("executable source")
    value = value.strip()
    if any(ord(char) < 0x20 for char in value):
        raise ValueError("executable control character")
    normalized = ntpath.normpath(value)
    drive, _tail = ntpath.splitdrive(normalized)
    if (not drive or not ntpath.isabs(normalized)
            or ntpath.basename(normalized).casefold() != "windowssandbox.exe"):
        raise ValueError("not an absolute WindowsSandbox.exe source")
    return normalized


def preflight(
    backend: Any = None,
    *,
    networking: bool = True,
    platform: str | None = None,
) -> dict[str, Any]:
    """返回 §2.3 固定字段的只读预检报告。

    ``backend`` 是测试/平台注入点，协议为 ``run(name, timeout) -> QueryResult``。
    注入后端只有显式 ``dry_run=False`` 才会被视为真实后端；合成后端应使用 True。
    ``platform`` 仅用于离线平台分支测试，不会把 dry-run 报告变成真实通过。
    """
    if type(networking) is not bool:
        raise TypeError("networking 只接受严格 bool")
    if platform is None:
        current_platform = getattr(backend, "platform", os.name)
    else:
        current_platform = platform
    is_windows = current_platform == "nt"
    dry_run = not is_windows or _dry_forced()
    if backend is not None:
        dry_run = dry_run or getattr(backend, "dry_run", True) is not False
    report = _new_report(dry_run)

    if not is_windows:
        _add_error(report, "UNSUPPORTED_OS")
        return _finish(report, dry_run)
    if backend is None and dry_run:
        if networking:
            _add_error(report, "PROXY_PATH_UNKNOWN")
        return _finish(report, dry_run)
    if backend is None:
        backend = PowerShellBackend()

    # 1. 先确认 Windows 11 Pro/Enterprise；不支持时不再发起后续查询。
    raw, error = _query(backend, "os")
    if error:
        _add_error(report, error)
        return _finish(report, dry_run)
    try:
        caption, build, architecture, sku = _parse_os(raw)
    except (ValueError, TypeError, json.JSONDecodeError):
        _add_error(report, "OS_QUERY_PARSE_FAILED")
        return _finish(report, dry_run)
    report.update(os_edition=caption, build_number=build, os_architecture=architecture)
    if not _supported_os(caption, build, sku):
        _add_error(report, "UNSUPPORTED_EDITION")
        return _finish(report, dry_run)

    # 2. 分开保留 SLAT、固件与 hypervisor 证据，冲突绝不猜成可用。
    slat = firmware = hypervisor = None
    raw, error = _query(backend, "processor")
    if error:
        _add_error(report, error)
    else:
        try:
            slat, firmware = _parse_processor(raw)
        except (ValueError, TypeError, json.JSONDecodeError):
            _add_error(report, "PROCESSOR_QUERY_PARSE_FAILED")
    raw, error = _query(backend, "hypervisor")
    if error:
        _add_error(report, error)
    else:
        try:
            hypervisor = _parse_hypervisor(raw)
        except (ValueError, TypeError, json.JSONDecodeError):
            _add_error(report, "HYPERVISOR_QUERY_PARSE_FAILED")
    virtualization, conflict = _evaluate_virtualization(slat, firmware, hypervisor)
    if slat is False:
        _add_error(report, "SLAT_DISABLED")
    elif slat is None:
        _add_error(report, "SLAT_UNKNOWN")
    if conflict:
        _add_error(report, "VIRTUALIZATION_EVIDENCE_CONFLICT")
    if virtualization is False:
        _add_error(report, "VIRTUALIZATION_DISABLED")
    elif virtualization is None:
        _add_error(report, "VIRTUALIZATION_UNKNOWN")

    # 3. 功能查询成功才可确认管理员；权限拒绝与查询 UNKNOWN 不混用。
    observed_admin: bool | None = None
    raw, error = _query(backend, "feature")
    if error:
        _add_error(report, error)
        if error == "FEATURE_QUERY_PERMISSION_DENIED":
            observed_admin = False
    else:
        try:
            feature, restart_required = _parse_feature(raw)
            report["sandbox_feature"] = feature
            observed_admin = True
            if restart_required:
                _add_error(report, "RESTART_REQUIRED")
        except (ValueError, TypeError, json.JSONDecodeError):
            _add_error(report, "FEATURE_QUERY_PARSE_FAILED")
    # 详设字面口径是“不是 Enabled”，因此 UNKNOWN/pending 也不能省略该失败码。
    if report["sandbox_feature"] != "Enabled":
        _add_error(report, "SANDBOX_FEATURE_DISABLED")
    if observed_admin is False:
        _add_error(report, "ADMIN_REQUIRED")
    elif observed_admin is None:
        _add_error(report, "ADMIN_UNKNOWN")

    # Get-Command 的成功空结果只表示 executable UNKNOWN，不伪造存在性。
    raw, error = _query(backend, "executable")
    if error:
        _add_error(report, error)
        _add_error(report, "SANDBOX_EXECUTABLE_UNKNOWN")
    else:
        try:
            executable = _parse_executable(raw)
            if executable is None:
                _add_error(report, "SANDBOX_EXECUTABLE_UNKNOWN")
            else:
                report["sandbox_executable"] = executable
        except (ValueError, TypeError, json.JSONDecodeError):
            _add_error(report, "EXECUTABLE_QUERY_PARSE_FAILED")
            _add_error(report, "SANDBOX_EXECUTABLE_UNKNOWN")

    if networking:
        # 本片没有真实代理验证输入；绝不从 generate_wsb 的显式标记反推 VERIFIED。
        _add_error(report, "PROXY_PATH_UNKNOWN")

    if dry_run:
        # §6：dry-run 报告中的真实能力字段不得显示为已通过；其余字段仅是合成模型回显。
        report["is_admin"] = None
        report["virtualization"] = None
        report["slat"] = None
    else:
        report["is_admin"] = observed_admin
        report["virtualization"] = virtualization
        report["slat"] = slat
    return _finish(report, dry_run)


# ---- 全离线注入自测：不实例化真实后端、不查询宿主、不访问网络 -----------------


def _json_result(value: Any, *, returncode: int = 0, stderr: str = "") -> QueryResult:
    return QueryResult(json.dumps(value, ensure_ascii=False), stderr, returncode)


def _base_responses() -> dict[str, Any]:
    return {
        "os": _json_result({
            "Caption": "Microsoft Windows 11 Pro", "OperatingSystemSKU": 4,
            "BuildNumber": "22631", "OSArchitecture": "64-bit",
        }),
        "processor": _json_result({
            "VirtualizationFirmwareEnabled": True,
            "SecondLevelAddressTranslationExtensions": True,
        }),
        "hypervisor": _json_result({"HypervisorPresent": False}),
        "feature": _json_result({
            "FeatureName": "Containers-DisposableClientVM", "State": "Enabled",
        }),
        "executable": _json_result(r"C:\Windows\System32\WindowsSandbox.exe"),
    }


class _FakeBackend:
    dry_run = True
    platform = "nt"

    def __init__(self, responses: dict[str, Any]):
        self.responses = responses
        self.calls: list[tuple[str, float]] = []

    def run(self, name: str, timeout: float = _QUERY_TIMEOUT) -> QueryResult:
        self.calls.append((name, timeout))
        response = self.responses[name]
        if isinstance(response, BaseException):
            raise response
        return response


def _with(**changes: Any) -> dict[str, Any]:
    responses = _base_responses()
    responses.update(changes)
    return responses


def _selftest() -> int:
    good = _FakeBackend(_base_responses())
    report = preflight(good)
    assert tuple(report) == REPORT_FIELDS
    assert report["dry_run"] is True and report["ok"] is False
    assert report["os_edition"] == "Microsoft Windows 11 Pro"
    assert report["build_number"] == "22631" and report["os_architecture"] == "64-bit"
    assert report["is_admin"] is None and report["virtualization"] is None and report["slat"] is None
    assert report["sandbox_feature"] == "Enabled"
    assert report["sandbox_executable"] == r"C:\Windows\System32\WindowsSandbox.exe"
    assert report["proxy_path"] == "UNKNOWN"
    assert report["errors"] == ["PROXY_PATH_UNKNOWN", "DRY_RUN"]
    assert [name for name, _timeout in good.calls] == list(_PS_QUERIES)
    assert all(timeout == _QUERY_TIMEOUT for _name, timeout in good.calls)
    print("[1/12] OK 固定字段、五条查询顺序、支持版本合成回显及 dry-run 真实能力 UNKNOWN")

    offline = preflight(_FakeBackend(_base_responses()), networking=False)
    assert offline["errors"] == ["DRY_RUN"] and offline["ok"] is False
    for invalid in (1, 0, "true", None):
        try:
            preflight(_FakeBackend(_base_responses()), networking=invalid)
        except TypeError:
            pass
        else:
            raise AssertionError("networking 非严格 bool 应拒绝")
    print("[2/12] OK dry-run 即使禁网也不宣称真实通过；networking 严格 bool")

    unsupported_cases = (
        ({"Caption": "Microsoft Windows 10 Pro", "OperatingSystemSKU": 4,
          "BuildNumber": "19045", "OSArchitecture": "64-bit"}, "UNSUPPORTED_EDITION"),
        ({"Caption": "Microsoft Windows 11 Home", "OperatingSystemSKU": 101,
          "BuildNumber": "22631", "OSArchitecture": "64-bit"}, "UNSUPPORTED_EDITION"),
        ({"Caption": "Microsoft Windows 11 Enterprise", "OperatingSystemSKU": 6,
          "BuildNumber": "26100", "OSArchitecture": "ARM64"}, None),
    )
    for os_value, expected in unsupported_cases:
        fake = _FakeBackend(_with(os=_json_result(os_value)))
        item = preflight(fake, networking=False)
        if expected:
            assert expected in item["errors"] and item["ok"] is False
            assert [name for name, _ in fake.calls] == ["os"]
        else:
            assert "UNSUPPORTED_EDITION" not in item["errors"]
    non_windows = preflight(_FakeBackend(_base_responses()), platform="posix")
    assert non_windows["errors"] == ["UNSUPPORTED_OS", "DRY_RUN"]
    assert non_windows["os_edition"] is None and non_windows["ok"] is False
    print("[3/12] OK 非 Windows、Win10/Home 提前失败；Enterprise 支持；后续查询不执行")

    matrix = (
        ((True, True, False), (True, False)),
        ((True, None, True), (True, False)),
        ((True, False, False), (False, False)),
        ((True, False, None), (None, False)),
        ((False, False, False), (False, False)),
        ((False, None, None), (False, False)),
        ((False, True, True), (None, True)),
        ((None, None, True), (None, False)),
    )
    for evidence, expected in matrix:
        assert _evaluate_virtualization(*evidence) == expected
    conflict = preflight(_FakeBackend(_with(
        processor=_json_result({
            "VirtualizationFirmwareEnabled": True,
            "SecondLevelAddressTranslationExtensions": False,
        }),
        hypervisor=_json_result({"HypervisorPresent": True}),
    )))
    assert "VIRTUALIZATION_EVIDENCE_CONFLICT" in conflict["errors"]
    assert "VIRTUALIZATION_UNKNOWN" in conflict["errors"]
    assert conflict["virtualization"] is None and conflict["slat"] is None
    print("[4/12] OK SLAT/固件/hypervisor 三态矩阵与冲突 UNKNOWN，不把 hypervisor 当固件开关")

    disabled = preflight(_FakeBackend(_with(feature=_json_result({
        "FeatureName": "Containers-DisposableClientVM", "State": "Disabled"}))))
    assert disabled["sandbox_feature"] == "Disabled"
    assert "SANDBOX_FEATURE_DISABLED" in disabled["errors"]
    for state in ("EnablePending", "Disable Pending", "RestartNeeded"):
        pending = preflight(_FakeBackend(_with(feature=_json_result({
            "FeatureName": "Containers-DisposableClientVM", "State": state}))))
        assert pending["sandbox_feature"] == "UNKNOWN" and "RESTART_REQUIRED" in pending["errors"]
        assert "SANDBOX_FEATURE_DISABLED" in pending["errors"]
    bad_feature = preflight(_FakeBackend(_with(feature=QueryResult("not-json"))))
    assert bad_feature["sandbox_feature"] == "UNKNOWN"
    assert "FEATURE_QUERY_PARSE_FAILED" in bad_feature["errors"]
    assert "SANDBOX_FEATURE_DISABLED" in bad_feature["errors"]
    print("[5/12] OK 功能 Enabled/Disabled/查询解析失败及 pending RESTART_REQUIRED")

    missing_exe = preflight(_FakeBackend(_with(executable=QueryResult(""))))
    assert missing_exe["sandbox_executable"] is None
    assert missing_exe["errors"].count("SANDBOX_EXECUTABLE_UNKNOWN") == 1
    for raw in (json.dumps("WindowsSandbox.exe"), json.dumps([r"C:\Windows\System32\WindowsSandbox.exe"])):
        invalid = preflight(_FakeBackend(_with(executable=QueryResult(raw))))
        assert invalid["sandbox_executable"] is None
        assert "EXECUTABLE_QUERY_PARSE_FAILED" in invalid["errors"]
        assert "SANDBOX_EXECUTABLE_UNKNOWN" in invalid["errors"]
    print("[6/12] OK 可执行文件成功解析、空结果 UNKNOWN、相对/多路径失败关闭")

    failures = (
        ("os", FileNotFoundError(), "OS_QUERY_NOT_FOUND"),
        ("processor", subprocess.TimeoutExpired("powershell.exe", 10), "PROCESSOR_QUERY_TIMEOUT"),
        ("hypervisor", QueryResult("{broken"), "HYPERVISOR_QUERY_PARSE_FAILED"),
        ("feature", QueryResult("", "Access is denied 0x80070005", 1), "FEATURE_QUERY_PERMISSION_DENIED"),
        ("executable", FileNotFoundError(), "EXECUTABLE_QUERY_NOT_FOUND"),
    )
    for name, response, expected in failures:
        fake = _FakeBackend(_with(**{name: response}))
        item = preflight(fake)
        assert expected in item["errors"], (name, item["errors"])
        assert item["ok"] is False
        if name == "os":
            assert [called for called, _ in fake.calls] == ["os"]
        if name == "feature":
            assert item["is_admin"] is None and "ADMIN_REQUIRED" in item["errors"]
        if name == "executable":
            assert item["sandbox_executable"] is None and "SANDBOX_EXECUTABLE_UNKNOWN" in item["errors"]
    not_found = preflight(_FakeBackend(_with(processor=QueryResult("", "CommandNotFoundException", 1))))
    assert "PROCESSOR_QUERY_NOT_FOUND" in not_found["errors"]
    print("[7/12] OK 命令不存在/超时/解析失败/权限不足均降级 UNKNOWN，不判通过")

    restart = preflight(_FakeBackend(_with(feature=QueryResult("", "restart required", 3010))))
    assert restart["sandbox_feature"] == "UNKNOWN" and "RESTART_REQUIRED" in restart["errors"]
    assert restart["ok"] is False
    print("[8/12] OK 后端 3010/需要重启只报 RESTART_REQUIRED，不自动重启或复用旧结果")

    previous = os.environ.get("USENV_DRY_RUN")
    os.environ["USENV_DRY_RUN"] = "1"
    try:
        forced = preflight(None, platform="nt")
    finally:
        if previous is None:
            os.environ.pop("USENV_DRY_RUN", None)
        else:
            os.environ["USENV_DRY_RUN"] = previous
    assert forced["dry_run"] is True and forced["ok"] is False
    assert forced["errors"] == ["PROXY_PATH_UNKNOWN", "DRY_RUN"]
    assert forced["sandbox_feature"] == "UNKNOWN" and forced["sandbox_executable"] is None
    print("[9/12] OK USENV_DRY_RUN=1 无真实后端查询，全能力 UNKNOWN/null")

    checked = datetime.fromisoformat(report["checked_at"].replace("Z", "+00:00"))
    assert report["checked_at"].endswith("Z") and checked.utcoffset().total_seconds() == 0
    assert all(_ERROR_CODE_RE.fullmatch(code) for item in (report, conflict, disabled, forced)
               for code in item["errors"])
    assert len(report["errors"]) == len(set(report["errors"]))
    print("[10/12] OK checked_at 为 UTC；errors 为稳定、有序、去重错误码")

    assert tuple(_PS_QUERIES) == ("os", "processor", "hypervisor", "feature", "executable")
    assert PowerShellBackend.dry_run is False and _FakeBackend.dry_run is True
    assert "Get-WindowsOptionalFeature" in _PS_QUERIES["feature"]
    assert "Get-Command WindowsSandbox.exe" in _PS_QUERIES["executable"]
    assert all("ConvertTo-Json" in command for command in _PS_QUERIES.values())
    print("[11/12] OK 默认后端仅五条只读 JSON 查询，合成后端不能冒充真实后端")

    # 自测到此只调用 _FakeBackend；没有 subprocess.run、网络、文件或状态目录调用。
    assert report["proxy_path"] == forced["proxy_path"] == "UNKNOWN"
    assert all(item["ok"] is False for item in (report, offline, conflict, disabled, restart, forced))
    print("[12/12] OK proxy_path 固定 UNKNOWN，全部合成路径 ok=False，零真实系统查询/修改")
    print("=== preflight 自测通过 12/12（全离线注入；未执行 PowerShell/Windows/网络/系统修改）===")
    return 0


if __name__ == "__main__":
    raise SystemExit(_selftest())
