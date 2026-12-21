"""美国时区与 NTP 时间同步（v0.3）。

真实模式仅在 Windows 且未设置 USENV_DRY_RUN=1 时调用 tzutil/w32tm/sc。
应用前保存原时区、NTP 与服务状态；失败回滚，restore 回读后才清理状态。
非 Windows 使用内存后端，last_sync 永远为 null，不冒充真实 NTP 同步。
"""

from __future__ import annotations

import copy
import ipaddress
import json
import os
import re
import subprocess
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .apply import WINDOWS_TZ
from .nodes import Node


STATE_VERSION = 1
_DRY_BACKEND: "DryTimeBackend | None" = None
_HOST_RE = re.compile(r"(?=.{1,253}\Z)(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)*[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\Z", re.ASCII)
_WINDOWS_TO_IANA = {value: key for key, value in WINDOWS_TZ.items()}


@dataclass
class TimeReport:
    ok: bool
    dry_run: bool
    ntp_server: str
    timezone: str
    last_sync: str | None = None
    errors: list[str] = field(default_factory=list)
    note: str = ""


class TimeError(RuntimeError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _dry_forced() -> bool:
    return os.environ.get("USENV_DRY_RUN", "").casefold() in {"1", "true", "yes"}


def _validate_server(server: str) -> bool:
    if not isinstance(server, str) or not server or server != server.strip():
        return False
    if any(char.isspace() for char in server) or any(ord(char) < 32 for char in server):
        return False
    try:
        ipaddress.ip_address(server)
        return True
    except ValueError:
        return bool(_HOST_RE.fullmatch(server))


def _validate_original(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise TimeError("TIME_STATE_INVALID")
    expected = {"timezone_id", "ntp_server", "ntp_type", "service_start", "service_running"}
    if set(value) != expected:
        raise TimeError("TIME_STATE_INVALID")
    if not all(isinstance(value[key], str) for key in
               ("timezone_id", "ntp_server", "ntp_type", "service_start")):
        raise TimeError("TIME_STATE_INVALID")
    if not value["timezone_id"] or value["ntp_type"] not in {"NTP", "NT5DS", "NoSync", "All"}:
        raise TimeError("TIME_STATE_INVALID")
    if value["service_start"] not in {"auto", "manual", "disabled"}:
        raise TimeError("TIME_STATE_INVALID")
    if type(value["service_running"]) is not bool:
        raise TimeError("TIME_STATE_INVALID")
    return value


def _state_path(*, create: bool = False) -> Path:
    base = Path(os.environ.get("USENV_STATE_DIR") or
                (Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "UsEnv"))
    if create:
        base.mkdir(parents=True, exist_ok=True)
    return base / "time-state.json"


def _atomic_json(path: Path, value: dict[str, Any]) -> None:
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _new_state(original: dict[str, Any], node: Node, server: str) -> dict[str, Any]:
    return {
        "schema_version": STATE_VERSION,
        "created_at": _utc_now(),
        "original": copy.deepcopy(original),
        "target_timezone": node.timezone,
        "target_ntp_server": server,
    }


def _load_state(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise TimeError("TIME_STATE_INVALID") from exc
    if not isinstance(value, dict) or set(value) != {
            "schema_version", "created_at", "original", "target_timezone", "target_ntp_server"}:
        raise TimeError("TIME_STATE_INVALID")
    if value["schema_version"] != STATE_VERSION or not isinstance(value["created_at"], str):
        raise TimeError("TIME_STATE_INVALID")
    # 独立时区同步复用同一快照，但不改 NTP，因此 target_ntp_server 可为空。
    if (not isinstance(value["target_timezone"], str) or not value["target_timezone"]
            or not isinstance(value["target_ntp_server"], str)
            or (value["target_ntp_server"] and not _validate_server(value["target_ntp_server"]))):
        raise TimeError("TIME_STATE_INVALID")
    _validate_original(value["original"])
    return value


def _same_server(actual: str, expected: str) -> bool:
    """比较全部 peer；apply 允许 Windows 自动补标志位，restore 要求原标志位一致。"""
    def peers(value: str) -> list[tuple[str, str]]:
        parsed: list[tuple[str, str]] = []
        for token in value.strip().split():
            parts = token.split(",", 1)
            host = parts[0].strip().strip("[]")
            try:
                host = str(ipaddress.ip_address(host))
            except ValueError:
                host = host.casefold().rstrip(".")
            parsed.append((host, parts[1].casefold() if len(parts) == 2 else ""))
        return parsed

    actual_peers = peers(actual)
    expected_peers = peers(expected)
    if len(actual_peers) != len(expected_peers):
        return False
    return all(
        actual_host == expected_host and (not expected_flags or actual_flags == expected_flags)
        for (actual_host, actual_flags), (expected_host, expected_flags)
        in zip(actual_peers, expected_peers)
    )


def _matches(actual: dict[str, Any], expected: dict[str, Any]) -> bool:
    return (actual["timezone_id"].casefold() == expected["timezone_id"].casefold()
            and _same_server(actual["ntp_server"], expected["ntp_server"])
            and actual["ntp_type"] == expected["ntp_type"]
            and actual["service_start"] == expected["service_start"]
            and actual["service_running"] == expected["service_running"])


def _iana(windows_id: str) -> str:
    return _WINDOWS_TO_IANA.get(windows_id, "UNKNOWN")


class DryTimeBackend:
    dry_run = True

    def __init__(self):
        self.current = {
            "timezone_id": "China Standard Time",
            "ntp_server": "time.windows.com,0x9",
            "ntp_type": "NTP",
            "service_start": "manual",
            "service_running": False,
        }
        self.snapshot_data: dict[str, Any] = {}
        self.fail_on = ""
        self.fail_restore = False
        self.last_sync: str | None = None

    def _fail(self, step: str) -> None:
        if self.fail_on == step:
            raise TimeError({
                "timezone": "TIMEZONE_SET_FAILED",
                "configure": "NTP_CONFIG_FAILED",
                "resync": "NTP_RESYNC_FAILED",
            }.get(step, "TIME_COMMAND_FAILED"))

    def snapshot(self) -> dict[str, Any]:
        self._fail("snapshot")
        return copy.deepcopy(self.current)

    def set_timezone(self, windows_id: str) -> None:
        self._fail("timezone")
        self.current["timezone_id"] = windows_id

    def configure(self, server: str) -> None:
        self._fail("configure")
        self.current.update(ntp_server=server + ",0x9", ntp_type="NTP",
                            service_start="auto", service_running=True)

    def resync(self) -> None:
        self._fail("resync")
        # dry-run 不生成时间戳；这里只证明状态机走到同步步骤。
        self.last_sync = None

    def restore(self, original: dict[str, Any]) -> None:
        if self.fail_restore:
            raise TimeError("TIME_ROLLBACK_FAILED")
        self.current = copy.deepcopy(original)
        self.last_sync = None


class WindowsTimeBackend:
    dry_run = False

    def __init__(self):
        self._running: bool | None = None

    def _run(self, args: list[str], failure: str, timeout: float = 15.0) -> str:
        no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        try:
            completed = subprocess.run(
                args, capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=timeout, check=False, creationflags=no_window,
            )
        except FileNotFoundError as exc:
            raise TimeError("TIME_COMMAND_NOT_FOUND") from exc
        except subprocess.TimeoutExpired as exc:
            raise TimeError("TIME_COMMAND_TIMEOUT") from exc
        except (OSError, UnicodeError) as exc:
            raise TimeError(failure) from exc
        stdout = completed.stdout or ""
        stderr = completed.stderr or ""
        diagnostic = (stderr + "\n" + stdout).casefold()
        if completed.returncode != 0:
            if any(word in diagnostic for word in ("access is denied", "access denied", "0x80070005", "requires elevation")):
                raise TimeError("TIME_ADMIN_REQUIRED")
            raise TimeError(failure)
        return stdout

    def snapshot(self) -> dict[str, Any]:
        script = (
            "$ErrorActionPreference='Stop'; "
            "[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false); "
            "$p=Get-ItemProperty 'HKLM:\\SYSTEM\\CurrentControlSet\\Services\\W32Time\\Parameters'; "
            "$s=Get-CimInstance Win32_Service -Filter \"Name='W32Time'\"; "
            "[pscustomobject]@{TimeZoneId=(Get-TimeZone).Id;NtpServer=[string]$p.NtpServer;"
            "Type=[string]$p.Type;StartMode=[string]$s.StartMode;State=[string]$s.State} | "
            "ConvertTo-Json -Compress"
        )
        raw = self._run(["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive",
                         "-Command", script], "TIME_QUERY_FAILED")
        try:
            value = json.loads(raw)
            start = {"auto": "auto", "manual": "manual", "disabled": "disabled"}[str(value["StartMode"]).casefold()]
            original = {
                "timezone_id": str(value["TimeZoneId"]),
                "ntp_server": "" if value["NtpServer"] is None else str(value["NtpServer"]),
                "ntp_type": str(value["Type"]),
                "service_start": start,
                "service_running": str(value["State"]).casefold() == "running",
            }
            validated = _validate_original(original)
            self._running = validated["service_running"]
            return validated
        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            raise TimeError("TIME_QUERY_PARSE_FAILED") from exc

    def set_timezone(self, windows_id: str) -> None:
        self._run(["tzutil.exe", "/s", windows_id], "TIMEZONE_SET_FAILED")

    def configure(self, server: str) -> None:
        self._run(["sc.exe", "config", "w32time", "start=", "auto"], "NTP_SERVICE_CONFIG_FAILED")
        self._run(["w32tm.exe", "/config", f"/manualpeerlist:{server}",
                   "/syncfromflags:manual"], "NTP_CONFIG_FAILED")
        if self._running is not True:
            self._run(["sc.exe", "start", "w32time"], "NTP_SERVICE_START_FAILED")
            self._running = True
        self._run(["w32tm.exe", "/config", "/update"], "NTP_CONFIG_FAILED")

    def resync(self) -> None:
        self._run(["w32tm.exe", "/resync", "/force"], "NTP_RESYNC_FAILED", timeout=30.0)
        self._run(["w32tm.exe", "/query", "/status"], "NTP_STATUS_UNKNOWN")

    def restore(self, original: dict[str, Any]) -> None:
        current = self.snapshot()
        self._run(["tzutil.exe", "/s", original["timezone_id"]], "TIME_RESTORE_FAILED")
        self._run(["sc.exe", "config", "w32time", "start=", original["service_start"]],
                  "TIME_RESTORE_FAILED")
        sync_flag = {"NTP": "manual", "NT5DS": "domhier", "NoSync": "no", "All": "all"}[original["ntp_type"]]
        args = ["w32tm.exe", "/config"]
        if original["ntp_server"]:
            args.append(f"/manualpeerlist:{original['ntp_server']}")
        args.append(f"/syncfromflags:{sync_flag}")
        self._run(args, "TIME_RESTORE_FAILED")
        if original["service_running"]:
            if not current["service_running"]:
                self._run(["sc.exe", "start", "w32time"], "TIME_RESTORE_FAILED")
            self._run(["w32tm.exe", "/config", "/update"], "TIME_RESTORE_FAILED")
        elif current["service_running"]:
            self._run(["sc.exe", "stop", "w32time"], "TIME_RESTORE_FAILED")
        self._running = original["service_running"]


def _default_backend() -> DryTimeBackend | WindowsTimeBackend:
    global _DRY_BACKEND
    if os.name == "nt" and not _dry_forced():
        return WindowsTimeBackend()
    if _DRY_BACKEND is None:
        _DRY_BACKEND = DryTimeBackend()
    return _DRY_BACKEND


def _state_exists(backend: Any) -> bool:
    if backend.dry_run:
        return bool(backend.snapshot_data)
    return _state_path().is_file()


def _save_state(backend: Any, state: dict[str, Any]) -> None:
    if backend.dry_run:
        backend.snapshot_data = copy.deepcopy(state)
    else:
        _atomic_json(_state_path(create=True), state)


def _clear_state(backend: Any) -> None:
    if backend.dry_run:
        backend.snapshot_data = {}
    else:
        _state_path().unlink()


def _read_active_state(backend: Any) -> dict[str, Any]:
    if backend.dry_run:
        if not backend.snapshot_data:
            raise TimeError("TIME_STATE_NOT_FOUND")
        state = copy.deepcopy(backend.snapshot_data)
        _load_validate_memory(state)
        return state
    path = _state_path()
    if not path.is_file():
        raise TimeError("TIME_STATE_NOT_FOUND")
    return _load_state(path)


def _load_validate_memory(state: dict[str, Any]) -> None:
    if set(state) != {"schema_version", "created_at", "original", "target_timezone", "target_ntp_server"}:
        raise TimeError("TIME_STATE_INVALID")
    if (state["schema_version"] != STATE_VERSION
            or not isinstance(state["target_timezone"], str) or not state["target_timezone"]):
        raise TimeError("TIME_STATE_INVALID")
    if not isinstance(state["target_ntp_server"], str):
        raise TimeError("TIME_STATE_INVALID")
    if state["target_ntp_server"] and not _validate_server(state["target_ntp_server"]):
        raise TimeError("TIME_STATE_INVALID")
    _validate_original(state["original"])


def _report(backend: Any, server: str, timezone_name: str, errors: list[str], note: str,
            *, ok: bool = False, last_sync: str | None = None) -> TimeReport:
    if backend.dry_run:
        last_sync = None
        note = "dry-run：仅内存状态模型，未修改真实时区/NTP，未进行真实同步；" + note
    return TimeReport(ok=ok and not errors, dry_run=backend.dry_run, ntp_server=server,
                      timezone=timezone_name, last_sync=last_sync,
                      errors=list(dict.fromkeys(errors)), note=note)


def _with_raw_timezone(note: str, windows_id: str) -> str:
    """非美区补充原始 Windows ID；美国 IANA 映射命中时保持原报告口径。"""
    if _iana(windows_id) == "UNKNOWN":
        return note + f"；Windows 时区原始 ID={windows_id}"
    return note


def apply(node: Node, ntp_server: str, backend: Any | None = None) -> TimeReport:
    backend = backend or _default_backend()
    timezone_name = getattr(node, "timezone", "") if isinstance(node, Node) else ""
    if timezone_name not in WINDOWS_TZ:
        return _report(backend, ntp_server if isinstance(ntp_server, str) else "",
                       timezone_name or "UNKNOWN", ["TIMEZONE_UNSUPPORTED"], "节点时区未映射")
    if not _validate_server(ntp_server):
        return _report(backend, ntp_server if isinstance(ntp_server, str) else "",
                       timezone_name, ["NTP_SERVER_INVALID"], "仅接受单个主机名或 IP，不接受参数串")
    try:
        if _state_exists(backend):
            return _report(backend, ntp_server, timezone_name, ["TIME_STATE_ALREADY_EXISTS"],
                           "已有待恢复状态，拒绝覆盖")
        original = _validate_original(backend.snapshot())
        state = _new_state(original, node, ntp_server)
        _save_state(backend, state)
    except TimeError as exc:
        return _report(backend, ntp_server, timezone_name, [exc.code], "读取或保存原配置失败，未修改系统")
    except OSError:
        return _report(backend, ntp_server, timezone_name, ["TIME_STATE_WRITE_FAILED"],
                       "状态写入失败，未修改系统")

    try:
        backend.set_timezone(WINDOWS_TZ[timezone_name])
        backend.configure(ntp_server)
        backend.resync()
        current = _validate_original(backend.snapshot())
        expected = dict(original, timezone_id=WINDOWS_TZ[timezone_name], ntp_server=ntp_server,
                        ntp_type="NTP", service_start="auto", service_running=True)
        if not _matches(current, expected):
            raise TimeError("TIME_READBACK_MISMATCH")
        return _report(backend, ntp_server, timezone_name, [],
                       "时区与 NTP 配置已回读；真实 resync/status 命令成功" if not backend.dry_run else "模型 apply 完成",
                       ok=True, last_sync=_utc_now() if not backend.dry_run else None)
    except (TimeError, OSError) as exc:
        code = exc.code if isinstance(exc, TimeError) else "TIME_COMMAND_FAILED"
        errors = [code]
        try:
            backend.restore(original)
            current = _validate_original(backend.snapshot())
            if not _matches(current, original):
                raise TimeError("TIME_ROLLBACK_READBACK_MISMATCH")
            _clear_state(backend)
            note = "apply 失败，原时区/NTP/服务状态已回读恢复"
        except (TimeError, OSError) as rollback_exc:
            rollback_code = rollback_exc.code if isinstance(rollback_exc, TimeError) else "TIME_ROLLBACK_FAILED"
            errors.extend(["TIME_ROLLBACK_FAILED", rollback_code])
            note = "apply 失败且回滚未完整确认；保留状态供 restore 重试"
        return _report(backend, ntp_server, timezone_name, errors, note)


def has_active_state(backend: Any | None = None) -> bool:
    """只读判断是否存在可恢复快照；缺失或后端异常均按无活动状态处理。"""
    backend = backend or _default_backend()
    try:
        return _state_exists(backend)
    except (OSError, TimeError):
        return False


def apply_timezone_only(timezone_name: str, backend: Any | None = None, *,
                        windows_id: str | None = None) -> TimeReport:
    """独立同步只改时区；首个快照保留，后续 IP 变化绝不覆盖最早原值。

    target_ntp_server 为空表示本操作不改 NTP。restore 仍按既有快照恢复原时区、
    NTP 与服务状态；若已有 time_sync.apply 快照，则沿用其原始恢复点。
    """
    backend = backend or _default_backend()
    windows_id = windows_id or WINDOWS_TZ.get(timezone_name, "")
    server = ""
    if (not isinstance(timezone_name, str) or not timezone_name.strip()
            or not isinstance(windows_id, str) or not windows_id.strip()
            or any(ord(char) < 32 for char in timezone_name + windows_id)):
        return _report(backend, server, str(timezone_name), ["TIMEZONE_UNSUPPORTED"],
                       "独立时区同步目标无效")
    created = False
    try:
        before = _validate_original(backend.snapshot())
        server = before["ntp_server"]
        if _state_exists(backend):
            _read_active_state(backend)  # 损坏状态失败关闭，且不覆盖原恢复点。
        else:
            placeholder = Node("TIME-ZONE-ONLY", "", 0, "none", "", timezone_name)
            _save_state(backend, _new_state(before, placeholder, ""))
            created = True
    except TimeError as exc:
        return _report(backend, server, timezone_name, [exc.code], "读取或保存独立时区快照失败，未修改系统")
    except OSError:
        return _report(backend, server, timezone_name, ["TIME_STATE_WRITE_FAILED"],
                       "独立时区快照写入失败，未修改系统")

    try:
        backend.set_timezone(windows_id)
        current = _validate_original(backend.snapshot())
        if current["timezone_id"].casefold() != windows_id.casefold():
            raise TimeError("TIME_READBACK_MISMATCH")
        return _report(backend, server, timezone_name, [],
                       "独立时区同步已回读；恢复快照已保留" if not backend.dry_run else
                       "独立时区同步内存模型完成；恢复快照已保留", ok=True)
    except (TimeError, OSError) as exc:
        code = exc.code if isinstance(exc, TimeError) else "TIME_COMMAND_FAILED"
        errors = [code]
        try:
            # 多次同步共享最早恢复点，但单次失败只撤销本次改动到 before。
            backend.restore(before)
            current = _validate_original(backend.snapshot())
            if not _matches(current, before):
                raise TimeError("TIME_ROLLBACK_READBACK_MISMATCH")
            if created:
                _clear_state(backend)
            note = "独立时区同步失败，本次改动已回滚；既有恢复点未覆盖"
        except (TimeError, OSError) as rollback_exc:
            rollback_code = rollback_exc.code if isinstance(rollback_exc, TimeError) else "TIME_ROLLBACK_FAILED"
            errors.extend(["TIME_ROLLBACK_FAILED", rollback_code])
            note = "独立时区同步失败且回滚未完整确认；保留快照供 restore 重试"
        return _report(backend, server, timezone_name, errors, note)


def restore(backend: Any | None = None) -> TimeReport:
    backend = backend or _default_backend()
    try:
        state = _read_active_state(backend)
    except TimeError as exc:
        return _report(backend, "", "UNKNOWN", [exc.code], "没有可安全恢复的状态")
    original = state["original"]
    try:
        backend.restore(original)
        current = _validate_original(backend.snapshot())
        if not _matches(current, original):
            raise TimeError("TIME_RESTORE_READBACK_MISMATCH")
        _clear_state(backend)
        note = _with_raw_timezone("原时区、NTP 与服务状态已回读恢复", original["timezone_id"])
        return _report(backend, original["ntp_server"], _iana(original["timezone_id"]), [],
                       note, ok=True)
    except (TimeError, OSError) as exc:
        code = exc.code if isinstance(exc, TimeError) else "TIME_RESTORE_FAILED"
        note = _with_raw_timezone("恢复未完整确认，状态已保留供重试", original["timezone_id"])
        return _report(backend, original["ntp_server"], _iana(original["timezone_id"]),
                       [code], note)


def status(backend: Any | None = None) -> TimeReport:
    backend = backend or _default_backend()
    try:
        current = _validate_original(backend.snapshot())
        active = _state_exists(backend)
        note = "只读查询成功；" + ("存在待恢复 apply 状态" if active else "无本模块待恢复状态")
        if backend.dry_run:
            note += "；last_sync 不代表真实同步"
        note = _with_raw_timezone(note, current["timezone_id"])
        return _report(backend, current["ntp_server"], _iana(current["timezone_id"]), [],
                       note, ok=True, last_sync=getattr(backend, "last_sync", None))
    except TimeError as exc:
        return _report(backend, "", "UNKNOWN", [exc.code], "当前时间配置无法确认")
    except OSError:
        return _report(backend, "", "UNKNOWN", ["TIME_STATE_READ_FAILED"], "状态读取失败")


def _selftest() -> int:
    node = Node("DRY-RUN", "dry-run.invalid", 443, "ss", "US-NY", "America/New_York")
    backend = DryTimeBackend()
    original = copy.deepcopy(backend.current)
    report = apply(node, "time.nist.gov", backend)
    assert report.ok and report.dry_run and report.last_sync is None
    assert backend.current["timezone_id"] == "Eastern Standard Time"
    assert backend.current["service_running"] is True
    assert status(backend).ok and status(backend).last_sync is None
    print("[1/11] OK dry-run apply/status 模型通过，不生成真实同步时间")

    restored = restore(backend)
    assert restored.ok and backend.current == original and not backend.snapshot_data
    print("[2/11] OK restore 恢复原时区、NTP 与服务状态并清理内存状态")

    for bad_node in (Node("bad", "dry-run.invalid", 443, "ss", "US", "Mars/Olympus"),):
        assert apply(bad_node, "time.nist.gov", DryTimeBackend()).errors == ["TIMEZONE_UNSUPPORTED"]
    for server in ("", "host;calc", "two hosts", "https://time.example", "-bad.example"):
        assert apply(node, server, DryTimeBackend()).errors == ["NTP_SERVER_INVALID"]
    print("[3/11] OK 未映射时区、空/参数串/URL/非法主机名失败关闭")

    for step, expected in (("timezone", "TIMEZONE_SET_FAILED"),
                           ("configure", "NTP_CONFIG_FAILED"),
                           ("resync", "NTP_RESYNC_FAILED")):
        failing = DryTimeBackend()
        failing.fail_on = step
        before = copy.deepcopy(failing.current)
        failed = apply(node, "time.nist.gov", failing)
        assert expected in failed.errors and failing.current == before and not failing.snapshot_data
    print("[4/11] OK 三个修改阶段故障均回滚并清理状态")

    failing = DryTimeBackend()
    failing.fail_on = "resync"
    failing.fail_restore = True
    failed = apply(node, "time.nist.gov", failing)
    assert "TIME_ROLLBACK_FAILED" in failed.errors and failing.snapshot_data
    print("[5/11] OK 回滚失败保留恢复点，绝不清理状态")

    concurrent = apply(node, "pool.ntp.org", failing)
    assert concurrent.errors == ["TIME_STATE_ALREADY_EXISTS"]
    print("[6/11] OK 已有活动状态拒绝第二个 apply")

    no_state = restore(DryTimeBackend())
    assert no_state.errors == ["TIME_STATE_NOT_FOUND"]
    print("[7/11] OK 无状态/跨进程 dry-run restore 明确失败")

    corrupted = DryTimeBackend()
    corrupted.snapshot_data = {"schema_version": 1}
    assert restore(corrupted).errors == ["TIME_STATE_INVALID"]
    print("[8/11] OK 损坏状态结构失败关闭")

    assert _same_server("time.nist.gov,0x9", "time.nist.gov")
    assert _same_server("2606:4700:f1::1,0x9", "2606:4700:f1::1")
    assert _same_server("one.example,0x9 two.example,0x8", "one.example,0x9 two.example,0x8")
    assert not _same_server("one.example,0x9", "one.example,0x9 two.example,0x8")
    assert not _same_server("one.example,0x8", "one.example,0x9")
    assert not _same_server("other.example,0x9", "time.nist.gov")
    assert _iana("Eastern Standard Time") == "America/New_York"
    print("[9/11] OK Windows NTP 标志位回显、IPv6 与 IANA 时区映射")

    state_backend = DryTimeBackend()
    state = _new_state(state_backend.current, node, "time.nist.gov")
    _save_state(state_backend, state)
    assert _read_active_state(state_backend)["target_timezone"] == "America/New_York"
    serialized = json.dumps(state, ensure_ascii=False)
    assert all(word not in serialized for word in ("dry-run.invalid", "raw", "secret", "password"))
    print("[10/11] OK 状态仅含原公共配置/目标时区/NTP，不含节点地址或凭据")

    non_us = DryTimeBackend()
    non_us_status = status(non_us)
    assert non_us_status.timezone == "UNKNOWN"
    assert "Windows 时区原始 ID=China Standard Time" in non_us_status.note
    _save_state(non_us, _new_state(non_us.current, node, "time.nist.gov"))
    non_us.current["timezone_id"] = "Eastern Standard Time"
    non_us_restored = restore(non_us)
    assert non_us_restored.ok and "Windows 时区原始 ID=China Standard Time" in non_us_restored.note
    us_backend = DryTimeBackend()
    us_backend.current["timezone_id"] = "Eastern Standard Time"
    us_status = status(us_backend)
    assert us_status.timezone == "America/New_York" and "Windows 时区原始 ID" not in us_status.note
    _save_state(us_backend, _new_state(us_backend.current, node, "time.nist.gov"))
    us_restored = restore(us_backend)
    assert us_restored.ok and "Windows 时区原始 ID" not in us_restored.note
    print("[11/11] OK 非美区 status/restore 透出原始 Windows TZ ID，美国映射口径不变")
    print("=== time_sync 自测通过 11/11（纯内存；未调用 Windows 命令/真实 NTP/系统修改）===")
    return 0


if __name__ == "__main__":
    raise SystemExit(_selftest())
