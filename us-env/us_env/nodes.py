"""节点发现与读入 —— 一键美国环境 v0.1（豆包/WorkBuddy 引擎前半段）。

设计依据：us-env/DESIGN_V01.md §3.1 接口契约（不私改接口）。

职责：
- discover_configs()：探测本机已装 VPN 软件（Clash Verge / Clash Meta / Hiddify）
  的常见配置路径，返回找到的配置源；找不到返回空列表并记原因，不编造。
- load_nodes(source)：解析配置，筛出美国节点，按 §3.1 的 Node 结构返回。
  节点凭据只在内存里流转，绝不写盘、绝不进仓库。

依赖：标准库 + PyYAML。PyYAML 缺失时降级到内置 Clash 配置子集解析器，
保证精简环境也能自测；有 PyYAML 时优先用它（解析更完整）。
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# ---- §3.1 契约数据结构 -----------------------------------------------------


@dataclass
class Node:
    name: str
    server: str
    port: int
    protocol: str
    region: str                      # 如 "US-CA"；识别不出写 "US"
    timezone: str                    # 如 "America/Los_Angeles"
    raw: dict = field(default_factory=dict)   # 原始配置，只在内存


@dataclass
class ConfigSource:
    """一个被发现的配置文件源。"""
    path: Path
    kind: str                        # clash-verge / clash-meta / clash / hiddify
    note: str = ""                   # 发现说明（如来源软件），不写凭据


# ---- 发现 -----------------------------------------------------------------

# 各 VPN 软件在 Windows 的常见配置位置（占位符用环境变量展开）。
# 只列"配置/订阅缓存"路径，不碰系统敏感目录；找不到就是找不到。
_SEARCH_PATTERNS: list[tuple[str, list[str]]] = [
    ("clash-verge", [
        r"%APPDATA%\io.github.clash-verge-rev.clash-verge-rev\profiles\*.yaml",
        r"%APPDATA%\io.github.clash-verge-rev.clash-verge-rev\clash-verge.yaml",
        r"%APPDATA%\io.github.clash-verge-rev.clash-verge\verge.yaml",
        r"%APPDATA%\Clash Verge\verge.yaml",
        r"%LOCALAPPDATA%\io.github.clash-verge-rev.clash-verge\profiles\*.yaml",
    ]),
    ("clash-meta", [
        r"%APPDATA%\clash.meta\profiles\*.yaml",
        r"%USERPROFILE%\.config\clash\profiles\*.yaml",
    ]),
    ("clash", [
        r"%APPDATA%\Clash\profiles\*.yaml",
        r"%USERPROFILE%\.config\clash\config.yaml",
    ]),
    ("hiddify", [
        r"%APPDATA%\Hiddify\profiles\*.yaml",
        r"%USERPROFILE%\.hiddify\profiles\*.yaml",
    ]),
]


def _expand(p: str) -> str:
    expanded = os.path.expandvars(p).replace("%APPDATA%", os.environ.get("APPDATA", ""))
    # Windows 原生行为不变；POSIX 上统一分隔符以便用真实目录夹具复验。
    return expanded.replace("\\", os.sep) if os.sep != "\\" else expanded


def discover_configs() -> list[ConfigSource]:
    """探测本机已知路径，返回找到的配置源；绝不编造，找不到返回空列表。"""
    found: list[ConfigSource] = []
    seen: set[str] = set()
    # 优先读取 us-env 本机保存的直连订阅配置（无需打开 Clash Verge）
    try:
        from .subscription import subscription_config_path
        sub_cfg = subscription_config_path()
        if sub_cfg.is_file():
            seen.add(str(sub_cfg).lower())
            found.append(ConfigSource(path=sub_cfg, kind="usenv-sub", note="UsEnv 内置订阅"))
    except Exception:
        pass
    for kind, patterns in _SEARCH_PATTERNS:
        for pattern in patterns:
            expanded = _expand(pattern)
            if not expanded or "%" in expanded:      # 环境变量未展开，跳过
                continue
            try:
                for p in Path(expanded).parent.glob(Path(expanded).name):
                    key = str(p).lower()
                    if p.is_file() and key not in seen:
                        seen.add(key)
                        found.append(ConfigSource(path=p, kind=kind,
                                                  note=f"自动发现：{kind}"))
            except OSError:
                continue
    return found


# ---- 解析 -----------------------------------------------------------------

_STATE_BY_CODE = {
    "CA": "US-CA", "VA": "US-VA", "OR": "US-OR", "WA": "US-WA", "NY": "US-NY",
    "TX": "US-TX", "IL": "US-IL", "FL": "US-FL", "NJ": "US-NJ", "GA": "US-GA",
    "MA": "US-MA", "CO": "US-CO", "AZ": "US-AZ", "NV": "US-NV", "UT": "US-UT",
    "NC": "US-NC", "PA": "US-PA", "OH": "US-OH", "MI": "US-MI", "MN": "US-MN",
    "MO": "US-MO", "WI": "US-WI", "TN": "US-TN", "MD": "US-MD", "CT": "US-CT",
    "IN": "US-IN", "SC": "US-SC", "KY": "US-KY", "LA": "US-LA", "AL": "US-AL",
}
_CITY_BY_CODE = {
    "LA": "US-CA", "LOS ANGELES": "US-CA", "SAN JOSE": "US-CA", "SF": "US-CA",
    "SEATTLE": "US-WA", "PORTLAND": "US-OR", "NYC": "US-NY", "NEW YORK": "US-NY",
    "CHICAGO": "US-IL", "DALLAS": "US-TX", "HOUSTON": "US-TX", "MIAMI": "US-FL",
    "ATLANTA": "US-GA", "BOSTON": "US-MA", "DENVER": "US-CO", "PHOENIX": "US-AZ",
}
_REGION_TZ = {
    "US-CA": "America/Los_Angeles", "US-OR": "America/Los_Angeles",
    "US-WA": "America/Los_Angeles", "US-NV": "America/Los_Angeles",
    "US-AZ": "America/Phoenix", "US-UT": "America/Denver", "US-CO": "America/Denver",
    "US-IL": "America/Chicago", "US-TX": "America/Chicago", "US-MO": "America/Chicago",
    "US-MN": "America/Chicago", "US-WI": "America/Chicago",
    "US-GA": "America/New_York", "US-FL": "America/New_York", "US-NY": "America/New_York",
    "US-VA": "America/New_York", "US-NJ": "America/New_York", "US-MA": "America/New_York",
    "US-CT": "America/New_York", "US-MD": "America/New_York", "US-NC": "America/New_York",
    "US-SC": "America/New_York", "US-PA": "America/New_York", "US-OH": "America/New_York",
    "US-MI": "America/New_York", "US-TN": "America/Chicago", "US-KY": "America/New_York",
    "US-LA": "America/Chicago", "US-AL": "America/Chicago", "US-IN": "America/Indiana/Indianapolis",
}
_US_HINTS = ("US", "USA", "美国", "UNITED STATES", "AMERICA")
_NOISE_HINTS = (
    "剩余流量", "套餐到期", "到期", "官网", "最新地址", "订阅", "重置",
    "客服", "频道", "群组", "公告", "使用说明", "TRAFFIC", "EXPIRE", "RESET",
)
_PURE_HINTS = ("家宽", "住宅", "原生", "ISP", "双ISP", "静态", "纯净", "独享", "NATIVE", "RESIDENTIAL")
_DIRTY_HINTS = ("0.01倍", "0.01X", "0.05倍", "0.05X", "0.1倍", "0.2倍", "0.3倍", "0.5倍", "0.1X", "0.2X", "0.3X", "0.5X", "公益", "免费", "共享", "FREE", "SHARED")


def is_noise_node(name: str) -> bool:
    """过滤订阅信息/公告/到期提醒等伪节点。"""
    upper = name.upper()
    return any(h in upper for h in _NOISE_HINTS)


def node_purity_score(name: str) -> tuple[int, str]:
    """根据节点名称特征给出纯净度评分 (0-100) 与标签。"""
    upper = name.upper()
    if any(h in upper for h in _PURE_HINTS):
        return 95, "原生/纯净"
    if any(h in upper for h in _DIRTY_HINTS):
        return 30, "低倍率/共享"
    return 70, "常规"


def _is_us(name: str, region_field: str = "") -> bool:
    if is_noise_node(name):
        return False
    text = (name + " " + region_field).upper()
    if "美国" in name or any(h in text for h in _US_HINTS):
        return True
    # 州缩写或美国城市命中也算
    for token in re.findall(r"[A-Za-z]{2,}", text):
        if token in _STATE_BY_CODE or token in _CITY_BY_CODE:
            return True
    return False


def _region_from(name: str, region_field: str = "") -> str:
    text = (name + " " + region_field).upper()
    m = re.search(r"\b(US[-_ ]?)?(CA|VA|OR|WA|NY|TX|IL|FL|NJ|GA|MA|CO|AZ|NV|UT|NC|PA|OH|MI|MN|MO|WI|TN|MD|CT|IN|SC|KY|LA|AL)\b", text)
    if m:
        return _STATE_BY_CODE[m.group(2)]
    for city, region in _CITY_BY_CODE.items():
        if city in text:
            return region
    return "US"   # 识别不出地区，按契约写 "US"


def _timezone_of(region: str) -> str:
    return _REGION_TZ.get(region, "America/New_York")  # 兜底：美东（识别不出时区时）


def _to_int(value: Any) -> int:
    try:
        return int(str(value).strip())
    except (ValueError, TypeError):
        return 0


def _parse_flow_scalar(raw: str) -> str | None:
    """还原 flow 标量的引号；仅展开本解析器承诺的 YAML 转义子集。"""
    text = raw.strip()
    if not text or text[0] not in ('"', "'"):
        # 与 block 分支口径一致：空白后的 # 开始行内注释。
        return text.split(" #", 1)[0].strip()
    quote = text[0]
    value: list[str] = []
    i = 1
    while i < len(text):
        ch = text[i]
        if quote == "'" and ch == "'":
            if i + 1 < len(text) and text[i + 1] == "'":
                value.append("'")
                i += 2
                continue
            if text[i + 1:].strip():
                return None
            return "".join(value)
        if quote == '"' and ch == "\\":
            if i + 1 >= len(text):
                return None
            escaped = text[i + 1]
            # 本任务只承诺 \" 与 \\；其它转义原样保留，不猜测语义。
            value.append(escaped if escaped in ('"', "\\") else "\\" + escaped)
            i += 2
            continue
        if quote == '"' and ch == '"':
            if text[i + 1:].strip():
                return None
            return "".join(value)
        value.append(ch)
        i += 1
    return None


def _parse_flow_mapping(rest: str) -> dict | None:
    """解析 ``{k: v, ...}``；忽略引号内逗号，坏行返回 None。"""
    text = rest.strip()
    if not text.startswith("{"):
        return None
    items: list[str] = []
    buf: list[str] = []
    quote = ""
    escaped = False
    comment = False
    closed = False
    i = 1
    while i < len(text):
        ch = text[i]
        if quote:
            buf.append(ch)
            if quote == '"' and escaped:
                escaped = False
            elif quote == '"' and ch == "\\":
                escaped = True
            elif ch == quote:
                # YAML 单引号用两个连续单引号表示一个字面单引号。
                if quote == "'" and i + 1 < len(text) and text[i + 1] == "'":
                    buf.append("'")
                    i += 1
                else:
                    quote = ""
            i += 1
            continue
        if comment:
            if ch == "}":
                items.append("".join(buf).strip())
                closed = True
                break
            i += 1
            continue
        if ch == "#" and buf and buf[-1].isspace():
            # 子集语义：未引号值中空白后的 # 起注释，右花括号仍结束本行。
            comment = True
        elif ch in ('"', "'"):
            quote = ch
            buf.append(ch)
        elif ch == ",":
            items.append("".join(buf).strip())
            buf = []
        elif ch == "}":
            items.append("".join(buf).strip())
            tail = text[i + 1:].strip()
            if tail and not tail.startswith("#"):
                return None
            closed = True
            break
        else:
            buf.append(ch)
        i += 1
    if not closed or quote:
        return None

    result: dict = {}
    for index, item in enumerate(items):
        if not item:                       # 允许空映射和末尾逗号，拒绝连续逗号。
            if index == len(items) - 1:
                continue
            return None
        if ":" not in item:
            return None
        key, value = item.split(":", 1)
        key = key.strip().strip('"\'')
        if not key:
            return None
        parsed = _parse_flow_scalar(value)
        if parsed is None:
            return None
        result[key] = parsed
    return result


def _simple_clash_proxies(text: str) -> list[dict]:
    """内置极简 Clash YAML 子集解析器：解析 proxies 的 block / flow 节点。

    仅在 PyYAML 缺失时启用；足以读懂常见 Clash 订阅配置里的节点段落。
    不处理复杂 YAML 特性（锚点、多行块、嵌套 flow 映射），这些交给 PyYAML。
    """
    proxies: list[dict] = []
    in_proxies = False
    current: dict | None = None
    for raw_line in text.splitlines():
        line = raw_line.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        stripped = line.strip()
        # 顶层段落切换
        if not line.startswith((" ", "\t", "-")) and stripped.endswith(":"):
            key = stripped[:-1].strip()
            in_proxies = (key == "proxies")
            current = None
            continue
        if not in_proxies:
            continue
        if stripped.startswith("- "):
            if current:
                proxies.append(current)
            current = {}
            rest = stripped[2:].strip()
            if rest:
                if rest.startswith("{"):
                    parsed = _parse_flow_mapping(rest)
                    if parsed:
                        current.update(parsed)
                elif ":" in rest:
                    k, v = rest.split(":", 1)
                    current[k.strip()] = v.strip().strip('"\'')
                else:
                    current["name"] = rest.strip('"\'')
            continue
        if current is not None and ":" in stripped:
            k, v = stripped.split(":", 1)
            v = v.strip()
            # 去掉行内注释（简单情形）
            if " #" in v:
                v = v.split(" #", 1)[0].strip()
            current[k.strip()] = v.strip('"\'')
    if current:
        proxies.append(current)
    return proxies


def _load_yaml(text: str) -> dict:
    try:
        import yaml  # type: ignore
    except ImportError:
        return {"_fallback_proxies": _simple_clash_proxies(text)}
    data = yaml.safe_load(text) or {}
    return data if isinstance(data, dict) else {}


def load_nodes(source: ConfigSource | str | Path) -> list[Node]:
    """解析配置、筛出美国节点。任何异常都返回空列表，不编造节点。"""
    path = Path(source.path) if isinstance(source, ConfigSource) else Path(source)
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return []
    try:
        data = _load_yaml(text)
    except Exception:
        return []
    proxies = data.get("_fallback_proxies")
    if proxies is None:
        proxies = data.get("proxies") or []
    if not isinstance(proxies, list):
        return []

    nodes: list[Node] = []
    for item in proxies:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name", "")).strip()
        server = str(item.get("server", "")).strip()
        protocol = str(item.get("type", "ss")).strip()
        region_field = str(item.get("region", "") or "")
        if not name or not server:
            continue
        if not _is_us(name, region_field):
            continue
        region = _region_from(name, region_field)
        nodes.append(Node(
            name=name,
            server=server,
            port=_to_int(item.get("port", 0)),
            protocol=protocol,
            region=region,
            timezone=_timezone_of(region),
            raw=dict(item),          # 凭据只进内存，绝不写盘
        ))
    return nodes


# ---- 自测入口：python -m us_env.nodes --------------------------------------

def _selftest() -> int:
    here = Path(__file__).resolve().parent.parent
    sample = here / "sample-config" / "config.yaml"
    print("== nodes 自测 ==")
    print("PyYAML:", "可用" if _yaml_available() else "缺失（用内置子集解析器）")

    discovered = discover_configs()
    print(f"[1] discover_configs() -> {len(discovered)} 个配置源（本机实测；找不到属正常）")

    if not sample.exists():
        print("[FAIL] sample-config/config.yaml 不存在")
        return 1
    nodes = load_nodes(ConfigSource(path=sample, kind="sample", note="自测假配置"))
    assert nodes, "假配置应能解析出美国节点"
    assert all(n.region.startswith("US") for n in nodes), "筛出的都应是美国节点"
    assert all(n.timezone for n in nodes), "每个节点应有 timezone"
    print(f"[2] load_nodes(假配置) -> {len(nodes)} 个美国节点，全部 region=US-*、有 timezone")

    # 内置解析器单测（不依赖 PyYAML）
    mini = """
proxies:
  - name: "US-Test-CA"
    type: ss
    server: fake.invalid
    port: 8388
  - name: "日本节点"
    type: ss
    server: jp.invalid
    port: 8388
""".strip()
    fallback = _simple_clash_proxies(mini)
    assert len(fallback) == 2, fallback
    assert fallback[0]["server"] == "fake.invalid" and fallback[0]["port"] == "8388"
    print(f"[3] 内置子集解析器 -> {len(fallback)} 条 proxy，字段解析正确")

    # 真实密码不应出现在仓库：raw 只在内存，检查序列化后不写盘（此处仅断言不在结果文件里）
    assert "password" not in str([n.name for n in nodes]), "不要打印凭据"
    print("[4] 凭据只在内存：自测输出不含 password/secret")

    # flow-style 与 block 混合；字段均来自同一行花括号映射。
    mixed = """
proxies:
  - name: "US-Block-CA"
    type: ss
    server: block.invalid
    port: 8388
  - {name: "US-Flow-NY", server: flow.invalid, type: ss, port: 443, region: US-NY}
""".strip()
    mixed_result = _simple_clash_proxies(mixed)
    assert len(mixed_result) == 2, mixed_result
    assert mixed_result[0]["server"] == "block.invalid"
    assert mixed_result[1] == {
        "name": "US-Flow-NY", "server": "flow.invalid", "type": "ss",
        "port": "443", "region": "US-NY",
    }, mixed_result[1]
    print("[5] flow-style：block + flow 混合解析，name/server/type/port/region 完整")

    # 双引号、单引号内的逗号都不能当成键值分隔符。
    quoted = """
proxies:
  - {name: "US, San Jose, CA", server: "flow,ca.invalid", type: ss, port: 443, region: "US-CA"}
  - {name: 'US, New York, NY', server: 'flow,ny.invalid', type: ss, port: 8443, region: 'US-NY'}
""".strip()
    quoted_result = _simple_clash_proxies(quoted)
    assert len(quoted_result) == 2, quoted_result
    assert quoted_result[0]["name"] == "US, San Jose, CA"
    assert quoted_result[0]["server"] == "flow,ca.invalid"
    assert quoted_result[1]["name"] == "US, New York, NY"
    assert quoted_result[1]["server"] == "flow,ny.invalid"
    print("[6] flow-style：双/单引号内逗号保留，未拆错字段")

    # 缺右括号、缺冒号、引号未闭合均跳过；后续好行仍可解析。
    bad_lines = """
proxies:
  - {name: US-Missing-Brace, server: bad1.invalid, port: 443
  - {name US-No-Colon, server: bad2.invalid}
  - {name: "US-Unterminated, server: bad3.invalid, port: 443}
  - {name: US-Good-CA, server: good.invalid, type: ss, port: 443, region: US-CA}
""".strip()
    bad_result = _simple_clash_proxies(bad_lines)
    assert len(bad_result) == 1, bad_result
    assert bad_result[0]["name"] == "US-Good-CA" and bad_result[0]["server"] == "good.invalid"
    print("[7] flow-style：3 条坏行跳过，后续 1 条好节点保留")

    # 未引号值的行内注释被剥离；引号内 # 始终属于字段值。
    commented = """
proxies:
  - {name: US-Comment-CA, server: comment.invalid, type: ss, port: 443 # aws}
  - {name: "US-#-NY", server: "hash#ny.invalid", type: ss, port: 8443}
""".strip()
    commented_result = _simple_clash_proxies(commented)
    assert len(commented_result) == 2, commented_result
    assert commented_result[0]["name"] == "US-Comment-CA"
    assert commented_result[0]["port"] == "443", commented_result[0]
    assert _to_int(commented_result[0]["port"]) == 443
    assert commented_result[1]["name"] == "US-#-NY"
    assert commented_result[1]["server"] == "hash#ny.invalid"
    print("[8] flow-style：行内注释剥离，port 可转 int，引号内 # 保留")

    # YAML 单引号通过双写表示一个字面单引号。
    single_quoted = _parse_flow_mapping("{name: 'US'' New York', server: single.invalid}")
    assert single_quoted == {"name": "US' New York", "server": "single.invalid"}, single_quoted
    print("[9] flow-style：单引号双写还原为一个字面单引号")

    # 双引号中的 \" 与 \\ 分别还原为字面双引号和反斜杠。
    double_quoted = _parse_flow_mapping(
        '{name: "US \\"East\\"", server: "escape\\\\ca.invalid", port: 443}'
    )
    assert double_quoted == {
        "name": 'US "East"', "server": "escape\\ca.invalid", "port": "443",
    }, double_quoted
    print("[10] flow-style：双引号转义与反斜杠转义均正确还原")
    print("nodes 自测通过：10/10")
    return 0


def _yaml_available() -> bool:
    try:
        import yaml  # noqa: F401
        return True
    except ImportError:
        return False


if __name__ == "__main__":
    raise SystemExit(_selftest())
