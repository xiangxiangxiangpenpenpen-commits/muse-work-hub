"""健康检测 —— 一键美国环境 v0.1（引擎前半段：延迟/测速/排序）。

设计依据：us-env/DESIGN_V01.md §3.1 接口契约（probe/rank/best 不私改）。

- probe(node)：真测延迟（TCP 连接计时）+ 测速（可选 HTTP 小探针）；
  失败一律 ok=False、值为 None，不编数字。
- rank(nodes)：延迟 60% + 速度 40% 综合打分排序。
- best(nodes)：返回最优节点，没有可用节点返回 None。

开发机自测用假配置，默认 dry-run（不真往外连）；要真测设 USENV_PROBE_LIVE=1。
"""

from __future__ import annotations

import os
import socket
import ssl
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any

from .nodes import Node, node_purity_score

# 打分权重（延迟 60% + 速度 40%，另加纯净度加减分）
W_LATENCY = 0.6
W_SPEED = 0.4
CONNECT_TIMEOUT = float(os.environ.get("USENV_PROBE_TIMEOUT", "2.0"))
LIVE = os.environ.get("USENV_PROBE_LIVE", "0") == "1"
# 测速探针：请求一个稳定公开小负载，量下载耗时；generate_204 返回 0 字节无法算带宽。
SPEED_URL = os.environ.get("USENV_SPEED_URL", "https://www.cloudflare.com/cdn-cgi/trace")
_SPEED_CACHE: tuple[float, float | None] = (0.0, None)
BANDWIDTH_URLS: tuple[str, ...] = (
    "https://speed.cloudflare.com/__down?bytes=2000000",
    "https://proof.ovh.net/files/1Mb.dat",
)
BANDWIDTH_MAX_BYTES = 2 * 1024 * 1024


@dataclass
class ProbeResult:
    node: Node
    latency_ms: float | None
    speed_mbps: float | None
    ok: bool
    purity: int = 70
    purity_label: str = "常规"


def _tcp_latency(server: str, port: int, timeout: float) -> float | None:
    """真连一次 TCP 测往返延迟（ms）。失败返回 None。"""
    if not server or not port:
        return None
    start = time.perf_counter()
    try:
        with socket.create_connection((server, port), timeout=timeout):
            pass
        return (time.perf_counter() - start) * 1000.0
    except OSError:
        return None


def _speed_probe(timeout: float) -> float | None:
    """小文件下载测速（Mbps）。失败返回 None，不编数字；20s 内复用同批结果避免重复阻塞。"""
    global _SPEED_CACHE
    if not LIVE or not SPEED_URL:
        return None
    now = time.monotonic()
    cached_at, cached_val = _SPEED_CACHE
    if now - cached_at < 20.0:
        return cached_val
    start = time.perf_counter()
    try:
        import http.client
        ctx = ssl.create_default_context()
        req = urllib.request.Request(SPEED_URL, headers={"User-Agent": "Mozilla/5.0"})
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
                data = resp.read(64 * 1024)  # 最多读 64KB
        except http.client.IncompleteRead as exc:
            data = exc.partial
        elapsed = time.perf_counter() - start
        if elapsed <= 0 or not data:
            return None
        val = round((len(data) * 8) / elapsed / 1_000_000, 3)
        _SPEED_CACHE = (now, val)
        return val
    except Exception:
        _SPEED_CACHE = (now, None)
        return None


def measure_download_speed(
    timeout: float = 10.0,
    proxy_url: str | None = None,
    urls: tuple[str, ...] | None = None,
) -> dict[str, Any]:
    """按需下载 1-2 MB 公开测速块估算当前代理真实下载速度（Mbps）。"""
    import http.client

    if urls is not None:
        candidates = urls
    else:
        env_url = os.environ.get("USENV_BANDWIDTH_URL", "").strip()
        candidates = ((env_url,) + BANDWIDTH_URLS) if env_url else BANDWIDTH_URLS

    ctx = ssl.create_default_context()
    handlers: list[Any] = [urllib.request.HTTPSHandler(context=ctx)]
    if proxy_url:
        handlers.insert(0, urllib.request.ProxyHandler({"http": proxy_url, "https": proxy_url}))
    opener = urllib.request.build_opener(*handlers)

    last_error = ""
    for url in candidates:
        if not url:
            continue
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        total_bytes = 0
        start = 0.0
        try:
            with opener.open(req, timeout=timeout) as resp:
                start = time.perf_counter()
                while total_bytes < BANDWIDTH_MAX_BYTES:
                    chunk = resp.read(64 * 1024)
                    if not chunk:
                        break
                    total_bytes += len(chunk)
                    if time.perf_counter() - start >= timeout:
                        break
        except http.client.IncompleteRead as exc:
            if start <= 0.0:
                start = time.perf_counter()
            total_bytes += len(exc.partial or b"")
        except Exception as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            continue
        elapsed = time.perf_counter() - start if start > 0 else 0.0
        if total_bytes >= 64 * 1024 and elapsed > 0:
            mbps = round((total_bytes * 8) / elapsed / 1_000_000, 2)
            return {
                "ok": True,
                "speed_mbps": mbps,
                "bytes": total_bytes,
                "elapsed_s": round(elapsed, 2),
                "url": url,
                "error": "",
            }
        last_error = f"有效数据不足（{total_bytes} 字节）"
    return {
        "ok": False,
        "speed_mbps": None,
        "bytes": 0,
        "elapsed_s": 0.0,
        "url": "",
        "error": last_error or "下载测速失败",
    }


def probe(node: Node) -> ProbeResult:
    """测单节点延迟 + 速度；开发机非 LIVE 模式不真连，标 ok=False/None。"""
    purity, purity_label = node_purity_score(node.name)
    if not LIVE:
        # dry-run：明确不测，不编数字。界面/自测据此显示“未检测”。
        return ProbeResult(node=node, latency_ms=None, speed_mbps=None, ok=False,
                           purity=purity, purity_label=purity_label)
    lat = _tcp_latency(node.server, node.port, CONNECT_TIMEOUT)
    # 批量发现只测 TCP 延迟；真实下载速度改为按需/切节点后单独测。
    spd = None
    ok = lat is not None   # 至少延迟通才算可用；速度测不到不致命
    return ProbeResult(node=node, latency_ms=lat, speed_mbps=spd, ok=ok,
                       purity=purity, purity_label=purity_label)


def _norm_latency(lat: float | None, lo: float, hi: float) -> float:
    """延迟越小越好 -> 归一到 0..1（1 最好）。缺失给 0。"""
    if lat is None or hi <= lo:
        return 0.0 if lat is None else 1.0
    return max(0.0, min(1.0, (hi - lat) / (hi - lo)))


def _norm_speed(spd: float | None, lo: float, hi: float) -> float:
    """速度越大越好 -> 归一到 0..1（1 最好）。缺失给 0。"""
    if spd is None or hi <= lo:
        return 0.0 if spd is None else 1.0
    return max(0.0, min(1.0, (spd - lo) / (hi - lo)))


def _purity_bonus(purity: int, prefer_pure: bool = True) -> float:
    if not prefer_pure:
        return 0.0
    if purity >= 90:
        return 0.25
    if purity < 50:
        return -0.35
    return 0.0


def rank(nodes: list[Node], *, prefer_pure: bool = True) -> list[ProbeResult]:
    """对每个节点并发探测并按 延迟60%+速度40%+纯净度加权 降序；不可用节点排最后。"""
    if len(nodes) > 3 and LIVE:
        with ThreadPoolExecutor(max_workers=min(16, len(nodes))) as pool:
            results = list(pool.map(probe, nodes))
    else:
        results = [probe(n) for n in nodes]
    usable = [r for r in results if r.ok and r.latency_ms is not None]
    lats = [r.latency_ms for r in usable if r.latency_ms is not None]
    spds = [r.speed_mbps for r in usable if r.speed_mbps is not None]

    lo_lat, hi_lat = (min(lats), max(lats)) if lats else (0.0, 1.0)
    lo_spd, hi_spd = (min(spds), max(spds)) if spds else (0.0, 1.0)

    def score(r: ProbeResult) -> float:
        if not r.ok or r.latency_ms is None:
            return -1.0
        purity, _ = node_purity_score(r.node.name)
        base = (W_LATENCY * _norm_latency(r.latency_ms, lo_lat, hi_lat)
                + W_SPEED * _norm_speed(r.speed_mbps, lo_spd, hi_spd))
        return base + _purity_bonus(purity, prefer_pure=prefer_pure)

    # 稳定排序：分数高的在前；同分保留原顺序
    order = sorted(range(len(results)), key=lambda i: -score(results[i]))
    return [results[i] for i in order]


def best(nodes: list[Node], *, prefer_pure: bool = True) -> Node | None:
    """返回最优可用节点；全部不可用/空列表返回 None。"""
    if not nodes:
        return None
    ranked = rank(nodes, prefer_pure=prefer_pure)
    for r in ranked:
        if r.ok:
            return r.node
    return None


def score_breakdown(r: ProbeResult, ranked: list[ProbeResult]) -> dict[str, Any]:
    """给界面/自测展示打分依据，包含 rank() 默认的纯净度加减分。"""
    usable = [x for x in ranked if x.ok and x.latency_ms is not None]
    lats = [x.latency_ms for x in usable if x.latency_ms is not None]
    spds = [x.speed_mbps for x in usable if x.speed_mbps is not None]
    lo_lat, hi_lat = (min(lats), max(lats)) if lats else (0.0, 1.0)
    lo_spd, hi_spd = (min(spds), max(spds)) if spds else (0.0, 1.0)
    s_lat = _norm_latency(r.latency_ms, lo_lat, hi_lat)
    s_spd = _norm_speed(r.speed_mbps, lo_spd, hi_spd)
    purity, purity_label = node_purity_score(r.node.name)
    purity_bonus = _purity_bonus(purity)
    base = W_LATENCY * s_lat + W_SPEED * s_spd
    return {
        "node": r.node.name,
        "latency_ms": r.latency_ms,
        "speed_mbps": r.speed_mbps,
        "latency_score": round(s_lat, 4),
        "speed_score": round(s_spd, 4),
        "purity": purity,
        "purity_label": purity_label,
        "purity_bonus": purity_bonus,
        "total": round(base + purity_bonus, 4) if r.ok else -1.0,
        "ok": r.ok,
    }


# ---- 自测入口：python -m us_env.health -------------------------------------

def _selftest_body() -> int:
    from .nodes import Node

    print("== health 自测 ==")
    print(f"模式：{'LIVE 真测' if LIVE else 'dry-run（不真连，不编数字）'}")

    fake = [
        Node("US-CA-fast", "ca.fake.invalid", 443, "ss", "US-CA", "America/Los_Angeles"),
        Node("US-VA-slow", "va.fake.invalid", 443, "ss", "US-VA", "America/New_York"),
        Node("US-OR-mid", "or.fake.invalid", 443, "ss", "US-OR", "America/Los_Angeles"),
    ]

    # 1) dry-run：全部 ok=False、值为 None，绝不编数字
    p = probe(fake[0])
    assert p.latency_ms is None and p.speed_mbps is None and p.ok is False, p
    print("[1] probe(dry-run) -> ok=False, latency/speed=None（不编数字）")

    # 2) 注入可控结果测打分排序（验证 60/40 逻辑，不改 probe 接口）
    def injected(node: Node, lat: float, spd: float) -> ProbeResult:
        return ProbeResult(node=node, latency_ms=lat, speed_mbps=spd, ok=True)

    import sys
    _self = sys.modules[__name__]   # 当前模块自身，避免包内 import 名歧义
    original_probe = _self.probe
    try:
        _self.probe = lambda n: {
            "US-CA-fast": injected(n, 20.0, 90.0),
            "US-VA-slow": injected(n, 120.0, 30.0),
            "US-OR-mid": injected(n, 60.0, 70.0),
        }[n.name]
        ranked = rank(fake)
        assert [r.node.name for r in ranked] == ["US-CA-fast", "US-OR-mid", "US-VA-slow"], \
            [r.node.name for r in ranked]
        assert best(fake).name == "US-CA-fast"
        print("[2] rank() -> CA > OR > VA（延迟低+速度高在前），best()=CA")
        bd = score_breakdown(ranked[0], ranked)
        assert bd["total"] > score_breakdown(ranked[-1], ranked)["total"]
        controlled = [
            ProbeResult(Node("US 原生 ISP", "pure.invalid", 443, "ss", "US", "America/New_York"),
                        40.0, 100.0, True),
            ProbeResult(Node("US 0.1倍 共享", "shared.invalid", 443, "ss", "US", "America/New_York"),
                        20.0, 50.0, True),
        ]
        pure_bd = score_breakdown(controlled[0], controlled)
        shared_bd = score_breakdown(controlled[1], controlled)
        assert pure_bd["total"] > shared_bd["total"]
        assert pure_bd["purity_bonus"] == 0.25 and shared_bd["purity_bonus"] == -0.35
        print(f"[3] 打分依据：最优 total={bd['total']}（延迟60%+速度40%+纯净度），有据可查")
    finally:
        _self.probe = original_probe

    # 4) 全不可用 -> best 返回 None
    original_probe = _self.probe
    try:
        _self.probe = lambda n: ProbeResult(node=n, latency_ms=None, speed_mbps=None, ok=False)
        assert best(fake) is None
        assert len(rank(fake)) == 3  # 仍返回全部，失败节点标出、排最后
        print("[4] 全失败 -> best()=None，rank() 仍返回 3 条（失败标 ok=False）")
    finally:
        _self.probe = original_probe

    print("health 自测通过：4/4")
    return 0


def _selftest() -> int:
    """文档自测始终强制 dry-run，并在结束后精确恢复调用者环境。"""
    global LIVE
    previous_live = LIVE
    LIVE = False
    try:
        return _selftest_body()
    finally:
        LIVE = previous_live


if __name__ == "__main__":
    raise SystemExit(_selftest())
