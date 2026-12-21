"""一键应用 / 恢复 / 真实状态验证（Windows 原生 + 明确 dry-run）。

契约保持 DESIGN_V01 §3.1：apply(node) / restore() / status()。
真实系统改动仅在 Windows 且未设置 USENV_DRY_RUN=1 时尝试；其它平台自动 dry-run。
真实节点、Clash secret、原始配置凭据只在本机内存/原配置中流转，不打印、不写仓库。
"""

from __future__ import annotations

import copy
import ctypes
import ipaddress
import json
import os
import re
import socket
import ssl
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from . import dns as dns_core
from .nodes import ConfigSource, Node, discover_configs


# ---- 契约数据结构（附加 ok/note/steps，不改原字段名） ----------------------


@dataclass
class ApplyReport:
    node: Node
    ip: str
    geo: str
    timezone: str
    dns_leak: bool | None
    tun: bool | None
    ok: bool = False
    latency_ms: float | None = None
    dry_run: bool = False
    steps: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    note: str = ""
    exit_timezone: str = ""
    exit_purity: str = ""


@dataclass
class RestoreReport:
    ok: bool
    dry_run: bool = False
    steps: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    note: str = ""


@dataclass
class Status:
    ip: str
    geo: str
    timezone: str
    dns_leak: bool | None
    tun: bool | None
    ok: bool = False
    country_code: str = ""
    dns: str = "未检测"
    latency_ms: float | None = None
    dry_run: bool = False
    dns_core: dict[str, Any] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    note: str = ""
    exit_timezone: str = ""
    exit_purity: str = ""


class ApplyError(RuntimeError):
    pass


# IANA（Node.timezone / GeoIP timezone）→ Windows Set-TimeZone Id（保持主映射 1:1 供反向查找）。
WINDOWS_TZ = {
    "America/Los_Angeles": "Pacific Standard Time",
    "America/Phoenix": "US Mountain Standard Time",
    "America/Denver": "Mountain Standard Time",
    "America/Chicago": "Central Standard Time",
    "America/New_York": "Eastern Standard Time",
    "America/Indiana/Indianapolis": "US Eastern Standard Time",
}

_EXTRA_WINDOWS_TZ = {
    "America/Boise": "Mountain Standard Time",
    "America/Detroit": "Eastern Standard Time",
    "America/Kentucky/Louisville": "Eastern Standard Time",
    "America/Anchorage": "Alaskan Standard Time",
    "Pacific/Honolulu": "Hawaiian Standard Time",
    "America/Toronto": "Eastern Standard Time",
    "America/Vancouver": "Pacific Standard Time",
    "Asia/Tokyo": "Tokyo Standard Time",
    "Asia/Shanghai": "China Standard Time",
    "Asia/Hong_Kong": "China Standard Time",
    "Asia/Singapore": "Singapore Standard Time",
    "Europe/London": "GMT Standard Time",
}


def _iana_to_windows_tz(iana_tz: str) -> str | None:
    """将 IANA 时区转换为 Windows TimeZone Id；优先查表，Windows 上兜底用 .NET 转换。"""
    if not iana_tz:
        return None
    if iana_tz in WINDOWS_TZ:
        return WINDOWS_TZ[iana_tz]
    if iana_tz in _EXTRA_WINDOWS_TZ:
        return _EXTRA_WINDOWS_TZ[iana_tz]
    if os.name == "nt" and not _dry_forced():
        try:
            script = (
                "$id = ''; "
                f"if ([System.TimeZoneInfo]::TryConvertIanaIdToWindowsId({_ps_quote(iana_tz)}, [ref]$id)) {{ $id }}"
            )
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=8, check=False, creationflags=_NO_WINDOW,
            )
            win_id = proc.stdout.strip()
            if proc.returncode == 0 and win_id:
                return win_id
        except OSError:
            pass
    return None
KILL_GROUP = "UsEnv_v0.1_KillSwitch"
STATE_VERSION = 1
_DRY_BACKEND: "DryRunBackend | None" = None
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _dry_forced() -> bool:
    return os.environ.get("USENV_DRY_RUN", "").lower() in {"1", "true", "yes"}


def _dns_core_status() -> dict[str, Any]:
    """只读汇总 DNS 核心是否有待恢复快照，不冒充真实配置回读。"""
    if os.name == "nt" and not _dry_forced():
        base = Path(os.environ.get("USENV_STATE_DIR") or
                    (Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "UsEnv"))
        snapshot_exists = (base / "dns-state.json").is_file()
        backend_name = "windows"
        note = "仅依据 DNS 核心状态文件判断是否仍有待恢复状态；不代表 Windows 配置已回读验证"
    else:
        backend = dns_core._DRY_BACKEND
        snapshot_exists = bool(backend is not None and backend.snapshot_data)
        backend_name = "dry-run"
        note = "clean 仅表示内存中没有待恢复 DNS 核心快照，不是公网或 Windows 验收"
    return {
        "backend": backend_name,
        "state": "applied" if snapshot_exists else "clean",
        "apply_active": snapshot_exists,
        "restore_clean": not snapshot_exists,
        "snapshot_exists": snapshot_exists,
        "note": note,
    }


# GUI 会先导入 health、再导入 apply；真实 Windows 模式必须打开真实探测，
# 否则 health 的默认 dry-run 会让 best() 永远返回 None。Linux/显式 dry-run 不受影响。
if os.name == "nt" and not _dry_forced():
    try:
        from . import health as _health
        _health.LIVE = True
    except Exception:
        pass


def _ps_quote(value: Any) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def _atomic_text(path: Path, text: str) -> None:
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _contains_sensitive(value: Any, key: str = "") -> bool:
    """状态落盘前的递归保险：疑似凭据宁可拒绝应用，也不写入。"""
    if any(word in key.lower() for word in ("secret", "password", "token", "uuid", "raw")):
        return True
    if isinstance(value, dict):
        return any(_contains_sensitive(v, str(k)) for k, v in value.items())
    if isinstance(value, (list, tuple)):
        return any(_contains_sensitive(v, key) for v in value)
    if isinstance(value, str) and "://" in value:
        parsed = urllib.parse.urlsplit(value)
        return bool(parsed.username or parsed.password or parsed.query)
    return False


# ---- dry-run 后端：记录完整九步与故障回滚，不触系统、不编真实数据 -----------


class DryRunBackend:
    dry_run = True

    def __init__(self):
        self.current = {
            "timezone": "UTC", "culture": "zh-CN", "home_location": 32,
            "dns": {"mode": "automatic", "servers": ["192.0.2.1"]},
            "tun": False, "proxy": {"group": "DRY-RUN", "selected": "Original"},
            "kill_switch": False,
        }
        self.fail_on = ""
        self.snapshot_data: dict[str, Any] = {}
        self.events: list[str] = []

    def _step(self, name: str) -> None:
        self.events.append(name)
        if self.fail_on == name:
            raise ApplyError(f"dry-run 注入失败：{name}")

    def save_snapshot(self, snapshot: dict[str, Any]) -> None:
        self.snapshot_data = copy.deepcopy(snapshot)

    def snapshot(self) -> dict[str, Any]:
        return {**copy.deepcopy(self.current), "state_version": STATE_VERSION,
                "created_at": _utc_now(), "config_path": "DRY-RUN"}

    def switch_node(self, node: Node) -> None:
        self._step("switch_node")
        self.current["proxy"]["selected"] = node.name

    def set_tun(self, enabled: bool = True) -> None:
        self._step("set_tun")
        self.current["tun"] = enabled

    def set_dns(self) -> None:
        self._step("set_dns")
        self.current["dns"] = {"mode": "tun-dns-hijack", "servers": ["127.0.0.1"]}

    def set_region(self, node: Node, target_tz: str | None = None) -> None:
        self._step("set_region")
        iana_tz = target_tz or node.timezone
        if iana_tz not in WINDOWS_TZ:
            raise ApplyError(f"未映射的出口时区：{iana_tz}")
        self.current.update(timezone=iana_tz, culture="en-US", home_location=244)

    def flush_dns_cache(self) -> None:
        self._step("flush_dns_cache")

    def live_geo(self, node: Node) -> dict[str, str]:
        """仅给 dry-run 提供合成出口；真实路径不得调用该 fixture。"""
        self._step("live_geo")
        return {"ip": "DRY-RUN", "country_code": "US", "timezone": node.timezone,
                "geo": "DRY-RUN US（未查询）", "purity": "DRY-RUN"}

    def enable_kill_switch(self) -> None:
        self._step("enable_kill_switch")
        self.current["kill_switch"] = True

    def verify(self, node: Node, expected_tz: str | None = None) -> ApplyReport:
        self._step("verify")
        target_tz = expected_tz or node.timezone
        consistent = (self.current["proxy"]["selected"] == node.name and self.current["tun"]
                      and self.current["timezone"] == target_tz
                      and self.current["culture"] == "en-US"
                      and self.current["home_location"] == 244
                      and self.current["dns"]["mode"] == "tun-dns-hijack"
                      and self.current["kill_switch"])
        # 明确是演练占位，不是公网查询结果。
        return ApplyReport(node=node, ip="DRY-RUN（未查询）", geo="DRY-RUN US（未查询）",
                           timezone=self.current["timezone"], dns_leak=False,
                           tun=self.current["tun"], ok=consistent, latency_ms=None,
                           dry_run=True, note="dry-run：九步流程与状态断言，出口为合成 fixture，未查询真实 IP/DNS，未修改系统")

    def restore(self, snapshot: dict[str, Any]) -> list[str]:
        self.events.extend(["disable_kill_switch", "restore_region", "restore_dns_tun_proxy"])
        self.current = {key: copy.deepcopy(snapshot[key]) for key in
                        ("timezone", "culture", "home_location", "dns", "tun", "proxy", "kill_switch")}
        return []

    def clear_state(self) -> None:
        self.snapshot_data = {}


# ---- Clash 本地 API / 文件后端（secret 仅内存） ----------------------------


def _find_live_mihomo_pipe(configured_pipe: str = "") -> str:
    """在 Windows 上查找可用的 Clash/mihomo 命名管道。"""
    if os.name != "nt":
        return ""
    try:
        names = os.listdir(r"\\.\pipe\\")
    except OSError:
        return ""
    cleaned = str(configured_pipe or "").replace("/", "\\").rstrip("\\")
    basename = cleaned.split("\\")[-1] if cleaned else ""
    if basename and basename in names:
        return r"\\.\pipe\\" + basename
    candidates = [n for n in names if n.lower().startswith("verge-mihomo-")]
    if not candidates:
        return ""
    # 若配置的管道名带尾部哈希，优先匹配同哈希（如 sidecar-release-<hash> -> production-<hash>）。
    if basename and "-" in basename:
        tail = basename.rsplit("-", 1)[-1]
        if len(tail) >= 8:
            for name in candidates:
                if name.endswith(tail):
                    return r"\\.\pipe\\" + name
    for name in candidates:
        if "production" in name.lower():
            return r"\\.\pipe\\" + name
    return r"\\.\pipe\\" + candidates[0]


def _decode_chunked(data: bytes) -> bytes:
    out = bytearray()
    pos = 0
    while pos < len(data):
        line_end = data.find(b"\r\n", pos)
        if line_end == -1:
            break
        size_text = data[pos:line_end].split(b";", 1)[0].strip()
        try:
            size = int(size_text, 16)
        except ValueError:
            break
        pos = line_end + 2
        if size == 0:
            break
        out.extend(data[pos:pos + size])
        pos += size + 2
    return bytes(out)


def _pipe_http_request(pipe_path: str, method: str, path: str, body: bytes | None, secret: str) -> bytes:
    header_lines = [
        f"{method} {path} HTTP/1.1",
        "Host: localhost",
        "Connection: close",
    ]
    if secret:
        header_lines.append(f"Authorization: Bearer {secret}")
    if body is not None:
        header_lines.append("Content-Type: application/json")
        header_lines.append(f"Content-Length: {len(body)}")
    payload = ("\r\n".join(header_lines) + "\r\n\r\n").encode("ascii") + (body or b"")
    try:
        with open(pipe_path, "r+b", buffering=0) as pipe:
            pipe.write(payload)
            chunks: list[bytes] = []
            while True:
                buf = pipe.read(4096)
                if not buf:
                    break
                chunks.append(buf)
    except OSError as exc:
        raise ApplyError(f"Clash 管道 API 不可用（{type(exc).__name__}）") from exc
    raw = b"".join(chunks)
    if not raw:
        return b""
    head, sep, resp_body = raw.partition(b"\r\n\r\n")
    if not sep:
        return b""
    head_lines = head.decode("latin1", errors="replace").split("\r\n")
    if head_lines:
        parts = head_lines[0].split()
        if len(parts) >= 2 and parts[1].isdigit():
            status = int(parts[1])
            if status >= 400:
                raise ApplyError(f"Clash 管道 API 返回 HTTP {status}")
            if status == 204:
                return b""
    head_lower = head.decode("latin1", errors="replace").lower()
    if "transfer-encoding: chunked" in head_lower:
        return _decode_chunked(resp_body)
    return resp_body


class ClashController:
    def __init__(self, node: Node | None = None, config_path: Path | None = None):
        try:
            import yaml
        except ImportError as exc:
            raise ApplyError("真实应用需要 PyYAML 解析本机 Clash 配置") from exc
        self.yaml = yaml
        self.pipe_path = ""
        self.base = ""
        self.secret = ""
        sources = [ConfigSource(path=config_path, kind="saved")] if config_path else discover_configs()
        candidates: list[tuple[Path, dict]] = []
        for source in sources:
            try:
                data = yaml.safe_load(source.path.read_text(encoding="utf-8")) or {}
            except Exception:
                continue
            if not isinstance(data, dict):
                continue
            if node is None or self._contains_node(data, node.name):
                candidates.append((source.path, data))
        if not candidates:
            raise ApplyError("未找到包含该节点的本机 Clash 配置；请先运行节点发现或指认配置")

        selected: tuple[Path, dict] | None = None
        if len(candidates) > 1:
            # 优先选择当前真正可达（HTTP 端口或命名管道活跃）的配置，避免误绑旧 profile。
            for cand_path, cand_data in candidates:
                if self._bind_endpoint(cand_data, raise_on_error=False):
                    if self.try_request("GET", "/configs") is not None:
                        selected = (cand_path, cand_data)
                        break
            if selected is None:
                for cand_path, cand_data in candidates:
                    if isinstance(cand_data.get("tun"), dict) and cand_data["tun"].get("enable"):
                        selected = (cand_path, cand_data)
                        break
        if selected is None:
            selected = candidates[0]
        self.path, self.data = selected
        self._bind_endpoint(self.data, raise_on_error=True)
        if self.try_request("GET", "/configs") is None and os.name == "nt":
            # 旧状态保存的 config_path 可能指向已停用的 HTTP 端口，兜底尝试活跃的 Clash Verge 命名管道。
            saved_pipe, saved_base, saved_secret = self.pipe_path, self.base, self.secret
            found_live = False
            fallback_candidates: list[tuple[str, str]] = []
            for src in discover_configs():
                try:
                    d = yaml.safe_load(src.path.read_text(encoding="utf-8")) or {}
                except Exception:
                    continue
                if isinstance(d, dict) and str(d.get("external-controller-pipe") or "").strip():
                    p = _find_live_mihomo_pipe(str(d["external-controller-pipe"]))
                    if p:
                        fallback_candidates.append((p, str(d.get("secret") or "")))
            direct_pipe = _find_live_mihomo_pipe("")
            if direct_pipe:
                fallback_candidates.append((direct_pipe, saved_secret))
                fallback_candidates.append((direct_pipe, ""))
            seen_ep: set[tuple[str, str]] = set()
            for pipe_path, secret in fallback_candidates:
                if (pipe_path, secret) in seen_ep:
                    continue
                seen_ep.add((pipe_path, secret))
                self.pipe_path, self.base, self.secret = pipe_path, "", secret
                if self.try_request("GET", "/configs") is not None:
                    found_live = True
                    break
            if not found_live:
                self.pipe_path, self.base, self.secret = saved_pipe, saved_base, saved_secret

    def _bind_endpoint(self, data: dict, *, raise_on_error: bool = True) -> bool:
        self.pipe_path = ""
        self.base = ""
        self.secret = str(data.get("secret") or "")
        controller = str(data.get("external-controller") or "").strip()
        if controller:
            parsed = urllib.parse.urlsplit(controller if "://" in controller else "http://" + controller)
            host = parsed.hostname or "127.0.0.1"
            if host in {"0.0.0.0", "::"}:
                host = "127.0.0.1"
            if host not in {"127.0.0.1", "localhost", "::1"} or not parsed.port:
                if raise_on_error:
                    raise ApplyError("Clash external-controller 必须是带端口的回环地址")
                return False
            self.base = f"http://{host}:{parsed.port}"
            return True
        configured_pipe = str(data.get("external-controller-pipe") or "").strip()
        if configured_pipe:
            pipe_path = _find_live_mihomo_pipe(configured_pipe)
            if pipe_path:
                self.pipe_path = pipe_path
                return True
        if raise_on_error:
            raise ApplyError("Clash external-controller 必须是带端口的回环地址（且未检测到可用的命名管道）")
        return False

    @staticmethod
    def _contains_node(data: dict, name: str) -> bool:
        return any(isinstance(p, dict) and p.get("name") == name for p in data.get("proxies", []))

    def _request(self, method: str, path: str, payload: Any = None) -> dict:
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        if self.pipe_path:
            raw = _pipe_http_request(self.pipe_path, method, path, body, self.secret)
        else:
            request = urllib.request.Request(self.base + path, data=body, method=method)
            if self.secret:
                request.add_header("Authorization", f"Bearer {self.secret}")
            if body is not None:
                request.add_header("Content-Type", "application/json")
            try:
                with urllib.request.urlopen(request, timeout=4) as response:
                    raw = response.read()
            except (OSError, urllib.error.HTTPError) as exc:
                raise ApplyError(f"Clash 本地 API 不可用（{type(exc).__name__}）") from exc
        if not raw:
            return {}
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeError, json.JSONDecodeError) as exc:
            raise ApplyError("Clash 本地 API 返回非 JSON") from exc
        return data if isinstance(data, dict) else {}

    def try_request(self, method: str, path: str, payload: Any = None) -> dict | None:
        try:
            return self._request(method, path, payload)
        except ApplyError:
            return None

    def group_for(self, node_name: str) -> dict:
        for group in self.data.get("proxy-groups", []):
            if isinstance(group, dict) and node_name in (group.get("proxies") or []):
                return group
        raise ApplyError(f"节点不在任何 Clash proxy-group 中：{node_name}")

    def selected(self, group: str) -> str:
        data = self.try_request("GET", "/proxies/" + urllib.parse.quote(group, safe=""))
        if data and isinstance(data.get("now"), str):
            return data["now"]
        for item in self.data.get("proxy-groups", []):
            if isinstance(item, dict) and item.get("name") == group and item.get("proxies"):
                return str(item["proxies"][0])
        return ""

    def select(self, group: str, node_name: str) -> bool:
        path = "/proxies/" + urllib.parse.quote(group, safe="")
        result = self.try_request("PUT", path, {"name": node_name})
        if result is None:
            return False
        current = self.try_request("GET", path)
        return bool(current and current.get("now") == node_name)

    def patch(self, payload: dict) -> bool:
        result = self.try_request("PATCH", "/configs", payload)
        return result is not None


# ---- Windows 真后端 --------------------------------------------------------


def _matches_expected(actual: Any, expected: Any) -> bool:
    """回读允许核心补充默认字段，但快照中每个原始键值都必须严格一致。"""
    if isinstance(expected, dict):
        return isinstance(actual, dict) and all(
            key in actual and _matches_expected(actual[key], value)
            for key, value in expected.items()
        )
    return actual == expected


class WindowsBackend:
    dry_run = False

    def __init__(self, node: Node | None = None, config_path: Path | None = None):
        if os.name != "nt":
            raise ApplyError("真实系统后端仅支持 Windows；当前平台请使用 dry-run")
        try:
            if not ctypes.windll.shell32.IsUserAnAdmin():
                raise ApplyError("需要管理员权限：请用管理员终端重新运行")
        except AttributeError as exc:
            raise ApplyError("无法确认 Windows 管理员权限") from exc
        self.node = node
        self.controller = ClashController(node, config_path)
        try:
            from .subscription import ensure_core_running, subscription_config_path
            if self.controller.path.resolve() == subscription_config_path().resolve():
                ensure_core_running(self.controller.path)
        except Exception as exc:
            if not self.controller.try_request("GET", "/configs"):
                raise ApplyError(f"后台代理核心未就绪：{exc}") from exc
        self.state_path = self._default_state_path()
        self._restart_command = ""

    @staticmethod
    def _default_state_path() -> Path:
        base = Path(os.environ.get("USENV_STATE_DIR") or
                    (Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "UsEnv"))
        base.mkdir(parents=True, exist_ok=True)
        return base / "apply-state.json"

    def _ps(self, script: str, timeout: int = 45) -> str:
        wrapped = (
            "try { [Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false) } catch {}; "
            + script
        )
        command = ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                   "-Command", wrapped]
        proc = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout, check=False,
                              creationflags=_NO_WINDOW)
        if proc.returncode != 0:
            # 不打印节点、配置、secret 或命令行，只保留 PowerShell 自身错误摘要。
            detail = (proc.stderr or proc.stdout).strip()[:500] or f"exit={proc.returncode}"
            raise ApplyError("Windows 命令失败：" + detail)
        return proc.stdout.strip()

    def _ps_json(self, script: str) -> dict:
        raw = self._ps(script)
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ApplyError("Windows 状态输出无法解析") from exc
        if not isinstance(data, dict):
            raise ApplyError("Windows 状态输出不是对象")
        return data

    def save_snapshot(self, snapshot: dict[str, Any]) -> None:
        # snapshot 仅含时区、地区、DNS 地址、节点名等非 secret 状态；严禁加入 raw/secret。
        forbidden = {"raw", "secret", "password", "uuid", "restart_command"}
        if any(key in snapshot for key in forbidden) or _contains_sensitive(snapshot):
            raise ApplyError("状态文件拒绝保存敏感字段")
        _atomic_text(self.state_path, json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n")

    def clear_state(self) -> None:
        self.state_path.unlink(missing_ok=True)

    def snapshot(self) -> dict[str, Any]:
        script = r"""
$interfaces = @(Get-NetIPConfiguration | Where-Object { $_.IPv4DefaultGateway -ne $null -and $_.NetAdapter.Status -eq 'Up' } | ForEach-Object { $_.InterfaceAlias })
$dns = @(Get-DnsClientServerAddress -AddressFamily IPv4 | ForEach-Object { @{ interface=$_.InterfaceAlias; servers=@($_.ServerAddresses) } })
$core = Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^(verge-mihomo|mihomo|clash-meta|clash)(\.exe)?$' } | Select-Object -First 1 -ExpandProperty ExecutablePath
@{ timezone=(Get-TimeZone).Id; culture=(Get-Culture).Name; home_location=(Get-WinHomeLocation).GeoId; physical_interfaces=$interfaces; dns=$dns; core_program=$core } | ConvertTo-Json -Depth 5 -Compress
"""
        data = self._ps_json(script)
        group = self.controller.group_for(self.node.name) if self.node else None
        tun = self.controller.try_request("GET", "/configs") or {}
        file_tun = self.controller.data.get("tun") or {}
        data.update({
            "state_version": STATE_VERSION, "created_at": _utc_now(),
            "config_path": str(self.controller.path),
            "tun": bool((tun.get("tun") or file_tun).get("enable", False)),
            "dns_config": copy.deepcopy(self.controller.data.get("dns") or {}),
            "tun_dns_hijack": copy.deepcopy(file_tun.get("dns-hijack", [])),
            "proxy": {"group": group.get("name") if group else "",
                      "selected": self.controller.selected(group["name"]) if group else "",
                      "order": copy.deepcopy(group.get("proxies", [])) if group else []},
            "node_name": self.node.name if self.node else "",
            "target_timezone": self.node.timezone if self.node else "",
        })
        return data

    def _capture_restart(self) -> None:
        core = self.snapshot_data.get("core_program") if hasattr(self, "snapshot_data") else None
        core = core or getattr(self, "_core_program", "")
        # 绝不杀掉 clash-verge.exe 图形前端进程（会导致 WebView2/GPU 闪屏或黑屏）；只定位核心守护进程。
        if core and Path(core).name.lower() == "clash-verge.exe":
            core = ""
        if not core:
            core = self._ps("Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^(verge-mihomo|mihomo|clash-meta|clash)(\\.exe)?$' } | Select-Object -First 1 -ExpandProperty ExecutablePath")
        if not core:
            raise ApplyError("未找到运行中的 Clash/mihomo 核心进程（verge-mihomo/mihomo），无法安全重启")
        script = f"$p=Get-CimInstance Win32_Process | Where-Object {{ $_.ExecutablePath -eq {_ps_quote(core)} }} | Select-Object -First 1; if ($p) {{ $p.CommandLine }}"
        command = self._ps(script)
        if not command:
            raise ApplyError("无法读取 Clash 核心启动命令，拒绝盲目重启")
        self._restart_command = command  # 仅内存，可能含本机参数，绝不写状态/日志。
        self._core_program = core

    def _restart_core(self) -> None:
        if not self._restart_command:
            raise ApplyError("没有已捕获的核心启动命令")
        # 隐藏窗口启动：Win32_Process Create / 普通 Start-Process 会弹出 mihomo 控制台黑窗口。
        # WScript.Shell.Run 的第二参数 0 = 隐藏窗口，避免每次切换节点都弹窗骚扰用户。
        # 启动后按可执行路径回读进程确认真的起来，失败仍明确报错（不谎报成功）。
        script = f"""
$core={_ps_quote(self._core_program)}
$p=Get-CimInstance Win32_Process | Where-Object {{ $_.ExecutablePath -eq $core }}
$p | ForEach-Object {{ Stop-Process -Id $_.ProcessId -Force -ErrorAction Stop }}
Start-Sleep -Seconds 2
# WScript.Shell.Run 第二参数 0 = 隐藏窗口：mihomo 以后台启动，不再弹出控制台黑窗口。
# 直接吃捕获到的完整命令行，参数原样保留，不拼接任何用户输入。
$shell=New-Object -ComObject WScript.Shell
$rc=$shell.Run({_ps_quote(self._restart_command)}, 0, $false)
Start-Sleep -Milliseconds 800
$alive=Get-CimInstance Win32_Process | Where-Object {{ $_.ExecutablePath -eq $core }}
if (-not $alive) {{ throw "Clash core restart failed: no process after hidden launch (rc=$rc)" }}
"""
        self._ps(script)
        time.sleep(2)

    def _mutate_file_and_restart(self, mutator: Callable[[dict], None]) -> None:
        self._capture_restart()
        data = copy.deepcopy(self.controller.data)
        mutator(data)
        text = self.yaml_dump(data)
        _atomic_text(self.controller.path, text)
        self.controller.data = data
        self._restart_core()

    def yaml_dump(self, data: dict) -> str:
        return self.controller.yaml.safe_dump(data, allow_unicode=True, sort_keys=False)

    def switch_node(self, node: Node) -> None:
        group = self.controller.group_for(node.name)["name"]
        if self.controller.select(group, node.name):
            return
        def mutate(data: dict) -> None:
            for item in data.get("proxy-groups", []):
                if isinstance(item, dict) and item.get("name") == group:
                    proxies = list(item.get("proxies") or [])
                    item["proxies"] = [node.name] + [p for p in proxies if p != node.name]
        self._mutate_file_and_restart(mutate)
        if self.controller.selected(group) != node.name:
            raise ApplyError("修改配置并重启后仍未确认节点切换")

    def set_tun(self, enabled: bool = True) -> None:
        if self.controller.patch({"tun": {"enable": enabled}}):
            current = self.controller.try_request("GET", "/configs")
            if current and bool((current.get("tun") or {}).get("enable")) == enabled:
                return
        def mutate(data: dict) -> None:
            data.setdefault("tun", {})["enable"] = enabled
        self._mutate_file_and_restart(mutate)

    def set_dns(self) -> None:
        dns = {"enable": True, "listen": "127.0.0.1:53", "enhanced-mode": "fake-ip",
               "default-nameserver": ["1.1.1.1", "8.8.8.8"],
               "nameserver": ["https://1.1.1.1/dns-query", "https://8.8.8.8/dns-query"]}
        payload = {"dns": dns, "tun": {"enable": True, "dns-hijack": ["any:53"]}}
        if self.controller.patch(payload):
            current = self.controller.try_request("GET", "/configs")
            if current and (current.get("dns") or {}).get("enable"):
                return
        def mutate(data: dict) -> None:
            data["dns"] = copy.deepcopy(dns)
            data.setdefault("tun", {})["enable"] = True
            data["tun"]["dns-hijack"] = ["any:53"]
        self._mutate_file_and_restart(mutate)

    def set_region(self, node: Node, target_tz: str | None = None) -> None:
        if not target_tz:
            raise ApplyError("拒绝按节点名称设置地区：必须提供真实出口时区")
        iana_tz = target_tz
        windows_tz = _iana_to_windows_tz(iana_tz)
        if not windows_tz:
            raise ApplyError(f"未映射的出口时区：{iana_tz}")
        self._ps(f"Set-TimeZone -Id {_ps_quote(windows_tz)}; Set-Culture -Name 'en-US'; Set-WinHomeLocation -GeoId 244")
        self._region_values = (windows_tz, "en-US", 244)

    def flush_dns_cache(self) -> None:
        """严格清理系统 DNS 缓存；任何命令失败都交由外层回滚并保留错误。"""
        self._ps("Clear-DnsClientCache -ErrorAction Stop")

    def enable_kill_switch(self) -> None:
        core = self.snapshot_data.get("core_program")
        aliases = self.snapshot_data.get("physical_interfaces") or []
        if not core or not aliases:
            raise ApplyError("缺代理核心路径或物理出口列表，拒绝启用不完整断网保护")
        quoted_aliases = ",".join(_ps_quote(a) for a in aliases)
        script = f"""
$group={_ps_quote(KILL_GROUP)}
try {{
  Remove-NetFirewallRule -Group $group -ErrorAction SilentlyContinue
  New-NetFirewallRule -Group $group -DisplayName 'UsEnv allow proxy core' -Direction Outbound -Action Allow -Program {_ps_quote(core)} -Profile Any -ErrorAction Stop | Out-Null
  New-NetFirewallRule -Group $group -DisplayName 'UsEnv allow DHCP' -Direction Outbound -Action Allow -Protocol UDP -LocalPort 68 -RemotePort 67 -Profile Any -ErrorAction Stop | Out-Null
  foreach ($alias in @({quoted_aliases})) {{ New-NetFirewallRule -Group $group -DisplayName "UsEnv block physical $alias" -Direction Outbound -Action Block -InterfaceAlias $alias -Profile Any -ErrorAction Stop | Out-Null }}
}} catch {{ Remove-NetFirewallRule -Group $group -ErrorAction SilentlyContinue; throw }}
"""
        self._ps(script)

    def disable_kill_switch(self) -> None:
        group = _ps_quote(KILL_GROUP)
        self._ps(f"$rules=@(Get-NetFirewallRule -Group {group} -ErrorAction SilentlyContinue); if ($rules.Count -gt 0) {{ $rules | Remove-NetFirewallRule -ErrorAction Stop }}")
        remaining = self._ps(f"@(Get-NetFirewallRule -ErrorAction Stop | Where-Object {{ $_.Group -eq {group} }}).Count")
        if remaining.strip() != "0":
            raise ApplyError("Kill Switch 防火墙组回读仍存在或状态未知")

    def _restore_file(self, snapshot: dict[str, Any]) -> bool:
        expected_dns = snapshot.get("dns_config") or {}
        expected_hijack = snapshot.get("tun_dns_hijack") or []
        expected_tun = bool(snapshot.get("tun"))
        expected_order = (snapshot.get("proxy") or {}).get("order") or []
        group = (snapshot.get("proxy") or {}).get("group")
        current = self.controller.data
        needs = (current.get("dns") or {}) != expected_dns or (current.get("tun") or {}).get("dns-hijack", []) != expected_hijack
        needs = needs or bool((current.get("tun") or {}).get("enable")) != expected_tun
        if group:
            for item in current.get("proxy-groups", []):
                if isinstance(item, dict) and item.get("name") == group:
                    needs = needs or list(item.get("proxies") or []) != list(expected_order)
        if not needs:
            return False
        def mutate(data: dict) -> None:
            data["dns"] = copy.deepcopy(expected_dns)
            data.setdefault("tun", {})["enable"] = expected_tun
            data["tun"]["dns-hijack"] = copy.deepcopy(expected_hijack)
            if group:
                for item in data.get("proxy-groups", []):
                    if isinstance(item, dict) and item.get("name") == group:
                        item["proxies"] = copy.deepcopy(expected_order)
        self._mutate_file_and_restart(mutate)
        return True

    def restore(self, snapshot: dict[str, Any]) -> list[str]:
        self.snapshot_data = snapshot
        errors = []
        try:
            self.disable_kill_switch()
        except Exception as exc:
            errors.append(str(exc))
        try:
            expected_tz = _ps_quote(snapshot['timezone'])
            expected_culture = _ps_quote(snapshot['culture'])
            expected_home = int(snapshot['home_location'])
            self._ps(f"""
Set-TimeZone -Id {expected_tz}; Set-Culture -Name {expected_culture}; Set-WinHomeLocation -GeoId {expected_home}
$actualTz=(Get-TimeZone).Id; $actualCulture=(Get-Culture).Name; $actualHome=(Get-WinHomeLocation).GeoId
if ($actualTz -ne {expected_tz} -or $actualCulture -ne {expected_culture} -or $actualHome -ne {expected_home}) {{ throw "region restore readback mismatch" }}
""")
        except Exception as exc:
            errors.append(str(exc))
        try:
            self._restore_file(snapshot)
            runtime = self.controller.try_request("GET", "/configs")
            if runtime is None:
                raise ApplyError("Clash 运行时回读不可用，恢复状态 UNKNOWN")
            proxy = snapshot.get("proxy") or {}
            if proxy.get("group") and proxy.get("selected"):
                if self.controller.selected(proxy["group"]) != proxy["selected"]:
                    if not self.controller.select(proxy["group"], proxy["selected"]):
                        errors.append("Clash 原节点选择回读不一致")
            payload = {
                "dns": copy.deepcopy(snapshot.get("dns_config") or {}),
                "tun": {"enable": bool(snapshot.get("tun")),
                        "dns-hijack": copy.deepcopy(snapshot.get("tun_dns_hijack") or [])},
            }
            runtime_ok = (_matches_expected(runtime.get("dns"), payload["dns"])
                          and _matches_expected(runtime.get("tun"), payload["tun"]))
            if not runtime_ok:
                if not self.controller.patch(payload):
                    errors.append("Clash DNS/TUN 恢复请求失败")
                runtime = self.controller.try_request("GET", "/configs")
                runtime_ok = bool(runtime is not None
                                  and _matches_expected(runtime.get("dns"), payload["dns"])
                                  and _matches_expected(runtime.get("tun"), payload["tun"]))
            if not runtime_ok:
                errors.append("Clash DNS/TUN 回读与恢复快照不一致或 UNKNOWN")
        except Exception as exc:
            errors.append(str(exc))
        return errors

    def verify(self, node: Node, expected_tz: str | None = None) -> ApplyReport:
        current = collect_status(node=node, force_live=True)
        errors = list(current.errors)
        if current.country_code != "US":
            errors.append(f"出口国家未确认为 US（实际：{current.country_code or '未知'}）")
        target_tz = expected_tz or current.exit_timezone
        if not target_tz:
            errors.append("真实出口时区未知，拒绝回退节点名称时区")
        expected_win_tz = _iana_to_windows_tz(target_tz) if target_tz else None
        if not expected_win_tz:
            errors.append(f"真实出口时区无法映射（{target_tz or '未知'}）")
        if expected_win_tz != current.timezone and target_tz != current.timezone:
            errors.append(f"系统时区未与节点真实位置对齐（期望：{expected_win_tz or target_tz}，当前：{current.timezone}）")
        if current.dns_leak is not False:
            errors.append("DNS 泄漏检查未通过或未知")
        if current.tun is not True:
            errors.append("TUN 未确认为开启")
        if current.latency_ms is None:
            errors.append("节点延迟未测得")
        return ApplyReport(node=node, ip=current.ip, geo=current.geo, timezone=current.timezone,
                           dns_leak=current.dns_leak, tun=current.tun, ok=not errors,
                           latency_ms=current.latency_ms, errors=errors,
                           exit_timezone=current.exit_timezone, exit_purity=current.exit_purity,
                           note="真实验证：已按出口 IP 真实位置对齐时区；任何未知/不一致都会失败并触发回滚")


# ---- 九步编排与回滚 --------------------------------------------------------


def _isolation_state() -> dict[str, Any]:
    """读取既有 apply-state；隔离门禁只是其中一个字段，不新增状态文件。"""
    if os.name == "nt" and not _dry_forced():
        path = WindowsBackend._default_state_path()
        if not path.is_file():
            return {}
        value = json.loads(path.read_text(encoding="utf-8"))
    else:
        value = copy.deepcopy(_DRY_BACKEND.snapshot_data) if _DRY_BACKEND is not None else {}
    return value if isinstance(value, dict) else {}


def isolation_active() -> bool:
    """后台时区守护的唯一门禁：状态缺失、损坏或字段非 True 都失败关闭。"""
    try:
        return _isolation_state().get("isolation_active") is True
    except (OSError, ValueError, TypeError):
        return False


def clear_isolation_active() -> None:
    """退出时仅清门禁标志，保留原快照供下次启动后恢复，绝不删除恢复点。"""
    if os.name == "nt" and not _dry_forced():
        path = WindowsBackend._default_state_path()
        if not path.is_file():
            return
        state = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(state, dict):
            raise ApplyError("应用状态不是对象，无法安全清理隔离门禁")
        if state.get("isolation_active") is not False:
            state["isolation_active"] = False
            _atomic_text(path, json.dumps(state, ensure_ascii=False, indent=2) + "\n")
    elif _DRY_BACKEND is not None and _DRY_BACKEND.snapshot_data:
        _DRY_BACKEND.snapshot_data["isolation_active"] = False


def _apply_with_backend(node: Node, backend: Any) -> ApplyReport:
    snapshot = backend.snapshot()
    backend.snapshot_data = snapshot
    backend.save_snapshot(snapshot)
    completed = ["snapshot"]
    dns_core_applied = False

    def set_dns_with_core() -> None:
        """TUN DNS 先执行，DNS 核心后执行；核心部分失败由其自身事务回滚。"""
        nonlocal dns_core_applied
        backend.set_dns()
        dns_core.apply()
        dns_core_applied = True

    def flush_dns_cache_strict() -> None:
        flush = getattr(backend, "flush_dns_cache", None)
        if not callable(flush):
            raise ApplyError("后端缺少严格 DNS 缓存清理能力")
        flush()

    try:
        steps = [("switch_node", lambda: backend.switch_node(node)),
                 ("set_tun", lambda: backend.set_tun(True)),
                 ("set_dns", set_dns_with_core),
                 ("enable_kill_switch", backend.enable_kill_switch),
                 ("flush_dns_cache", flush_dns_cache_strict)]
        for name, action in steps:
            action()
            completed.append(name)

        # dry-run 明确使用合成 fixture；真实路径必须取得美国真实出口，不得回退节点名。
        live_geo = backend.live_geo(node) if backend.dry_run else _ip_geo()
        completed.append("live_geo")
        if str(live_geo.get("country_code") or "").upper() != "US":
            raise ApplyError(f"真实出口国家未确认为 US（{live_geo.get('country_code') or '未知'}）")
        real_tz = str(live_geo.get("timezone") or "").strip()
        if not real_tz:
            raise ApplyError("真实出口缺少时区，拒绝使用节点名称兜底")
        if not _iana_to_windows_tz(real_tz):
            raise ApplyError(f"真实出口时区无法映射：{real_tz}")
        backend.set_region(node, target_tz=real_tz)
        completed.append("set_region")
        report = backend.verify(node, expected_tz=real_tz)
        completed.append("verify")
        if not report.ok:
            raise ApplyError("验证未通过：" + "；".join(report.errors))
        # 只有 verify 成功才把既有 apply-state 标为可后台同步；写标志失败会进入回滚。
        snapshot["isolation_active"] = True
        backend.save_snapshot(snapshot)
        backend.snapshot_data = snapshot
        report.steps = completed
        report.dry_run = backend.dry_run
        return report
    except Exception as exc:
        rollback_errors: list[str] = []
        if dns_core_applied:
            try:
                dns_core.restore()
            except Exception as core_exc:
                rollback_errors.append(f"DNS 核心恢复失败：{core_exc}")
        try:
            restore_errors = backend.restore(snapshot)
            if restore_errors:
                rollback_errors.extend(str(item) for item in restore_errors)
        except Exception as restore_exc:
            rollback_errors.append(f"v0.1 状态恢复失败：{restore_exc}")
        finally:
            # 网络撤销无论前面是否失败都尝试清缓存；失败必须保留恢复点。
            try:
                flush_dns_cache_strict()
            except Exception as flush_exc:
                rollback_errors.append(f"回滚后 DNS 缓存清理失败：{flush_exc}")
        if not rollback_errors:
            try:
                backend.clear_state()
            except Exception as clear_exc:
                rollback_errors.append(f"恢复点清理失败：{clear_exc}")
        detail = str(exc)
        rollback_errors = list(dict.fromkeys(rollback_errors))
        if rollback_errors:
            detail += "；回滚未完全成功：" + "；".join(rollback_errors)
        else:
            detail += "；已执行回滚并清理 DNS 缓存"
        # 回滚不完整或清理状态失败时保留恢复点，供人工核对和再次 restore。
        raise ApplyError(detail) from exc


def _is_windows_admin() -> bool:
    if os.name != "nt":
        return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def apply(node: Node) -> ApplyReport:
    """按九步应用；非 Windows / USENV_DRY_RUN=1 自动安全演练。"""
    global _DRY_BACKEND
    if os.name == "nt" and not _dry_forced():
        if not _is_windows_admin():
            raise ApplyError("需要管理员权限：请右键以管理员身份运行 start-admin.bat")
        if _dns_core_status()["snapshot_exists"]:
            raise ApplyError("已有 DNS 防护状态，请先 restore，拒绝覆盖原始快照")
        if WindowsBackend._default_state_path().exists():
            raise ApplyError("已有应用状态，请先 restore，拒绝覆盖原始快照")
        backend = WindowsBackend(node)
    else:
        backend = DryRunBackend()
        _DRY_BACKEND = backend
    return _apply_with_backend(node, backend)


def apply_clean(node: Node) -> ApplyReport:
    """一键纯净应用：若本机已有残留防护/应用状态，先自动安全恢复再重新应用。"""
    if os.name == "nt" and not _dry_forced():
        if not _is_windows_admin():
            raise ApplyError("需要管理员权限：请右键以管理员身份运行 start-admin.bat")
        has_apply = WindowsBackend._default_state_path().exists()
        has_dns = _dns_core_status()["snapshot_exists"]
        if has_apply:
            restore()
        elif has_dns:
            dns_core.restore()
    return apply(node)


def _detect_local_http_proxy() -> str | None:
    """若 TUN 未开启且本机 Clash/mihomo 代理端口确实在监听，则返回 HTTP 代理地址。"""
    try:
        controller = ClashController()
        runtime = controller.try_request("GET", "/configs") or {}
        tun_enabled = bool((runtime.get("tun") or controller.data.get("tun") or {}).get("enable"))
        if tun_enabled:
            return None
        for key in ("mixed-port", "port"):
            raw = runtime.get(key)
            if raw is None:
                raw = controller.data.get(key)
            try:
                port = int(raw)
            except (TypeError, ValueError):
                continue
            if port <= 0:
                continue
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.3):
                    return f"http://127.0.0.1:{port}"
            except OSError:
                continue
    except Exception:
        return None
    return None


def measure_current_speed(timeout: float = 10.0) -> dict[str, Any]:
    """测当前代理出口的真实下载速度（Mbps）；dry-run 不发起真实网络请求。"""
    if os.name != "nt" or _dry_forced():
        return {
            "ok": True,
            "dry_run": True,
            "speed_mbps": None,
            "bytes": 0,
            "elapsed_s": 0.0,
            "note": "dry-run：未发起真实下载测速",
        }
    from .health import measure_download_speed

    proxy_url = _detect_local_http_proxy()
    res = measure_download_speed(timeout=timeout, proxy_url=proxy_url)
    if res.get("ok") and res.get("speed_mbps") is not None:
        mb = res["bytes"] / (1024 * 1024)
        note = f"当前节点下载速度：{res['speed_mbps']:.1f} Mbps（{mb:.2f} MB / {res['elapsed_s']:.2f}s）"
    else:
        note = f"下载测速失败：{res.get('error') or '无法连接测速服务器'}"
    return {**res, "dry_run": False, "note": note}


def switch_node_only(node: Node, *, measure_speed: bool = True) -> dict[str, Any]:
    """仅切换代理核心中的当前节点，不修改系统时区/DNS/防火墙。"""
    if os.name != "nt" or _dry_forced():
        return {
            "ok": True,
            "dry_run": True,
            "node": node.name,
            "group": "DRY-RUN",
            "speed_mbps": None,
            "note": f"dry-run：已模拟切换节点至 {node.name}，未修改系统",
        }
    controller = ClashController(node)
    try:
        from .subscription import ensure_core_running, subscription_config_path
        if controller.path.resolve() == subscription_config_path().resolve():
            ensure_core_running(controller.path)
    except Exception as exc:
        if not controller.try_request("GET", "/configs"):
            raise ApplyError(f"后台代理核心未就绪：{exc}") from exc
    group = controller.group_for(node.name)["name"]
    if not controller.select(group, node.name):
        WindowsBackend(node).switch_node(node)
    st: Status | None = None
    try:
        st = collect_status(node=node, force_live=True)
    except Exception:
        st = None
    speed_mbps: float | None = None
    if measure_speed:
        try:
            spd = measure_current_speed(timeout=8.0)
            if spd.get("ok") and spd.get("speed_mbps") is not None:
                speed_mbps = float(spd["speed_mbps"])
        except Exception:
            speed_mbps = None
    return {
        "ok": True,
        "dry_run": False,
        "node": node.name,
        "group": group,
        "ip": getattr(st, "ip", None),
        "geo": getattr(st, "geo", None),
        "timezone": getattr(st, "timezone", None),
        "tun": getattr(st, "tun", None),
        "dns_leak": getattr(st, "dns_leak", None),
        "exit_purity": getattr(st, "exit_purity", None),
        "speed_mbps": speed_mbps,
        "note": f"已切换节点至 {node.name}（代理组：{group}）",
    }


def _parse_abuser_score(raw: Any) -> float | None:
    if isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    if isinstance(raw, str):
        match = re.search(r"([0-9]+(?:\.[0-9]+)?)", raw)
        if match:
            try:
                return float(match.group(1))
            except ValueError:
                return None
    return None


def _score_exit_purity(info: dict[str, Any]) -> tuple[int, str]:
    """根据真实出口 IP 体检字段计算纯净度评分 (0-100) 与简短标签。"""
    score = 100
    cc = str(info.get("country_code") or "").upper()
    is_dc = info.get("is_datacenter")
    is_vpn = info.get("is_vpn")
    is_proxy = info.get("is_proxy")
    is_tor = info.get("is_tor")
    is_abuser = info.get("is_abuser")
    asn_type = str(info.get("asn_type") or "").lower()
    abuser = _parse_abuser_score(info.get("abuser_score"))

    if cc != "US":
        score -= 50
    if is_dc is True or asn_type == "hosting":
        score -= 25
    elif asn_type == "business":
        score -= 10
    if is_vpn is True:
        score -= 20
    if is_proxy is True:
        score -= 20
    if is_tor is True:
        score -= 30
    if is_abuser is True:
        score -= 15
    if abuser is not None:
        if abuser >= 0.1:
            score -= 20
        elif abuser >= 0.02:
            score -= 12
        elif abuser >= 0.005:
            score -= 6
        elif abuser >= 0.001:
            score -= 2

    score = max(0, min(100, score))

    if cc != "US":
        base = f"非美({cc or '?'})"
    elif is_dc is True or asn_type == "hosting":
        base = "机房"
    elif asn_type == "isp":
        base = "原生ISP"
    elif asn_type == "business":
        base = "商业网络"
    else:
        base = "常规"

    tags: list[str] = []
    if is_vpn is True:
        tags.append("VPN")
    if is_proxy is True:
        tags.append("代理")
    if is_tor is True:
        tags.append("Tor")
    if is_abuser is True:
        tags.append("滥用")
    label = f"{score}分 {base}"
    if tags:
        label += f"({'/'.join(tags)})"
    return score, label


def _probe_exit_purity(timeout: float = 6.0, proxy_url: str | None = None) -> dict[str, Any]:
    """查询当前代理出口的真实 IP 纯净度；优先 ipapi.is，失败兜底 ip-api.com。"""
    ctx = ssl.create_default_context()
    handlers: list[Any] = [urllib.request.HTTPSHandler(context=ctx)]
    if proxy_url:
        handlers.insert(0, urllib.request.ProxyHandler({"http": proxy_url, "https": proxy_url}))
    opener = urllib.request.build_opener(*handlers)

    def fetch_json(url: str) -> dict[str, Any]:
        req = urllib.request.Request(url, headers={"User-Agent": "us-env/0.1", "Accept": "application/json"})
        with opener.open(req, timeout=timeout) as resp:
            data = json.loads(resp.read(64 * 1024).decode("utf-8"))
        return data if isinstance(data, dict) else {}

    errors: list[str] = []
    # 主源：api.ipapi.is（含 datacenter/vpn/proxy/tor/abuser_score 等丰富风控字段）
    try:
        data = fetch_json("https://api.ipapi.is/")
        if data.get("error"):
            raise ApplyError(f"ipapi.is: {data.get('error')}")
        ip = str(data.get("ip") or "").strip()
        if not ip:
            raise ApplyError("ipapi.is 未返回 IP")
        ipaddress.ip_address(ip)
        loc = data.get("location") if isinstance(data.get("location"), dict) else {}
        asn = data.get("asn") if isinstance(data.get("asn"), dict) else {}
        company = data.get("company") if isinstance(data.get("company"), dict) else {}
        cc = str(loc.get("country_code") or "").upper()
        if not cc:
            raise ApplyError("ipapi.is 缺少国家信息")
        geo = ", ".join(
            str(x).strip() for x in (loc.get("city"), loc.get("state"), loc.get("country") or cc) if x
        )
        abuser_raw = company.get("abuser_score") if company.get("abuser_score") is not None else asn.get("abuser_score")
        info: dict[str, Any] = {
            "ip": ip,
            "country_code": cc,
            "geo": geo or "未知",
            "timezone": str(loc.get("timezone") or "").strip(),
            "isp": str(asn.get("org") or company.get("name") or "").strip(),
            "asn_type": str(asn.get("type") or "").strip().lower(),
            "is_datacenter": bool(data["is_datacenter"]) if isinstance(data.get("is_datacenter"), bool) else None,
            "is_vpn": bool(data["is_vpn"]) if isinstance(data.get("is_vpn"), bool) else None,
            "is_proxy": bool(data["is_proxy"]) if isinstance(data.get("is_proxy"), bool) else None,
            "is_tor": bool(data["is_tor"]) if isinstance(data.get("is_tor"), bool) else None,
            "is_abuser": bool(data["is_abuser"]) if isinstance(data.get("is_abuser"), bool) else None,
            "abuser_score": _parse_abuser_score(abuser_raw),
            "source": "ipapi.is",
        }
        score, label = _score_exit_purity(info)
        return {**info, "ok": True, "score": score, "label": label, "error": ""}
    except Exception as exc:
        errors.append(f"ipapi.is: {type(exc).__name__}")

    # 兜底：ip-api.com
    try:
        data = fetch_json(
            "http://ip-api.com/json/?fields=status,message,country,countryCode,city,regionName,timezone,isp,org,hosting,proxy,query"
        )
        mapped = _geo_from_ipapi_com(data)
        hosting = data.get("hosting") if isinstance(data.get("hosting"), bool) else None
        proxy = data.get("proxy") if isinstance(data.get("proxy"), bool) else None
        asn_type = "hosting" if hosting is True else ("isp" if hosting is False else "")
        info = {
            "ip": mapped["ip"],
            "country_code": mapped["country_code"],
            "geo": mapped["geo"],
            "timezone": mapped["timezone"],
            "isp": mapped["isp"],
            "asn_type": asn_type,
            "is_datacenter": hosting,
            "is_vpn": None,
            "is_proxy": proxy,
            "is_tor": None,
            "is_abuser": None,
            "abuser_score": None,
            "source": "ip-api.com",
        }
        score, label = _score_exit_purity(info)
        return {**info, "ok": True, "score": score, "label": label, "error": ""}
    except Exception as exc:
        errors.append(f"ip-api.com: {type(exc).__name__}")

    # 兜底 3：ipwho.is
    try:
        data = fetch_json("https://ipwho.is/")
        if data.get("success") is False:
            raise ApplyError(str(data.get("message") or "ipwho.is 返回失败"))
        ip = str(data.get("ip") or "").strip()
        if not ip:
            raise ApplyError("ipwho.is 未返回 IP")
        ipaddress.ip_address(ip)
        cc = str(data.get("country_code") or "").upper()
        geo = ", ".join(
            str(x).strip() for x in (data.get("city"), data.get("region"), data.get("country") or cc) if x
        )
        tz_obj = data.get("timezone") if isinstance(data.get("timezone"), dict) else {}
        conn = data.get("connection") if isinstance(data.get("connection"), dict) else {}
        info = {
            "ip": ip,
            "country_code": cc,
            "geo": geo or "未知",
            "timezone": str(tz_obj.get("id") or "").strip(),
            "isp": str(conn.get("isp") or conn.get("org") or "").strip(),
            "asn_type": "",
            "is_datacenter": None,
            "is_vpn": None,
            "is_proxy": None,
            "is_tor": None,
            "is_abuser": None,
            "abuser_score": None,
            "source": "ipwho.is",
        }
        score, label = _score_exit_purity(info)
        return {**info, "ok": True, "score": score, "label": label, "error": ""}
    except Exception as exc:
        errors.append(f"ipwho.is: {type(exc).__name__}")

    raise ApplyError("；".join(errors) or "出口纯净度查询失败")


def scan_nodes_purity(
    nodes: list[Node],
    *,
    progress: Callable[[int, int, dict[str, Any]], None] | None = None,
    timeout: float = 6.0,
    max_nodes: int = 0,
) -> list[dict[str, Any]]:
    """逐个切换节点探测真实出口 IP 纯净度，结束后自动恢复原节点。"""
    target = list(nodes[:max_nodes]) if max_nodes > 0 else list(nodes)
    if not target:
        return []
    if os.name != "nt" or _dry_forced():
        results: list[dict[str, Any]] = []
        for idx, node in enumerate(target):
            item: dict[str, Any] = {
                "name": node.name,
                "ok": True,
                "dry_run": True,
                "score": 0,
                "label": "dry-run（未探测）",
                "ip": "",
                "country_code": "",
                "geo": "",
                "isp": "",
                "abuser_score": None,
                "error": "",
            }
            results.append(item)
            if progress is not None:
                progress(idx + 1, len(target), item)
        return results

    controller: ClashController | None = None
    try:
        active = ClashController()
        if active.try_request("GET", "/configs") is not None:
            active_names = {
                str(p.get("name")) for p in (active.data.get("proxies") or []) if isinstance(p, dict) and p.get("name")
            }
            if any(n.name in active_names for n in target):
                controller = active
                matched = [n for n in target if n.name in active_names]
                if matched:
                    target = matched
    except Exception:
        controller = None
    if controller is None:
        controller = ClashController(target[0])
    try:
        from .subscription import ensure_core_running, subscription_config_path
        if controller.path.resolve() == subscription_config_path().resolve():
            ensure_core_running(controller.path)
    except Exception as exc:
        if not controller.try_request("GET", "/configs"):
            raise ApplyError(f"后台代理核心未就绪：{exc}") from exc

    proxy_url = _detect_local_http_proxy()
    saved_groups: dict[str, str] = {}
    results = []
    try:
        for idx, node in enumerate(target):
            try:
                group = controller.group_for(node.name)["name"]
            except Exception as exc:
                item = {
                    "name": node.name,
                    "ok": False,
                    "dry_run": False,
                    "score": -1,
                    "label": "未在代理组",
                    "ip": "",
                    "country_code": "",
                    "geo": "",
                    "isp": "",
                    "abuser_score": None,
                    "error": str(exc),
                }
                results.append(item)
                if progress is not None:
                    progress(idx + 1, len(target), item)
                continue

            if group not in saved_groups:
                saved_groups[group] = controller.selected(group)

            if not controller.select(group, node.name):
                item = {
                    "name": node.name,
                    "ok": False,
                    "dry_run": False,
                    "score": -1,
                    "label": "切换失败",
                    "ip": "",
                    "country_code": "",
                    "geo": "",
                    "isp": "",
                    "abuser_score": None,
                    "error": "Clash API 切换未生效",
                }
            else:
                time.sleep(0.25)
                try:
                    info = _probe_exit_purity(timeout=timeout, proxy_url=proxy_url)
                    item = {"name": node.name, "dry_run": False, **info}
                except Exception as exc:
                    item = {
                        "name": node.name,
                        "ok": False,
                        "dry_run": False,
                        "score": -1,
                        "label": "检测失败",
                        "ip": "",
                        "country_code": "",
                        "geo": "",
                        "isp": "",
                        "abuser_score": None,
                        "error": str(exc),
                    }
            results.append(item)
            if progress is not None:
                progress(idx + 1, len(target), item)
    finally:
        for group, orig in saved_groups.items():
            if orig:
                try:
                    controller.select(group, orig)
                except Exception:
                    pass

    results.sort(key=lambda r: (-int(r.get("score", -1)), not bool(r.get("ok"))))
    return results


def sync_timezone_to_exit() -> dict[str, Any]:
    """同步真实出口时区；修改前复用 time_sync 快照，restore 可覆盖独立改动。"""
    dry_run = os.name != "nt" or _dry_forced()
    if dry_run:
        geo_info = {"ip": "DRY-RUN", "geo": "DRY-RUN", "country_code": "US",
                    "timezone": "America/New_York", "purity": "DRY-RUN"}
    else:
        if not _is_windows_admin():
            raise ApplyError("同步系统时区需要管理员权限，请以管理员身份运行 start-admin.bat")
        geo_info = _ip_geo()
    exit_tz = str(geo_info.get("timezone") or "").strip()
    if not exit_tz:
        raise ApplyError(f"未能从出口 IP（{geo_info.get('ip')} / {geo_info.get('geo')}）获取真实时区")
    win_tz = _iana_to_windows_tz(exit_tz)
    if not win_tz:
        raise ApplyError(f"出口位置时区 {exit_tz} 暂未映射到 Windows 时区")
    country = str(geo_info.get("country_code") or "").upper()

    # 快照和时区回读由 time_sync 统一负责；重复 IP 变化不会覆盖最早恢复点。
    from . import time_sync
    report = time_sync.apply_timezone_only(exit_tz, windows_id=win_tz)
    if not report.ok:
        raise ApplyError("独立时区同步失败：" + "；".join(report.errors))
    if not dry_run and country == "US":
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command",
             "Set-Culture -Name 'en-US'; Set-WinHomeLocation -GeoId 244"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=20, check=False, creationflags=_NO_WINDOW,
        )
        if proc.returncode != 0:
            raise ApplyError("时区已修改且恢复快照已保留，但文化/地区设置失败：" +
                             (proc.stderr or proc.stdout).strip()[:300])
    return {
        "ok": True, "dry_run": dry_run,
        "ip": geo_info.get("ip", ""), "geo": geo_info.get("geo", ""),
        "country_code": country, "exit_timezone": exit_tz, "windows_timezone": win_tz,
        "exit_purity": geo_info.get("purity", ""),
        "note": ("dry-run：已保存内存快照并更新内存时区，未修改真实系统"
                 if dry_run else
                 f"已将电脑时区同步至节点真实位置并保留恢复快照：{geo_info.get('geo', '')} ({exit_tz} -> {win_tz})"),
    }


def restore() -> RestoreReport:
    from . import time_sync

    real = os.name == "nt" and not _dry_forced()
    time_active = time_sync.has_active_state()
    backend: Any | None = None
    snapshot: dict[str, Any] = {}
    if real:
        has_apply = WindowsBackend._default_state_path().exists()
        if has_apply:
            path = WindowsBackend._default_state_path()
            try:
                snapshot = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise ApplyError("应用状态损坏，拒绝盲目恢复") from exc
            backend = WindowsBackend(config_path=Path(snapshot["config_path"]))
    else:
        has_apply = _DRY_BACKEND is not None and bool(_DRY_BACKEND.snapshot_data)
        if has_apply:
            backend = _DRY_BACKEND
            snapshot = backend.snapshot_data
    if not has_apply and not time_active:
        if real:
            raise ApplyError("没有可恢复的应用状态")
        raise ApplyError("当前进程没有 dry-run 应用/时区状态；真实跨进程恢复请在 Windows 上执行")

    steps: list[str] = []
    errors: list[str] = []
    if time_active:
        # 独立同步发生在 apply 之后，先尝试撤到中间点；失败不阻断其它安全网络撤销。
        try:
            time_report = time_sync.restore()
            if time_report.ok:
                steps.append("restore_time")
            else:
                errors.extend(f"独立时区恢复失败：{item}" for item in time_report.errors)
        except Exception as exc:
            errors.append(f"独立时区恢复失败：{exc}")
    if not has_apply:
        if errors:
            raise ApplyError("恢复未完全成功，保留快照供重试：" + "；".join(dict.fromkeys(errors)))
        return RestoreReport(ok=True, dry_run=time_report.dry_run, steps=steps,
                             note="独立时区同步已按 time_sync 快照恢复")

    try:
        if _dns_core_status()["snapshot_exists"]:
            dns_core.restore()
            steps.append("restore_dns_core")
        else:
            steps.append("skip_dns_core_no_snapshot")
    except Exception as exc:
        errors.append(f"DNS 核心恢复失败：{exc}")
    # 核心已经干净时视为幂等完成；随后恢复 v0.1 DNS/TUN/节点。
    try:
        backend_errors = backend.restore(snapshot)
        if backend_errors:
            errors.extend(str(item) for item in backend_errors)
        else:
            steps.extend(["disable_kill_switch", "restore_region", "restore_dns_tun_proxy"])
    except Exception as exc:
        errors.append(f"v0.1 状态恢复失败：{exc}")
    try:
        flush = getattr(backend, "flush_dns_cache", None)
        if not callable(flush):
            raise ApplyError("后端缺少严格 DNS 缓存清理能力")
        flush()
        steps.append("flush_dns_cache")
    except Exception as exc:
        errors.append(f"恢复后 DNS 缓存清理失败：{exc}")
    if not errors:
        try:
            backend.clear_state()
        except Exception as exc:
            errors.append(f"恢复点清理失败：{exc}")
    errors = list(dict.fromkeys(errors))
    if errors:
        raise ApplyError("恢复未完全成功，保留快照供重试：" + "；".join(errors))
    time_note = "独立时区与 " if "restore_time" in steps else ""
    note = f"已先恢复{time_note}DNS 核心，再按记录原值恢复 v0.1 并清理 DNS 缓存" if not backend.dry_run else \
           f"dry-run：{time_note}DNS 核心先撤，随后验证 v0.1 原值恢复并清理缓存，未修改系统"
    return RestoreReport(ok=True, dry_run=backend.dry_run, steps=steps, note=note)


# ---- 真实状态查询（失败为 None/未知，不编数字） ----------------------------


def _http_json(url: str, timeout: float = 5) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": "us-env/0.1", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read(64 * 1024).decode("utf-8"))
        return data if isinstance(data, dict) else {}
    except urllib.error.HTTPError as exc:
        # 带上状态码：GeoIP 服务对共享出口 IP 常见 429 限流，裸 HTTPError 让人无从判断。
        raise ApplyError(f"状态查询失败（HTTP {exc.code}）") from exc
    except Exception as exc:
        raise ApplyError(f"状态查询失败（{type(exc).__name__}）") from exc


def _purity_tag(*, hosting: Any = None, proxy: Any = None, isp: str = "", org: str = "") -> str:
    isp_text = (isp or org or "").strip()
    if proxy is True:
        return f"代理/VPN节点 ({isp_text})" if isp_text else "代理/VPN节点"
    if hosting is True:
        return f"机房/数据中心 ({isp_text})" if isp_text else "机房/数据中心"
    if hosting is False and proxy is False:
        return f"较纯净/ISP ({isp_text})" if isp_text else "较纯净/ISP"
    return isp_text or "未标明"


def _geo_from_ipapi_com(data: dict) -> dict:
    """ip-api.com 字段映射（独立纯函数，供离线自测；免费层仅 HTTP，作最后兜底）。"""
    if str(data.get("status") or "") != "success":
        raise ApplyError(f"ip-api 返回非 success（{data.get('message') or '无说明'}）")
    address = str(data.get("query") or "")
    try:
        ipaddress.ip_address(address)
    except ValueError as exc:
        raise ApplyError("ip-api 返回非法 IP") from exc
    country = str(data.get("countryCode") or "").upper()
    geo = ", ".join(x for x in [str(data.get("city") or ""), str(data.get("regionName") or ""),
                               str(data.get("country") or country)] if x)
    tz = str(data.get("timezone") or "").strip()
    isp = str(data.get("isp") or "").strip()
    org = str(data.get("org") or "").strip()
    hosting = data.get("hosting") if isinstance(data.get("hosting"), bool) else None
    proxy = data.get("proxy") if isinstance(data.get("proxy"), bool) else None
    return {
        "ip": address, "country_code": country, "geo": geo or "未知",
        "timezone": tz, "isp": isp or org,
        "purity": _purity_tag(hosting=hosting, proxy=proxy, isp=isp, org=org),
    }


def _ip_geo(ip: str = "") -> dict:
    # 顺序：ipinfo.io / ipapi.co（HTTPS）→ ip-api.com（HTTP）兜底。
    # 实测共享出口 IP 下前两家极易双 429 限流；ip-api 免费层仅 HTTP，
    # 查询对象是公开 IP 归属（无敏感数据），仅作前两家全部失败时的最后手段。
    errors = []
    urls = [f"https://ipinfo.io/{ip}/json"] if ip else ["https://ipinfo.io/json"]
    urls.append(f"https://ipapi.co/{ip}/json/" if ip else "https://ipapi.co/json/")
    for url in urls:
        try:
            data = _http_json(url)
            address = str(data.get("ip") or ip or "")
            ipaddress.ip_address(address)
            country = str(data.get("country") or data.get("country_code") or "").upper()
            if len(country) != 2:
                country = "US" if "united states" in str(data.get("country_name", "")).lower() else ""
            geo = ", ".join(x for x in [str(data.get("city") or ""), str(data.get("region") or ""),
                                       str(data.get("country_name") or country)] if x)
            tz = str(data.get("timezone") or "").strip()
            org = str(data.get("org") or "").strip()
            return {
                "ip": address, "country_code": country, "geo": geo or "未知",
                "timezone": tz, "isp": org,
                "purity": _purity_tag(org=org),
            }
        except Exception as exc:
            errors.append(str(exc))
    fallback = f"http://ip-api.com/json/{urllib.parse.quote(ip, safe='')}" if ip else "http://ip-api.com/json/"
    fallback += "?fields=status,message,country,countryCode,city,regionName,timezone,isp,org,hosting,proxy,query"
    try:
        return _geo_from_ipapi_com(_http_json(fallback))
    except Exception as exc:
        errors.append(str(exc))
    raise ApplyError("；".join(errors) or "出口 IP 查询失败")


def _system_timezone() -> str:
    if os.name == "nt":
        try:
            proc = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-TimeZone).Id"],
                                  capture_output=True, text=True, encoding="utf-8", errors="replace",
                                  timeout=10, creationflags=_NO_WINDOW)
            if proc.returncode == 0 and proc.stdout.strip():
                return proc.stdout.strip()
        except OSError:
            pass
    for path in (Path("/etc/timezone"),):
        try:
            value = path.read_text(encoding="utf-8").strip()
            if value:
                return value
        except OSError:
            pass
    return datetime.now().astimezone().tzname() or "未知"


def _tun_status() -> bool | None:
    if os.name == "nt":
        try:
            proc = subprocess.run(["powershell", "-NoProfile", "-Command",
                                   "@(Get-NetAdapter | Where-Object { $_.Status -eq 'Up' -and $_.InterfaceDescription -match 'TUN|TAP|Mihomo|Clash|Wintun' }).Count"],
                                  capture_output=True, text=True, encoding="utf-8", errors="replace",
                                  timeout=10, creationflags=_NO_WINDOW)
            if proc.returncode == 0:
                return int(proc.stdout.strip() or "0") > 0
        except (OSError, ValueError):
            return None
    sys_net = Path("/sys/class/net")
    if sys_net.exists():
        names = [p.name.lower() for p in sys_net.iterdir()]
        if any(name.startswith(("tun", "utun", "mihomo", "clash")) for name in names):
            return True
        return False
    return None


def _dns_leak(exit_country: str) -> tuple[bool | None, str]:
    """EDNS 单次探针；拿不到解析器国家就返回未知，不武断称无泄漏。"""
    try:
        data = _http_json("https://edns.ip-api.com/json/")
        dns = data.get("dns") if isinstance(data.get("dns"), dict) else data
        resolver = str(dns.get("ip") or dns.get("resolver") or "")
        ipaddress.ip_address(resolver)
        country = str(dns.get("country") or dns.get("country_code") or "").upper()
        if len(country) != 2:
            resolver_geo = _ip_geo(resolver)
            country = resolver_geo["country_code"]
        if not exit_country or len(country) != 2:
            return None, f"DNS 解析器 {resolver}，国家未知"
        return country != exit_country, f"DNS 解析器国家 {country}（单次 EDNS 探针）"
    except Exception as exc:
        return None, f"DNS 泄漏检查未知：{exc}"


def collect_status(node: Node | None = None, force_live: bool = False) -> Status:
    if _dry_forced() and not force_live:
        return Status(ip="DRY-RUN（未查询）", geo="DRY-RUN（未查询）", timezone=_system_timezone(),
                      dns_leak=None, tun=None, ok=False, dry_run=True,
                      dns_core=_dns_core_status(),
                      note="dry-run：未进行公网 IP/DNS 查询")
    errors = []
    exit_tz = ""
    exit_purity = ""
    try:
        ip_data = _ip_geo()
        ip, geo, country = ip_data["ip"], ip_data["geo"], ip_data["country_code"]
        exit_tz = str(ip_data.get("timezone") or "")
        exit_purity = str(ip_data.get("purity") or "")
    except Exception as exc:
        ip, geo, country = "", "查询失败", ""
        errors.append(str(exc))
    dns_leak, dns_note = _dns_leak(country)
    latency = None
    if node is not None:
        try:
            from .health import probe
            measured = probe(node)
            if measured.ok:
                latency = measured.latency_ms
            else:
                errors.append("节点健康检测不可用")
        except Exception as exc:
            errors.append(f"节点延迟检测失败：{exc}")
    return Status(ip=ip, geo=geo, timezone=_system_timezone(), dns_leak=dns_leak,
                  tun=_tun_status(), ok=bool(ip) and not errors, country_code=country,
                  dns=dns_note, latency_ms=latency, dns_core=_dns_core_status(), errors=errors,
                  exit_timezone=exit_tz, exit_purity=exit_purity,
                  note="真实只读查询；未知字段不以成功填充")


def status() -> Status:
    return collect_status()


# ---- 无系统改动自测 --------------------------------------------------------


def _selftest() -> int:
    """自测永远使用内存 dry-run；不能依赖调用者提前设置环境变量。"""
    previous = os.environ.get("USENV_DRY_RUN")
    os.environ["USENV_DRY_RUN"] = "1"
    try:
        return _selftest_body()
    finally:
        if previous is None:
            os.environ.pop("USENV_DRY_RUN", None)
        else:
            os.environ["USENV_DRY_RUN"] = previous


def _selftest_body() -> int:
    global _DRY_BACKEND
    node = Node("DRY-RUN-US-CA", "dry-run.invalid", 443, "ss", "US-CA", "America/Los_Angeles")
    backend = DryRunBackend()
    _DRY_BACKEND = backend
    original = copy.deepcopy(backend.current)
    report = _apply_with_backend(node, backend)
    assert report.ok and report.dry_run and len(report.steps) == 9
    assert report.steps == ["snapshot", "switch_node", "set_tun", "set_dns",
                            "enable_kill_switch", "flush_dns_cache", "live_geo",
                            "set_region", "verify"]
    assert backend.current["kill_switch"] and backend.current["tun"]
    assert report.ip.startswith("DRY-RUN") and report.latency_ms is None
    core_backend = dns_core._DRY_BACKEND
    assert core_backend is not None and core_backend.snapshot_data
    assert len(core_backend.current["firewall"]) == 4
    assert backend.events == ["switch_node", "set_tun", "set_dns", "enable_kill_switch",
                              "flush_dns_cache", "live_geo", "set_region", "verify"]
    print("[1/9] OK 九步 dry-run：防泄漏/清缓存先于真实地区，未编真实 IP")

    sequence: list[str] = []
    real_core_restore = dns_core.restore
    real_backend_restore = backend.restore

    def tracked_core_restore():
        sequence.append("dns_core")
        return real_core_restore()

    def tracked_backend_restore(snapshot):
        sequence.append("v0.1")
        return real_backend_restore(snapshot)

    dns_core.restore = tracked_core_restore
    backend.restore = tracked_backend_restore
    try:
        restored = restore()
    finally:
        dns_core.restore = real_core_restore
        backend.restore = real_backend_restore
    assert restored.ok and restored.dry_run and backend.current == original
    assert sequence == ["dns_core", "v0.1"], sequence
    assert restored.steps[0] == "restore_dns_core"
    assert restored.steps[-1] == "flush_dns_cache"
    assert backend.events[-4:] == ["disable_kill_switch", "restore_region",
                                   "restore_dns_tun_proxy", "flush_dns_cache"]
    assert not core_backend.snapshot_data
    print("[2/9] OK dry-run restore：DNS 核心先撤，v0.1 随后完整恢复原值")

    failing = DryRunBackend()
    failing.fail_on = "enable_kill_switch"
    before = copy.deepcopy(failing.current)
    try:
        _apply_with_backend(node, failing)
    except ApplyError as exc:
        assert "已执行回滚" in str(exc)
    else:
        raise AssertionError("故障注入必须失败")
    assert failing.current == before, (failing.current, before)
    assert dns_core._DRY_BACKEND is not None and not dns_core._DRY_BACKEND.snapshot_data
    print("[3/9] OK 第 4 步之后失败：DNS 核心与 v0.1 已改项均完整回滚")

    bad = Node("bad-timezone", "dry-run.invalid", 443, "ss", "US", "Mars/Olympus")
    try:
        _apply_with_backend(bad, DryRunBackend())
    except ApplyError:
        pass
    else:
        raise AssertionError("未知时区必须失败")
    print("[4/9] OK 未映射时区明确失败，不硬改系统")
    assert all(value not in json.dumps(report_to_dict(report), ensure_ascii=False)
               for value in (node.server, "password", "secret", "raw"))
    print("[5/9] OK 报告序列化不含节点地址/raw/secret/password")

    # 6) DNS 核心自身失败：其核心事务先回滚，外层还必须回滚已执行的 v0.1 TUN DNS。
    real_dns_apply = dns_core.apply

    def failing_dns_apply():
        injected = dns_core.DryRunBackend()
        injected.fail_on = "install_firewall"
        dns_core._DRY_BACKEND = injected
        return dns_core._apply_with_backend(injected)

    core_failing = DryRunBackend()
    core_before = copy.deepcopy(core_failing.current)
    dns_core.apply = failing_dns_apply
    try:
        try:
            _apply_with_backend(node, core_failing)
        except ApplyError as exc:
            assert "已执行回滚" in str(exc)
        else:
            raise AssertionError("DNS 核心故障必须使第 4 步失败")
    finally:
        dns_core.apply = real_dns_apply
    assert core_failing.current == core_before, (core_failing.current, core_before)
    assert dns_core._DRY_BACKEND is not None and not dns_core._DRY_BACKEND.snapshot_data
    print("[6/9] OK 第 4 步 DNS 核心失败：核心与 v0.1 TUN DNS 均回滚，无半成品")

    # 7) status 只增加核心子状态，不替代原出口/TUN/时区/延迟字段。
    status_backend = DryRunBackend()
    _DRY_BACKEND = status_backend
    status_report = _apply_with_backend(node, status_backend)
    assert status_report.ok
    active = status()
    assert active.dns_core["backend"] == "dry-run"
    assert active.dns_core["apply_active"] is True
    assert active.dns_core["snapshot_exists"] is True
    assert active.dns_core["restore_clean"] is False
    assert active.dns_leak is None and active.tun is None and active.latency_ms is None
    assert report_to_dict(active)["dns_core"]["state"] == "applied"
    assert restore().ok
    clean = status()
    assert clean.dns_core["state"] == "clean"
    assert clean.dns_core["apply_active"] is False
    assert clean.dns_core["snapshot_exists"] is False
    assert clean.dns_core["restore_clean"] is True
    print("[7/9] OK status 含 DNS 核心快照/应用/恢复清洁段，原验证字段保持未知")

    mapped = _geo_from_ipapi_com({"status": "success", "country": "Japan",
                                  "countryCode": "jp", "city": "Tokyo",
                                  "regionName": "Tokyo", "timezone": "Asia/Tokyo",
                                  "isp": "Example ISP", "hosting": False, "proxy": False,
                                  "query": "52.194.63.246"})
    assert mapped["ip"] == "52.194.63.246"
    assert mapped["country_code"] == "JP"
    assert mapped["geo"] == "Tokyo, Tokyo, Japan"
    assert mapped["timezone"] == "Asia/Tokyo"
    assert "较纯净/ISP" in mapped["purity"]
    for bad in ({"status": "fail", "message": "reserved"},
                {"status": "success", "query": "not-an-ip"}):
        try:
            _geo_from_ipapi_com(bad)
        except ApplyError:
            pass
        else:
            raise AssertionError("ip-api 兜底映射应拒绝异常响应")
    print("[8/9] OK ip-api.com 兜底映射：正常字段/非 success/非法 IP 均按口径处理")

    # 隐藏窗口重启：注入假 _ps 捕获脚本，零真实进程/系统操作。
    captured: list[str] = []
    fake = WindowsBackend.__new__(WindowsBackend)
    fake._restart_command = '"C:\\Program Files\\wireguard\\mihomo.exe" -d x'
    fake._core_program = "C:\\Program Files\\wireguard\\mihomo.exe"

    def capture(script: str, timeout: int = 45) -> str:
        captured.append(script)
        return ""

    fake._ps = capture  # type: ignore[method-assign]
    fake._restart_core()
    restart_script = captured[0]
    assert "WScript.Shell" in restart_script and ", 0, $false" in restart_script, restart_script
    assert "Invoke-CimMethod" not in restart_script, "不得再用可见方式启动核心"
    assert "no process after hidden launch" in restart_script, "须保留启动失败检测"
    assert "Stop-Process" in restart_script and "Start-Sleep -Seconds 2" in restart_script
    print("[9/9] OK 核心重启走隐藏窗口（WScript.Shell.Run ...,0）、失败仍检测、零真实进程操作")
    print("=== apply dry-run 自测通过 9/9（原 v0.1 5/5 + v0.2 接线 2/2 + geo 兜底 1/1 + 隐藏重启 1/1；Windows 真机步骤未执行）===")
    return 0


def report_to_dict(report: ApplyReport | RestoreReport | Status) -> dict:
    if isinstance(report, ApplyReport):
        return {"node": {"name": report.node.name, "region": report.node.region,
                         "timezone": report.node.timezone},
                "ip": report.ip, "geo": report.geo, "timezone": report.timezone,
                "dns_leak": report.dns_leak, "tun": report.tun, "ok": report.ok,
                "latency_ms": report.latency_ms, "dry_run": report.dry_run,
                "steps": report.steps, "errors": report.errors, "note": report.note}
    return {key: value for key, value in report.__dict__.items() if key != "node"}


if __name__ == "__main__":
    raise SystemExit(_selftest())
