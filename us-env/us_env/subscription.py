"""本地订阅管理与 verge-mihomo 后台核心直连（无需打开 Clash Verge 界面）。

安全与隔离约定：
- 订阅链接仅保存在本机 %LOCALAPPDATA%\\UsEnv\\subscription.json，绝不写入仓库或日志。
- 拉取的配置文件保存在 %LOCALAPPDATA%\\UsEnv\\profiles\\usenv-sub.yaml。
- 启动 verge-mihomo.exe 时使用 CREATE_NO_WINDOW，完全无黑框/无蓝屏。
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
DEFAULT_CONTROLLER = "127.0.0.1:19090"
_MANAGED_PID: int | None = None


class SubscriptionError(RuntimeError):
    pass


@dataclass
class SubscriptionResult:
    ok: bool
    node_count: int = 0
    us_count: int = 0
    config_path: str = ""
    updated_at: str = ""
    note: str = ""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _dry_forced() -> bool:
    return os.environ.get("USENV_DRY_RUN", "").lower() in {"1", "true", "yes"}


def state_dir() -> Path:
    base = Path(os.environ.get("USENV_STATE_DIR") or
                (Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "UsEnv"))
    base.mkdir(parents=True, exist_ok=True)
    return base


def subscription_meta_path() -> Path:
    return state_dir() / "subscription.json"


def subscription_config_path() -> Path:
    p = state_dir() / "profiles" / "usenv-sub.yaml"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def core_data_dir() -> Path:
    p = state_dir() / "core"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _atomic_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def validate_url(url: str) -> str:
    cleaned = (url or "").strip()
    if not cleaned:
        raise SubscriptionError("订阅链接不能为空")
    if any(ch.isspace() or ord(ch) < 32 for ch in cleaned):
        raise SubscriptionError("订阅链接包含非法空白或控制字符")
    parsed = urllib.parse.urlsplit(cleaned)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        raise SubscriptionError("订阅链接必须是合法的 http:// 或 https:// 地址")
    return cleaned


def mask_url(url: str) -> str:
    if not url:
        return ""
    parsed = urllib.parse.urlsplit(url)
    return f"{parsed.scheme}://{parsed.netloc}/***"


def load_saved_subscription() -> dict[str, Any]:
    path = subscription_meta_path()
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def save_subscription_meta(url: str, *, auto_update: bool = True, updated_at: str = "") -> None:
    validate_url(url)
    payload = {
        "url": url,
        "auto_update": bool(auto_update),
        "updated_at": updated_at or _utc_now(),
    }
    _atomic_text(subscription_meta_path(), json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


def _normalize_clash_yaml(raw_text: str) -> tuple[str, int]:
    try:
        import yaml
    except ImportError as exc:
        raise SubscriptionError("需要 PyYAML 解析订阅配置") from exc
    try:
        data = yaml.safe_load(raw_text)
    except Exception as exc:
        raise SubscriptionError(f"订阅内容不是有效的 YAML 格式：{exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("proxies"), list) or not data["proxies"]:
        raise SubscriptionError("订阅配置中未找到有效的 proxies 节点列表（请确认使用 Clash 订阅格式）")
    # 固定本机独立控制端口，避免与用户可能开着的 Clash Verge 默认 9090 冲突
    data["external-controller"] = DEFAULT_CONTROLLER
    data.setdefault("mixed-port", 17897)
    data.setdefault("allow-lan", False)
    data.setdefault("mode", "rule")
    data.setdefault("log-level", "warning")
    text = yaml.safe_dump(data, allow_unicode=True, sort_keys=False)
    return text, len(data["proxies"])


def update_subscription(url: str, *, auto_update: bool = True, timeout: float = 20.0,
                        fetcher: Any = None) -> SubscriptionResult:
    """下载并校验 Clash 订阅配置，保存到本机 UsEnv 目录（绝不写仓库）。"""
    cleaned = validate_url(url)
    if _dry_forced() and fetcher is None:
        return SubscriptionResult(
            ok=True, node_count=3, us_count=3,
            config_path="DRY-RUN", updated_at=_utc_now(),
            note="dry-run：已校验订阅格式，未访问网络或写盘",
        )
    if fetcher is not None:
        raw_text = fetcher(cleaned, timeout)
    else:
        req = urllib.request.Request(
            cleaned,
            headers={
                "User-Agent": "clash-verge/v2.0.0",
                "Accept": "*/*",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw_text = resp.read(8 * 1024 * 1024).decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            raise SubscriptionError(f"订阅下载失败（HTTP {exc.code}）") from exc
        except Exception as exc:
            raise SubscriptionError(f"订阅下载失败（{type(exc).__name__}）") from exc

    normalized, total_count = _normalize_clash_yaml(raw_text)
    cfg_path = subscription_config_path()
    _atomic_text(cfg_path, normalized)
    now = _utc_now()
    save_subscription_meta(cleaned, auto_update=auto_update, updated_at=now)

    from .nodes import load_nodes
    us_nodes = load_nodes(cfg_path)
    return SubscriptionResult(
        ok=True,
        node_count=total_count,
        us_count=len(us_nodes),
        config_path=str(cfg_path),
        updated_at=now,
        note=f"订阅更新成功：共 {total_count} 个节点，其中美国节点 {len(us_nodes)} 个（已安全保存在本机）",
    )


def find_mihomo_executable() -> Path | None:
    """查找本机 verge-mihomo / mihomo 可执行文件（不启动 GUI 前端）。"""
    if os.name != "nt":
        return None
    candidates: list[Path] = [
        Path(r"D:\Clash Verge\verge-mihomo.exe"),
        Path(r"C:\Program Files\Clash Verge\verge-mihomo.exe"),
        Path(r"C:\Program Files (x86)\Clash Verge\verge-mihomo.exe"),
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Clash Verge" / "verge-mihomo.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Clash Verge" / "verge-mihomo.exe",
    ]
    for name in ("verge-mihomo.exe", "mihomo.exe"):
        found = shutil.which(name)
        if found:
            candidates.insert(0, Path(found))
    for p in candidates:
        if p and p.is_file():
            return p
    return None


def _seed_geo_assets(target_dir: Path) -> None:
    """若本机 Clash Verge 目录已有 Country.mmdb / geoip.dat / geosite.dat，复制到独立 core 目录加速启动。"""
    sources = [
        Path(os.environ.get("APPDATA", "")) / "io.github.clash-verge-rev.clash-verge-rev",
        Path(r"D:\Clash Verge\resources"),
        Path(r"C:\Program Files\Clash Verge\resources"),
    ]
    for asset in ("Country.mmdb", "geoip.dat", "geosite.dat", "GeoIP.dat", "GeoSite.dat"):
        dst = target_dir / asset
        if dst.is_file():
            continue
        for src_dir in sources:
            src = src_dir / asset
            if src.is_file():
                try:
                    shutil.copy2(src, dst)
                except OSError:
                    pass
                break


def _port_open(host: str, port: int, timeout: float = 0.4) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def ensure_core_running(config_path: Path | None = None, timeout: float = 6.0) -> bool:
    """若目标控制器端口未就绪，则在后台静默拉起 verge-mihomo.exe（无窗口）。"""
    global _MANAGED_PID
    if os.name != "nt" or _dry_forced():
        return False
    cfg = config_path or subscription_config_path()
    if not cfg.is_file():
        return False

    # 读取配置中的 external-controller 端口
    host, port = "127.0.0.1", 19090
    try:
        import yaml
        data = yaml.safe_load(cfg.read_text(encoding="utf-8")) or {}
        ctrl = str(data.get("external-controller", DEFAULT_CONTROLLER))
        parsed = urllib.parse.urlsplit(ctrl if "://" in ctrl else "http://" + ctrl)
        if parsed.hostname and parsed.port:
            host = "127.0.0.1" if parsed.hostname in {"0.0.0.0", "::"} else parsed.hostname
            port = parsed.port
    except Exception:
        pass

    if _port_open(host, port):
        return True

    exe = find_mihomo_executable()
    if exe is None:
        raise SubscriptionError("未找到 verge-mihomo.exe 或 mihomo.exe，请确认已安装 Clash Verge")

    work_dir = core_data_dir()
    _seed_geo_assets(work_dir)
    proc = subprocess.Popen(
        [str(exe), "-d", str(work_dir), "-f", str(cfg)],
        cwd=str(work_dir),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=_NO_WINDOW,
    )
    _MANAGED_PID = proc.pid

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            _MANAGED_PID = None
            raise SubscriptionError(f"后台代理核心启动后意外退出（exit={proc.returncode}）")
        if _port_open(host, port):
            return True
        time.sleep(0.25)
    raise SubscriptionError(f"后台代理核心已启动但控制端口 {host}:{port} 在 {timeout:g}s 内未就绪")


def stop_managed_core() -> None:
    """仅停止由 us-env 自身在后台拉起的 verge-mihomo 进程。"""
    global _MANAGED_PID
    pid = _MANAGED_PID
    _MANAGED_PID = None
    if pid is None or os.name != "nt":
        return
    try:
        subprocess.run(
            ["taskkill", "/PID", str(pid), "/T", "/F"],
            capture_output=True, text=True, timeout=5, check=False,
            creationflags=_NO_WINDOW,
        )
    except OSError:
        pass


def _selftest() -> int:
    previous_dry = os.environ.get("USENV_DRY_RUN")
    previous_dir = os.environ.get("USENV_STATE_DIR")
    with tempfile.TemporaryDirectory(prefix="usenv-sub-test-") as tmp:
        os.environ["USENV_DRY_RUN"] = "0"
        os.environ["USENV_STATE_DIR"] = tmp
        try:
            for bad in ("", "ftp://x.com/a", "https://x.com/a b"):
                try:
                    validate_url(bad)
                except SubscriptionError:
                    pass
                else:
                    raise AssertionError(f"应拒绝非法 URL: {bad!r}")

            sample_yaml = """
proxies:
  - name: us-los-angeles-01
    type: ss
    server: 198.51.100.1
    port: 443
    cipher: aes-128-gcm
    password: secret-value-only-in-test
  - name: jp-tokyo-01
    type: ss
    server: 198.51.100.2
    port: 443
proxy-groups:
  - name: Proxy
    type: select
    proxies: [us-los-angeles-01, jp-tokyo-01]
"""
            res = update_subscription(
                "https://example.invalid/sub?token=abc123",
                fetcher=lambda u, t: sample_yaml,
            )
            assert res.ok and res.node_count == 2 and res.us_count == 1, res
            assert mask_url("https://example.invalid/sub?token=abc123") == "https://example.invalid/***"
            saved = load_saved_subscription()
            assert saved["url"] == "https://example.invalid/sub?token=abc123"
            print("subscription 自测通过：URL 校验/掩码/YAML 标准化/本机隔离保存正常")
        finally:
            if previous_dry is None:
                os.environ.pop("USENV_DRY_RUN", None)
            else:
                os.environ["USENV_DRY_RUN"] = previous_dry
            if previous_dir is None:
                os.environ.pop("USENV_STATE_DIR", None)
            else:
                os.environ["USENV_STATE_DIR"] = previous_dir
    return 0


if __name__ == "__main__":
    raise SystemExit(_selftest())
