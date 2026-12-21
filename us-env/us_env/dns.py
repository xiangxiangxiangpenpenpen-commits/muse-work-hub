"""us-env v0.2：DoH + 明文 DNS/IPv6 DNS 防泄漏核心。

真实模式仅支持带 DnsClient DoH cmdlet 的 Windows 11，并要求管理员权限。
非 Windows 或 USENV_DRY_RUN=1 时使用内存 dry-run；不会谎称改过系统。

选择：不全局禁用 IPv6，只阻断 IPv4/IPv6 出站 TCP/UDP 53；DoH 走 443。
固定使用 Cloudflare 公共 DoH（美国运营方、IP URL 避免解析器自举依赖）。
运营商注册地不等于 anycast 实际节点国家；外部 DNS 归属仍须真机独立探针验证。
"""

from __future__ import annotations

import copy
import ctypes
import ipaddress
import json
import os
import secrets
import ssl
import struct
import subprocess
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable


FIREWALL_GROUP = "UsEnv_v0.2_DnsGuard"
STATE_VERSION = 1
IPV6_MODE = "block-ipv4-ipv6-tcp-udp-53"
MAX_DOH_RESPONSE = 64 * 1024


class DnsError(RuntimeError):
    """DNS 配置、验证或恢复失败。"""


@dataclass(frozen=True)
class DohServer:
    address: str
    template: str
    operator: str = "Cloudflare"
    operator_country: str = "US"


DOH_SERVERS = (
    DohServer("1.1.1.1", "https://1.1.1.1/dns-query"),
    DohServer("1.0.0.1", "https://1.0.0.1/dns-query"),
)


@dataclass
class DohResult:
    server: str
    name: str
    qtype: str
    ok: bool
    rcode: int
    addresses: list[str] = field(default_factory=list)
    dry_run: bool = False
    error: str = ""


@dataclass
class DnsReport:
    ok: bool
    dry_run: bool
    steps: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    doh_servers: list[str] = field(default_factory=lambda: [s.address for s in DOH_SERVERS])
    ipv6_mode: str = IPV6_MODE
    note: str = ""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _dry_forced() -> bool:
    return os.environ.get("USENV_DRY_RUN", "").lower() in {"1", "true", "yes"}


def _ps_quote(value: Any) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def _default_state_path() -> Path:
    base = Path(os.environ.get("USENV_STATE_DIR") or
                (Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "UsEnv"))
    base.mkdir(parents=True, exist_ok=True)
    return base / "dns-state.json"


def _atomic_text(path: Path, text: str) -> None:
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _validate_snapshot(snapshot: Any) -> dict[str, Any]:
    if not isinstance(snapshot, dict) or snapshot.get("state_version") != STATE_VERSION:
        raise DnsError("DNS 状态版本或结构不受支持")
    allowed = {"state_version", "created_at", "interfaces", "dns", "existing_doh", "rule_count"}
    if set(snapshot) != allowed or not isinstance(snapshot.get("created_at"), str):
        raise DnsError("DNS 状态字段不完整或含未声明字段")
    if not isinstance(snapshot.get("interfaces"), list) or not all(
            isinstance(x, str) and x for x in snapshot.get("interfaces", [])):
        raise DnsError("DNS 状态接口列表损坏")
    if not isinstance(snapshot.get("dns"), list) or not isinstance(snapshot.get("existing_doh"), list):
        raise DnsError("DNS 状态配置列表损坏")
    if not isinstance(snapshot.get("rule_count"), int) or snapshot["rule_count"] < 0:
        raise DnsError("DNS 状态防火墙计数损坏")
    for entry in snapshot["dns"]:
        if not isinstance(entry, dict) or set(entry) != {"interface", "servers", "automatic"}:
            raise DnsError("DNS 状态接口项损坏")
        if not isinstance(entry["interface"], str) or not entry["interface"]:
            raise DnsError("DNS 状态接口名为空")
        if not isinstance(entry["servers"], list) or not isinstance(entry["automatic"], bool):
            raise DnsError("DNS 状态服务器列表或来源损坏")
        try:
            for address in entry["servers"]:
                ipaddress.IPv4Address(address)
        except ipaddress.AddressValueError as exc:
            raise DnsError("DNS 状态含非法 IPv4 地址") from exc
    for entry in snapshot["existing_doh"]:
        if not isinstance(entry, dict) or set(entry) != {"server", "template", "auto_upgrade", "udp_fallback"}:
            raise DnsError("DoH 状态项损坏")
        if entry["server"] not in {s.address for s in DOH_SERVERS}:
            raise DnsError("DoH 状态含非本模块服务器")
        if not isinstance(entry["template"], str) or not entry["template"].startswith("https://"):
            raise DnsError("DoH 状态模板必须是 HTTPS")
        if not isinstance(entry["auto_upgrade"], bool) or not isinstance(entry["udp_fallback"], bool):
            raise DnsError("DoH 状态开关损坏")
    return snapshot


# ---- DNS wire format + DoH（标准库，真实 TLS/HTTP 仅在显式调用时发生） -------


def _encode_qname(name: str) -> bytes:
    name = name.rstrip(".")
    if not name or len(name) > 253:
        raise DnsError("DNS 查询名称为空或过长")
    labels = name.split(".")
    encoded = bytearray()
    for label in labels:
        try:
            raw = label.encode("idna")
        except UnicodeError as exc:
            raise DnsError(f"DNS 标签非法或为超长标签（IDNA 编码失败）：{exc}") from exc
        if not raw or len(raw) > 63:
            raise DnsError("DNS 标签为空或为超长标签")
        encoded.append(len(raw))
        encoded.extend(raw)
    return bytes(encoded) + b"\0"


def _decode_name(packet: bytes, offset: int) -> tuple[str, int]:
    labels: list[str] = []
    seen: set[int] = set()
    end = offset
    jumped = False
    while True:
        if offset >= len(packet):
            raise DnsError("DNS 名称越界")
        if offset in seen:
            raise DnsError("DNS 压缩指针成环")
        seen.add(offset)
        length = packet[offset]
        if length & 0xC0 == 0xC0:
            if offset + 1 >= len(packet):
                raise DnsError("DNS 压缩指针越界")
            if not jumped:
                end = offset + 2
            offset = ((length & 0x3F) << 8) | packet[offset + 1]
            jumped = True
            continue
        if length & 0xC0:
            raise DnsError("DNS 标签类型未知")
        offset += 1
        if length == 0:
            if not jumped:
                end = offset
            break
        if length > 63 or offset + length > len(packet):
            raise DnsError("DNS 标签越界")
        labels.append(packet[offset:offset + length].decode("ascii"))
        offset += length
        if not jumped:
            end = offset
        if sum(len(x) + 1 for x in labels) > 253:
            raise DnsError("DNS 解压后名称过长")
    return ".".join(labels), end


def _build_query(name: str, qtype: str, message_id: int) -> bytes:
    if isinstance(message_id, bool) or not isinstance(message_id, int) or not 0 <= message_id <= 65535:
        raise DnsError("message_id 必须是 0–65535 的 int，bool 视为非法")
    types = {"A": 1, "AAAA": 28}
    if qtype not in types:
        raise DnsError("仅支持 A / AAAA 查询")
    header = struct.pack("!HHHHHH", message_id, 0x0100, 1, 0, 0, 0)
    return header + _encode_qname(name) + struct.pack("!HH", types[qtype], 1)


def _parse_response(packet: bytes, message_id: int, qtype: str) -> tuple[int, list[str]]:
    if len(packet) < 12:
        raise DnsError("DoH DNS 响应过短")
    rid, flags, questions, answers, authority, additional = struct.unpack("!HHHHHH", packet[:12])
    del authority, additional
    if rid != message_id or not flags & 0x8000 or flags & 0x0200:
        raise DnsError("DoH 响应 ID/QR/TC 校验失败")
    if flags & 0x000F not in {0, 3}:
        raise DnsError(f"DNS 返回错误 RCODE={flags & 0x000F}")
    if questions != 1:
        raise DnsError("DoH 响应问题数不是 1")
    offset = 12
    _, offset = _decode_name(packet, offset)
    if offset + 4 > len(packet):
        raise DnsError("DoH 问题段越界")
    response_qtype, qclass = struct.unpack("!HH", packet[offset:offset + 4])
    expected = 1 if qtype == "A" else 28
    if response_qtype != expected or qclass != 1:
        raise DnsError("DoH 响应问题与请求不匹配")
    offset += 4
    addresses: list[str] = []
    for _ in range(answers):
        _, offset = _decode_name(packet, offset)
        if offset + 10 > len(packet):
            raise DnsError("DoH 回答段越界")
        rtype, rclass, _ttl, length = struct.unpack("!HHIH", packet[offset:offset + 10])
        offset += 10
        if offset + length > len(packet):
            raise DnsError("DoH RDATA 越界")
        data = packet[offset:offset + length]
        offset += length
        if rclass != 1:
            continue
        if rtype == 1 and length == 4:
            addresses.append(str(ipaddress.IPv4Address(data)))
        elif rtype == 28 and length == 16:
            addresses.append(str(ipaddress.IPv6Address(data)))
    return flags & 0x000F, addresses


def query_doh(
    name: str = "example.com",
    qtype: str = "A",
    server: DohServer = DOH_SERVERS[0],
    timeout: float = 5.0,
    opener: Callable[..., Any] | None = None,
    message_id: int | None = None,
) -> DohResult:
    """DoH POST；查询输入/报文构造错误抛 DnsError，传输与响应失败返回 DohResult。

    通过 IP URL + 系统 CA 验证；opener 仅供离线自测注入。
    第三方 opener 的任意异常不在传输层转换承诺内。
    """
    if ipaddress.ip_address(server.address).version != 4:
        raise DnsError("当前 DoH 引导地址必须是 IPv4")
    mid = secrets.randbelow(65536) if message_id is None else message_id
    payload = _build_query(name, qtype, mid)
    request = urllib.request.Request(
        server.template,
        data=payload,
        method="POST",
        headers={"Content-Type": "application/dns-message", "Accept": "application/dns-message"},
    )
    open_url = opener or urllib.request.urlopen
    try:
        # create_default_context 默认检查证书链和主机名/IP SAN，不关闭 TLS 验证。
        with open_url(request, timeout=timeout, context=ssl.create_default_context()) as response:
            packet = response.read(MAX_DOH_RESPONSE + 1)
        if len(packet) > MAX_DOH_RESPONSE:
            raise DnsError("DoH 响应超过 64 KiB")
        rcode, addresses = _parse_response(packet, mid, qtype)
        ok = rcode == 0 and bool(addresses)
        return DohResult(server.address, name, qtype, ok, rcode, addresses,
                         error="" if ok else "NOERROR 响应没有对应地址" if rcode == 0 else "NXDOMAIN")
    except (OSError, urllib.error.URLError, UnicodeError, DnsError) as exc:
        return DohResult(server.address, name, qtype, False, -1,
                         error=f"DoH 查询失败（{type(exc).__name__}）：{str(exc)[:240]}")


# ---- Windows 真后端 ---------------------------------------------------------


class WindowsBackend:
    dry_run = False

    def __init__(self):
        if os.name != "nt":
            raise DnsError("真实 DNS 后端仅支持 Windows；其它平台请使用 dry-run")
        try:
            if not ctypes.windll.shell32.IsUserAnAdmin():
                raise DnsError("需要管理员权限：请用管理员终端重新运行")
        except AttributeError as exc:
            raise DnsError("无法确认 Windows 管理员权限") from exc
        self.state_path = _default_state_path()

    @staticmethod
    def _run(command: list[str], check: bool = True) -> str:
        no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        try:
            proc = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=45, check=False,
                                  creationflags=no_window)
        except OSError as exc:
            raise DnsError(f"系统命令不可执行：{command[0]}") from exc
        if check and proc.returncode != 0:
            detail = (proc.stderr or proc.stdout).strip()[:500] or f"exit={proc.returncode}"
            raise DnsError(f"系统命令失败（{command[0]}）：{detail}")
        return proc.stdout.strip()

    def _ps(self, script: str) -> str:
        wrapped = "try { [Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false) } catch {}; " + script
        return self._run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                          "-Command", wrapped])

    def _ps_json(self, script: str) -> dict:
        try:
            data = json.loads(self._ps(script))
        except json.JSONDecodeError as exc:
            raise DnsError("Windows DNS 状态输出无法解析") from exc
        if not isinstance(data, dict):
            raise DnsError("Windows DNS 状态输出不是对象")
        return data

    def snapshot(self) -> dict[str, Any]:
        group = _ps_quote(FIREWALL_GROUP)
        script = rf"""
$aliases=@(Get-NetIPConfiguration | Where-Object {{ $_.IPv4DefaultGateway -ne $null -and $_.NetAdapter.Status -eq 'Up' }} | ForEach-Object {{ $_.InterfaceAlias }} | Select-Object -Unique)
$dns=@(Get-DnsClientServerAddress -AddressFamily IPv4 | Where-Object {{ $aliases -contains $_.InterfaceAlias }} | ForEach-Object {{ $adapter=Get-NetAdapter -InterfaceIndex $_.InterfaceIndex -ErrorAction Stop; $path=('HKLM:\SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces\{{0}}' -f $adapter.InterfaceGuid); $manual=(Get-ItemProperty -Path $path -Name NameServer -ErrorAction SilentlyContinue).NameServer; @{{ interface=$_.InterfaceAlias; servers=@($_.ServerAddresses); automatic=[string]::IsNullOrWhiteSpace([string]$manual) }} }})
$targets=@({','.join(_ps_quote(s.address) for s in DOH_SERVERS)})
$doh=@(Get-DnsClientDohServerAddress -ErrorAction Stop | Where-Object {{ $targets -contains $_.ServerAddress }} | ForEach-Object {{ @{{ server=$_.ServerAddress; template=$_.DohTemplate; auto_upgrade=[bool]$_.AutoUpgrade; udp_fallback=[bool]$_.UdpFallback }} }})
$rules=@(Get-NetFirewallRule -Group {group} -ErrorAction SilentlyContinue)
@{{ interfaces=$aliases; dns=$dns; existing_doh=$doh; rule_count=$rules.Count }} | ConvertTo-Json -Depth 5 -Compress
"""
        data = self._ps_json(script)
        data.update(state_version=STATE_VERSION, created_at=_utc_now())
        return data

    def save_snapshot(self, snapshot: dict[str, Any]) -> None:
        _validate_snapshot(snapshot)
        _atomic_text(self.state_path, json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n")

    def clear_state(self) -> None:
        self.state_path.unlink(missing_ok=True)

    def probe_resolvers(self) -> None:
        errors = []
        for server in DOH_SERVERS:
            result = query_doh(server=server)
            if not result.ok:
                errors.append(f"{server.address}: {result.error or '无可用地址'}")
        if errors:
            raise DnsError("DoH 预检失败，尚未修改系统：" + "；".join(errors))

    def configure_doh(self, snapshot: dict[str, Any]) -> None:
        del snapshot
        for server in DOH_SERVERS:
            # delete 允许“不存在”；add 必须成功，不能用 UDP 回退冒充加密 DNS。
            self._run(["netsh", "dns", "delete", "encryption", f"server={server.address}"], check=False)
            self._run(["netsh", "dns", "add", "encryption", f"server={server.address}",
                       f"dohtemplate={server.template}", "autoupgrade=yes", "udpfallback=no"])
        aliases = getattr(self, "_aliases", [])
        if not aliases:
            raise DnsError("没有带 IPv4 默认网关的活动接口，拒绝盲目改 DNS")
        quoted_aliases = ",".join(_ps_quote(x) for x in aliases)
        quoted_servers = ",".join(_ps_quote(s.address) for s in DOH_SERVERS)
        self._ps(f"foreach ($alias in @({quoted_aliases})) {{ Set-DnsClientServerAddress -InterfaceAlias $alias -ServerAddresses @({quoted_servers}) -ErrorAction Stop }}")

    def install_firewall(self) -> None:
        group = _ps_quote(FIREWALL_GROUP)
        self._ps(f"""
$group={group}
try {{
  if (@(Get-NetFirewallRule -Group $group -ErrorAction SilentlyContinue).Count -ne 0) {{ throw 'UsEnv DNS firewall group already exists' }}
  foreach ($family in @(@{{n='IPv4';a='0.0.0.0/0'}},@{{n='IPv6';a='::/0'}})) {{
    foreach ($protocol in @('TCP','UDP')) {{
      New-NetFirewallRule -Group $group -DisplayName "UsEnv block $($family.n) $protocol 53" -Direction Outbound -Action Block -Protocol $protocol -RemotePort 53 -RemoteAddress $family.a -Profile Any -Enabled True -ErrorAction Stop | Out-Null
    }}
  }}
}} catch {{ Remove-NetFirewallRule -Group $group -ErrorAction SilentlyContinue; throw }}
""")

    def verify(self) -> None:
        group = _ps_quote(FIREWALL_GROUP)
        aliases = ",".join(_ps_quote(x) for x in getattr(self, "_aliases", []))
        servers = ",".join(_ps_quote(s.address) for s in DOH_SERVERS)
        templates = ",".join(_ps_quote(s.template) for s in DOH_SERVERS)
        data = self._ps_json(rf"""
$aliases=@({aliases}); $servers=@({servers}); $templates=@({templates})
$actual=@(Get-DnsClientServerAddress -AddressFamily IPv4 | Where-Object {{ $aliases -contains $_.InterfaceAlias }})
$dnsOk=($actual.Count -eq $aliases.Count)
foreach ($entry in $actual) {{ if (@($entry.ServerAddresses).Count -ne 2 -or @($entry.ServerAddresses | Where-Object {{ $servers -notcontains $_ }}).Count -ne 0) {{ $dnsOk=$false }} }}
$doh=@(Get-DnsClientDohServerAddress -ErrorAction Stop | Where-Object {{ $servers -contains $_.ServerAddress -and $_.AutoUpgrade -and -not $_.UdpFallback }})
$dohOk=($doh.Count -eq 2 -and @($doh | Where-Object {{ $templates -notcontains $_.DohTemplate }}).Count -eq 0)
$rules=@(Get-NetFirewallRule -Group {group} -ErrorAction SilentlyContinue | Where-Object {{ $_.Enabled -eq 'True' -and $_.Action -eq 'Block' }})
$systemQuery=$false
try {{ $null=Resolve-DnsName -Name 'example.com' -Type A -DnsOnly -ErrorAction Stop; $systemQuery=$true }} catch {{}}
@{{ dns_ok=$dnsOk; doh_ok=$dohOk; firewall_count=$rules.Count; system_query_ok=$systemQuery }} | ConvertTo-Json -Compress
""")
        if not (data.get("dns_ok") and data.get("doh_ok") and data.get("firewall_count") == 4
                and data.get("system_query_ok")):
            raise DnsError(f"Windows DNS 验证未通过：{json.dumps(data, ensure_ascii=False)}")

    def restore(self, snapshot: dict[str, Any]) -> list[str]:
        _validate_snapshot(snapshot)
        errors: list[str] = []
        try:
            group = _ps_quote(FIREWALL_GROUP)
            self._ps(f"$rules=@(Get-NetFirewallRule -Group {group} -ErrorAction SilentlyContinue); if ($rules.Count -gt 0) {{ $rules | Remove-NetFirewallRule -ErrorAction Stop }}")
        except Exception as exc:
            errors.append(str(exc))
        for entry in snapshot.get("dns", []):
            alias = entry.get("interface", "")
            servers = entry.get("servers", [])
            try:
                if entry.get("automatic"):
                    self._ps(f"Set-DnsClientServerAddress -InterfaceAlias {_ps_quote(alias)} -ResetServerAddresses -ErrorAction Stop")
                elif servers:
                    values = ",".join(_ps_quote(x) for x in servers)
                    self._ps(f"Set-DnsClientServerAddress -InterfaceAlias {_ps_quote(alias)} -ServerAddresses @({values}) -ErrorAction Stop")
                else:
                    raise DnsError("快照为手工 DNS 但地址为空，拒绝改成自动获取")
            except Exception as exc:
                errors.append(f"恢复接口 DNS 失败：{exc}")
        originals = {x.get("server"): x for x in snapshot.get("existing_doh", [])}
        for server in DOH_SERVERS:
            try:
                self._run(["netsh", "dns", "delete", "encryption", f"server={server.address}"], check=False)
                original = originals.get(server.address)
                if original:
                    self._run(["netsh", "dns", "add", "encryption", f"server={server.address}",
                               f"dohtemplate={original['template']}",
                               f"autoupgrade={'yes' if original.get('auto_upgrade') else 'no'}",
                               f"udpfallback={'yes' if original.get('udp_fallback') else 'no'}"])
            except Exception as exc:
                errors.append(f"恢复原 DoH 注册失败：{exc}")
        try:
            aliases = ",".join(_ps_quote(x) for x in snapshot["interfaces"])
            targets = ",".join(_ps_quote(s.address) for s in DOH_SERVERS)
            current = self._ps_json(rf"""
$aliases=@({aliases}); $targets=@({targets})
$dns=@(Get-DnsClientServerAddress -AddressFamily IPv4 | Where-Object {{ $aliases -contains $_.InterfaceAlias }} | ForEach-Object {{ $adapter=Get-NetAdapter -InterfaceIndex $_.InterfaceIndex -ErrorAction Stop; $path=('HKLM:\SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces\{{0}}' -f $adapter.InterfaceGuid); $manual=(Get-ItemProperty -Path $path -Name NameServer -ErrorAction SilentlyContinue).NameServer; @{{ interface=$_.InterfaceAlias; servers=@($_.ServerAddresses); automatic=[string]::IsNullOrWhiteSpace([string]$manual) }} }})
$doh=@(Get-DnsClientDohServerAddress -ErrorAction Stop | Where-Object {{ $targets -contains $_.ServerAddress }} | ForEach-Object {{ @{{ server=$_.ServerAddress; template=$_.DohTemplate; auto_upgrade=[bool]$_.AutoUpgrade; udp_fallback=[bool]$_.UdpFallback }} }})
$rules=@(Get-NetFirewallRule -Group {_ps_quote(FIREWALL_GROUP)} -ErrorAction SilentlyContinue)
@{{ dns=$dns; existing_doh=$doh; rule_count=$rules.Count }} | ConvertTo-Json -Depth 5 -Compress
""")
            expected_dns = {x["interface"]: x for x in snapshot["dns"]}
            actual_dns = {x["interface"]: x for x in current["dns"]}
            for alias, expected_entry in expected_dns.items():
                actual_entry = actual_dns.get(alias)
                if actual_entry is None or actual_entry.get("automatic") != expected_entry["automatic"]:
                    errors.append(f"接口 {alias} 的 DNS 来源恢复回读不一致")
                elif not expected_entry["automatic"] and sorted(actual_entry["servers"]) != sorted(expected_entry["servers"]):
                    errors.append(f"接口 {alias} 的手工 DNS 地址恢复回读不一致")
            expected_doh = {x["server"]: x for x in snapshot["existing_doh"]}
            actual_doh = {x["server"]: x for x in current["existing_doh"]}
            for address in [s.address for s in DOH_SERVERS]:
                expected = expected_doh.get(address)
                actual = actual_doh.get(address)
                if expected is None and actual is not None:
                    errors.append(f"DoH 项 {address} 未按原快照移除")
                elif expected is not None:
                    keys = ("template", "auto_upgrade", "udp_fallback")
                    if actual is None or any(actual.get(k) != expected[k] for k in keys):
                        errors.append(f"DoH 项 {address} 恢复回读不一致")
            if current["rule_count"] != 0:
                errors.append("本模块防火墙规则组仍有残留")
        except Exception as exc:
            errors.append(f"恢复回读验证失败：{exc}")
        return errors


# ---- 内存 dry-run 后端 ------------------------------------------------------


class DryRunBackend:
    dry_run = True

    def __init__(self):
        self.current: dict[str, Any] = {
            "dns": [{"interface": "DRY-RUN-Ethernet", "servers": ["192.0.2.1"], "automatic": True}],
            "existing_doh": [], "firewall": [],
        }
        self.fail_on = ""
        self.snapshot_data: dict[str, Any] = {}
        self.live_probe_count = 0  # dry-run 必须始终为 0。

    def snapshot(self) -> dict[str, Any]:
        return {"dns": copy.deepcopy(self.current["dns"]),
                "existing_doh": copy.deepcopy(self.current["existing_doh"]),
                "interfaces": ["DRY-RUN-Ethernet"],
                "rule_count": 0, "state_version": STATE_VERSION, "created_at": _utc_now()}

    def save_snapshot(self, snapshot: dict[str, Any]) -> None:
        self.snapshot_data = copy.deepcopy(snapshot)

    def clear_state(self) -> None:
        self.snapshot_data = {}

    def probe_resolvers(self) -> None:
        if self.fail_on == "probe_resolvers":
            raise DnsError("dry-run 注入失败：probe_resolvers")
        # 不发请求、不生成伪造 IP 或延迟。

    def configure_doh(self, snapshot: dict[str, Any]) -> None:
        if self.fail_on == "configure_doh":
            raise DnsError("dry-run 注入失败：configure_doh")
        self.current["existing_doh"] = [
            {"server": s.address, "template": s.template, "auto_upgrade": True, "udp_fallback": False}
            for s in DOH_SERVERS
        ]
        self.current["dns"] = [{"interface": x, "servers": [s.address for s in DOH_SERVERS], "automatic": False}
                               for x in snapshot["interfaces"]]

    def install_firewall(self) -> None:
        if self.fail_on == "install_firewall":
            raise DnsError("dry-run 注入失败：install_firewall")
        self.current["firewall"] = [
            {"family": family, "protocol": protocol, "remote_port": 53, "action": "Block"}
            for family in ("IPv4", "IPv6") for protocol in ("TCP", "UDP")
        ]

    def verify(self) -> None:
        if self.fail_on == "verify":
            raise DnsError("dry-run 注入失败：verify")
        rules = self.current["firewall"]
        assert len(rules) == 4 and all(x["action"] == "Block" and x["remote_port"] == 53 for x in rules)
        assert all(x["auto_upgrade"] and not x["udp_fallback"] for x in self.current["existing_doh"])
        assert all(not x["automatic"] for x in self.current["dns"])

    def restore(self, snapshot: dict[str, Any]) -> list[str]:
        _validate_snapshot(snapshot)
        self.current = {key: copy.deepcopy(snapshot[key]) for key in ("dns", "existing_doh")}
        self.current["firewall"] = []  # 与真实后端删除本模块规则组等价。
        return []


# ---- 编排、事务回滚与跨进程恢复 --------------------------------------------


def _apply_with_backend(backend: Any) -> DnsReport:
    snapshot = backend.snapshot()
    if not snapshot.get("interfaces"):
        raise DnsError("未找到活动 IPv4 出口接口，未修改系统")
    if snapshot.get("rule_count"):
        raise DnsError("发现同名防火墙规则组但没有本轮状态，拒绝覆盖；请人工核对")
    backend.save_snapshot(snapshot)
    if isinstance(backend, WindowsBackend):
        backend._aliases = list(snapshot["interfaces"])
    completed = ["snapshot"]
    try:
        backend.probe_resolvers()
        completed.append("probe_doh")
        backend.configure_doh(snapshot)
        completed.append("configure_doh")
        backend.install_firewall()
        completed.append("block_plaintext_and_ipv6_dns")
        backend.verify()
        completed.append("verify")
        return DnsReport(ok=True, dry_run=backend.dry_run, steps=completed,
                         note=("dry-run：仅验证状态转换与回滚，未访问网络、未修改系统"
                               if backend.dry_run else
                               "Windows 实测：DoH 配置、系统解析与四条防火墙规则已验证；外部解析器地理归属仍需独立探针"))
    except Exception as exc:
        rollback_errors = backend.restore(snapshot)
        detail = str(exc)
        if rollback_errors:
            detail += "；回滚未完全成功：" + "；".join(rollback_errors)
        else:
            detail += "；已执行回滚"
            try:
                backend.clear_state()
            except Exception:
                pass
        raise DnsError(detail) from exc


def apply() -> DnsReport:
    """应用 DoH 与 53 端口防泄漏；失败回滚，非 Windows 自动 dry-run。"""
    global _DRY_BACKEND
    if os.name == "nt" and not _dry_forced():
        if _default_state_path().exists():
            raise DnsError("已有 DNS 防护状态，请先 restore，拒绝覆盖原始快照")
        backend = WindowsBackend()
    else:
        backend = DryRunBackend()
        _DRY_BACKEND = backend
    return _apply_with_backend(backend)


def restore() -> DnsReport:
    """按快照恢复 DNS、DoH 注册和防火墙；真实模式支持跨进程。"""
    if os.name == "nt" and not _dry_forced():
        path = _default_state_path()
        if not path.exists():
            raise DnsError("没有可恢复的 DNS 防护状态")
        try:
            snapshot = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise DnsError("DNS 状态损坏，拒绝盲目恢复") from exc
        backend = WindowsBackend()
    else:
        if _DRY_BACKEND is None or not _DRY_BACKEND.snapshot_data:
            raise DnsError("当前进程没有 dry-run DNS 状态；真实跨进程恢复请在 Windows 上执行")
        backend = _DRY_BACKEND
        snapshot = backend.snapshot_data
    errors = backend.restore(snapshot)
    if errors:
        raise DnsError("DNS 恢复未完全成功：" + "；".join(errors))
    backend.clear_state()
    return DnsReport(ok=True, dry_run=backend.dry_run,
                     steps=["remove_firewall", "restore_adapter_dns", "restore_doh_registration"],
                     note="dry-run：原值恢复断言通过，未修改系统" if backend.dry_run else "已按快照恢复原 DNS/DoH/防火墙状态")


_DRY_BACKEND: DryRunBackend | None = None


# ---- 离线自测：无网络、无管理员、无系统改动 ----------------------------------


def _fake_doh_exchange(request: Any, timeout: float, context: Any) -> Any:
    del timeout
    assert request.full_url == DOH_SERVERS[0].template
    assert context.check_hostname and context.verify_mode == ssl.CERT_REQUIRED
    query = request.data
    mid, flags, questions, answers, authority, additional = struct.unpack("!HHHHHH", query[:12])
    del flags, answers, authority, additional
    assert questions == 1
    name, offset = _decode_name(query, 12)
    qtype, qclass = struct.unpack("!HH", query[offset:offset + 4])
    question = query[12:offset + 4]
    rdata = b"\x7f\0\0\x01" if qtype == 1 else b"\0" * 15 + b"\x01"
    header = struct.pack("!HHHHHH", mid, 0x8180, 1, 1, 0, 0)
    answer = b"\xc0\x0c" + struct.pack("!HHIH", qtype, qclass, 30, len(rdata)) + rdata

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self, _limit: int) -> bytes:
            return header + question + answer

    assert name == "example.com"
    return Response()


def _selftest() -> int:
    previous = os.environ.get("USENV_DRY_RUN")
    os.environ["USENV_DRY_RUN"] = "1"
    global _DRY_BACKEND
    try:
        # 1) DoH POST、压缩名称、A 记录解析；opener 是本地假响应，不访问网络。
        result = query_doh(opener=_fake_doh_exchange, message_id=0x2345)
        assert result.ok and result.addresses == ["127.0.0.1"] and result.rcode == 0
        print("[1/9] OK DoH POST + DNS 压缩响应解析；伪造响应仅在本进程，未访问网络")

        # query_doh 将解析错误作为 DohResult 返回；直接验证底层严格拒绝错 ID。
        request = type("R", (), {"data": _build_query("example.com", "A", 7),
                                  "full_url": DOH_SERVERS[0].template})()
        packet = _fake_doh_exchange(request, 0, ssl.create_default_context()).read(0)
        try:
            _parse_response(packet, 8, "A")
        except DnsError:
            pass
        else:
            raise AssertionError("底层解析器必须拒绝错 ID")
        try:
            _encode_qname("bad..name")
        except DnsError:
            pass
        else:
            raise AssertionError("空 DNS 标签必须拒绝")
        try:
            _validate_snapshot({"state_version": STATE_VERSION})
        except DnsError:
            pass
        else:
            raise AssertionError("不完整状态必须拒绝恢复")
        print("[2/9] OK 错 ID / 非法名称 / 损坏快照严格失败，不伪造成功")

        backend = DryRunBackend()
        _validate_snapshot(backend.snapshot())
        original = copy.deepcopy(backend.current)
        report = _apply_with_backend(backend)
        assert report.ok and report.dry_run and len(report.steps) == 5
        assert backend.live_probe_count == 0 and len(backend.current["firewall"]) == 4
        assert {x["family"] for x in backend.current["firewall"]} == {"IPv4", "IPv6"}
        _DRY_BACKEND = backend
        restored = restore()
        assert restored.ok and restored.dry_run and backend.current == original
        print("[3/9] OK apply/restore dry-run：DoH、双栈 TCP/UDP 53 阻断及原值恢复")

        failing = DryRunBackend()
        failing.fail_on = "install_firewall"
        before = copy.deepcopy(failing.current)
        try:
            _apply_with_backend(failing)
        except DnsError as exc:
            assert "已执行回滚" in str(exc)
        else:
            raise AssertionError("防火墙失败必须触发回滚")
        assert failing.current == before and not failing.snapshot_data
        print("[4/9] OK 防火墙安装失败：DNS/DoH/规则全部回滚，无半成品")

        failing = DryRunBackend()
        failing.fail_on = "verify"
        try:
            _apply_with_backend(failing)
        except DnsError as exc:
            assert "已执行回滚" in str(exc)
        else:
            raise AssertionError("验证失败必须回滚")
        assert failing.current == before
        print("[5/9] OK 验证失败也回滚；未知结果不标成功")

        for value in ('192.0.2.1', '1.1.1.1', '1.0.0.1'):
            ipaddress.ip_address(value)
        assert all(s.template.startswith("https://") and s.operator_country == "US" for s in DOH_SERVERS)
        assert _ps_quote("a'b") == "'a''b'"
        rendered: list[str] = []
        probe = object.__new__(WindowsBackend)
        probe._ps_json = lambda script: rendered.append(script) or {
            "interfaces": [], "dns": [], "existing_doh": [], "rule_count": 0}
        probe.snapshot()
        assert "Interfaces\\{0}" in rendered[0] and "{{" not in rendered[0] and "}}" not in rendered[0]
        commands: list[tuple[list[str], bool]] = []
        scripts: list[str] = []
        probe._run = lambda command, check=True: commands.append((command, check)) or ""
        probe._ps = lambda script: scripts.append(script) or ""
        probe._aliases = ["Ethernet"]
        probe.configure_doh({})
        probe.install_firewall()
        additions = [command for command, _ in commands if "add" in command]
        assert len(additions) == 2 and all("udpfallback=no" in x and "autoupgrade=yes" in x for x in additions)
        assert any("Set-DnsClientServerAddress" in x for x in scripts)
        assert all(x in scripts[-1] for x in ("0.0.0.0/0", "::/0", "RemotePort 53", "@('TCP','UDP')"))
        scripts.clear()
        automatic_snapshot = {
            "state_version": STATE_VERSION, "created_at": _utc_now(), "interfaces": ["Ethernet"],
            "dns": [{"interface": "Ethernet", "servers": ["192.0.2.1"], "automatic": True}],
            "existing_doh": [], "rule_count": 0,
        }
        probe._ps_json = lambda script: {
            "dns": copy.deepcopy(automatic_snapshot["dns"]), "existing_doh": [], "rule_count": 0}
        assert probe.restore(automatic_snapshot) == []
        assert any("ResetServerAddresses" in x for x in scripts)
        print("[6/9] OK DoH/防火墙命令构造、DHCP 自动恢复、回读与参数转义；无真实系统调用")

        # 显式 dry-run 即使在本模块运行的 Linux 之外也只走内存后端。
        dry_report = apply()
        assert dry_report.dry_run and dry_report.ok
        assert restore().ok
        print("[7/9] OK USENV_DRY_RUN=1 强制内存后端；自测没有真实网络或系统调用")

        # 8) IDNA 的 UnicodeError 家族统一转为 DnsError；query_doh 构造失败也不访问 opener。
        opened: list[object] = []

        def forbidden_opener(*args: Any, **kwargs: Any) -> Any:
            opened.append((args, kwargs))
            raise AssertionError("非法查询名不应触发网络打开")

        for invoke in (
                lambda: _encode_qname("a" * 64),
                lambda: query_doh(name="a" * 64, opener=forbidden_opener, message_id=1)):
            try:
                invoke()
            except DnsError as exc:
                assert "超长标签" in str(exc), str(exc)
            except UnicodeError as exc:
                raise AssertionError("UnicodeError 家族不得越过 DNS 异常契约") from exc
            else:
                raise AssertionError("超长标签必须以 DnsError 拒绝")
        assert opened == []
        print("[8/9] OK 超长标签统一 DnsError；query_doh 不外溢 UnicodeError 且 opener 零调用")

        # 9) message_id 仅接受 0–65535 的 int；bool 也明确拒绝，构造失败不访问 opener。
        for valid_mid in (0, 65535):
            packet = _build_query("example.com", "A", valid_mid)
            assert struct.unpack("!H", packet[:2])[0] == valid_mid
        opened.clear()
        for invalid_mid in (70000, -1, 1.5, True):
            try:
                query_doh(opener=forbidden_opener, message_id=invalid_mid)
            except DnsError as exc:
                assert "message_id" in str(exc), str(exc)
            except struct.error as exc:
                raise AssertionError("message_id 非法值不得外溢 struct.error") from exc
            else:
                raise AssertionError(f"非法 message_id 必须以 DnsError 拒绝：{invalid_mid!r}")
        assert opened == []
        print("[9/9] OK message_id 合法边界保留；越界/负值/非 int/bool 统一 DnsError 且 opener 零调用")
        print("=== dns 自测通过 9/9（离线 dry-run；Windows DoH/防火墙/IPv6 真机未执行）===")
        return 0
    finally:
        if previous is None:
            os.environ.pop("USENV_DRY_RUN", None)
        else:
            os.environ["USENV_DRY_RUN"] = previous


if __name__ == "__main__":
    raise SystemExit(_selftest())
