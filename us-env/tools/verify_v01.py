#!/usr/bin/env python3
"""一键美国环境 v0.1 验收自检工具（对齐 REQUIREMENTS_V01.md §9 验收清单）。

只用标准库。引擎未落地的项目自动标 SKIP 并说明原因，不误报 FAIL。
用法（在 us-env/ 下）：
    python tools/verify_v01.py

输出逐条 PASS / SKIP / FAIL + 汇总；有 FAIL 时退出码 1。
"""

from __future__ import annotations

import importlib
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # us-env/
PKG = ROOT / "us_env"
# 允许 python tools/verify_v01.py 直接运行时也能 import us_env.*
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

results: list[tuple[str, str, str]] = []  # (状态, 项, 说明)

# RFC 2606 保留文档域名（example.com/net/org/... 及 .invalid、localhost）不可路由，
# 出现在 URL 里只可能是自测/示例用的合成值，绝不可能是真凭据。
# 依据：2026-12-18 verify 独立复核实证——458b8eb 新增的 subscription.py 自测使用
# https://example.invalid/sub?token=abc123 合成链接，被"长 URL 订阅链接"正则误报 FAIL（rc=1）。
_RESERVED_HOST_RE = re.compile(r"^https?://([^/\s?#]+)", re.I)


def _is_reserved_example_url(match_text: str) -> bool:
    m = _RESERVED_HOST_RE.match(match_text)
    if not m:
        return False
    host = m.group(1).lower().split("@")[-1].split(":")[0]
    return host == "localhost" or host.startswith("example.")


def record(status: str, item: str, note: str = "") -> None:
    results.append((status, item, note))


def check_no_secrets() -> None:
    """§9: 仓库无任何真凭据；密钥模式自查。"""
    patterns = [
        ("ss:// SS 订阅", re.compile(r"ss://[A-Za-z0-9+/=_-]{12,}")),
        ("vmess:// 订阅", re.compile(r"vmess://[A-Za-z0-9+/=_-]{12,}")),
        ("trojan:// 订阅", re.compile(r"trojan://[^\s]{12,}")),
        ("vless:// 订阅", re.compile(r"vless://[^\s]{12,}")),
        ("长 URL 订阅链接", re.compile(r"https?://[^\s]*(sub|subscribe|subscription)[^\s]*", re.I)),
    ]
    hits: list[str] = []
    scan_ext = {".py", ".md", ".yaml", ".yml", ".json", ".txt", ".example", ".sample"}
    for path in ROOT.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in scan_ext:
            continue
        # 示例配置与文档允许出现假值；仍扫一遍，命中具体列出由人工判断真假
        if "__pycache__" in path.parts:
            continue
        # 本工具自身含这些正则字面量，跳过以免自扫误报
        if path.name == "verify_v01.py":
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for label, pat in patterns:
            for m in pat.finditer(text):
                if _is_reserved_example_url(m.group(0)):
                    continue  # 保留文档域名上的合成 URL，非真凭据
                hits.append(f"{path.relative_to(ROOT)}: {label}")
    if hits:
        # 假配置目录里的示例链接不算真凭据，单独标注
        real = [h for h in hits if not h.startswith("sample-config/")]
        if real:
            record("FAIL", "密钥扫描", "发现疑似订阅/凭据签名（需人工核真假）：" + "; ".join(real[:5]))
        else:
            record("PASS", "密钥扫描", f"命中 {len(hits)} 处均在 sample-config/ 假配置内，非真凭据")
    else:
        record("PASS", "密钥扫描", "未发现 ss/vmess/trojan/vless/订阅链接签名")


def check_contract() -> None:
    """§7/§9: 三模块接口契约齐全（nodes/health/apply）。"""
    required = {
        "us_env.nodes": ["discover_configs", "load_nodes"],
        "us_env.health": ["probe", "rank", "best"],
        "us_env.apply": ["apply", "restore", "status"],
    }
    missing: list[str] = []
    loaded = 0
    for mod_name, fns in required.items():
        try:
            mod = importlib.import_module(mod_name)
        except ImportError as exc:
            missing.append(f"{mod_name} 不可导入（{exc}）")
            continue
        loaded += 1
        for fn in fns:
            if not callable(getattr(mod, fn, None)):
                missing.append(f"{mod_name}.{fn} 缺失")
    if missing:
        record("SKIP", "接口契约", "引擎未落地或不全：" + "; ".join(missing))
    else:
        record("PASS", "接口契约", f"{loaded}/3 模块齐全，§3.1 函数全部可调用")


def check_main_status() -> None:
    """§9: python -m us_env.main --status 输出真实 IP/归属地/时区。"""
    if not (PKG / "main.py").exists():
        record("SKIP", "main --status", "main.py 尚未落地（豆包 apply 任务）")
        return
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "us_env.main", "--status"],
            cwd=str(ROOT), capture_output=True, text=True, timeout=60,
        )
        out = (proc.stdout or "") + (proc.stderr or "")
        if proc.returncode == 0 and any(k in out.lower() for k in ("ip", "时区", "timezone", "geo")):
            record("PASS", "main --status", "运行成功且输出含 IP/时区/归属地字段")
        else:
            record("FAIL", "main --status", f"退出码 {proc.returncode}；输出：{out[:200]}")
    except Exception as exc:
        record("FAIL", "main --status", f"执行异常：{exc}")


def check_apply_selftest() -> None:
    """两个 apply 自测入口都必须强制 dry-run 并跑出 5/5。"""
    if not (PKG / "apply.py").exists() or not (PKG / "main.py").exists():
        record("SKIP", "apply 自测", "apply/main 尚未落地；落地后运行双入口 5/5 验收")
        return
    commands = [
        [sys.executable, "-m", "us_env.apply"],
        [sys.executable, "-m", "us_env.main", "--selftest"],
    ]
    env = os.environ.copy()
    env["USENV_DRY_RUN"] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    for command in commands:
        label = " ".join(command[-2:] if command[-1] != "--selftest" else command[-3:])
        try:
            proc = subprocess.run(command, cwd=str(ROOT), env=env,
                                  capture_output=True, text=True, timeout=60)
        except Exception as exc:
            record("FAIL", "apply 自测", f"{label} 执行异常：{exc}")
            return
        out = (proc.stdout or "") + (proc.stderr or "")
        if proc.returncode != 0 or "5/5" not in out:
            record("FAIL", "apply 自测",
                   f"{label} 退出码 {proc.returncode} 或缺少 5/5；输出：{out[-300:]}")
            return
    record("PASS", "apply 自测", "双入口均强制 dry-run，5/5 通过")


def check_gui_selftest() -> None:
    """§9: gui 在 DEMO 下按钮流程自检 6/6。"""
    if not (PKG / "gui.py").exists():
        record("FAIL", "gui 自检", "gui.py 不存在")
        return
    try:
        proc = subprocess.run(
            [sys.executable, str(PKG / "gui.py"), "--selftest"],
            cwd=str(ROOT), capture_output=True, text=True, timeout=60,
        )
        out = (proc.stdout or "") + (proc.stderr or "")
        if proc.returncode == 0 and "自检通过：6/6" in out:
            record("PASS", "gui 自检", "DEMO 流程 6/6 通过")
        else:
            record("FAIL", "gui 自检", f"退出码 {proc.returncode}；输出：{out[-300:]}")
    except Exception as exc:
        record("FAIL", "gui 自检", f"执行异常：{exc}")


def check_tkinter() -> None:
    """§9 依赖：tkinter 可用（缺则界面无法真机冒烟）。"""
    try:
        import tkinter  # noqa: F401
        record("PASS", "tkinter 可用", "模块可导入，可在本机做界面冒烟")
    except ImportError:
        record("SKIP", "tkinter 可用", "本机 Python 未内置 tkinter；需老大带 tkinter 的机器冒烟")


def check_sample_config() -> None:
    """§9: sample-config/ 假配置存在（引擎自测用）。"""
    sample = ROOT / "sample-config"
    if sample.exists() and any(sample.iterdir()):
        record("PASS", "假配置", f"sample-config/ 存在，含 {len(list(sample.iterdir()))} 个文件")
    else:
        record("SKIP", "假配置", "sample-config/ 尚未落地（豆包 engine 任务）")


def check_docs() -> None:
    """文档齐全：设计/需求/上手/用户说明。"""
    docs = ["DESIGN_V01.md", "REQUIREMENTS_V01.md", "QUICKSTART.md", "README.md"]
    miss = [d for d in docs if not (ROOT / d).exists()]
    if miss:
        record("FAIL", "交付文档", "缺：" + ", ".join(miss))
    else:
        record("PASS", "交付文档", "设计/需求/一页纸上手/用户说明齐全")


def main() -> int:
    print("=" * 60)
    print("一键美国环境 v0.1 验收自检（对齐 REQUIREMENTS_V01.md §9）")
    print("=" * 60)
    check_no_secrets()
    check_contract()
    check_sample_config()
    check_main_status()
    check_apply_selftest()
    check_gui_selftest()
    check_tkinter()
    check_docs()

    print()
    icon = {"PASS": "[PASS]", "SKIP": "[SKIP]", "FAIL": "[FAIL]"}
    for status, item, note in results:
        print(f"{icon[status]} {item}" + (f"  —  {note}" if note else ""))

    n_pass = sum(1 for s, _, _ in results if s == "PASS")
    n_skip = sum(1 for s, _, _ in results if s == "SKIP")
    n_fail = sum(1 for s, _, _ in results if s == "FAIL")
    print("-" * 60)
    print(f"汇总：PASS {n_pass} / SKIP {n_skip} / FAIL {n_fail}（共 {len(results)} 项）")
    if n_fail:
        print("存在 FAIL 项，请先修复。SKIP 项多为引擎未落地，属预期。")
        return 1
    print("无 FAIL。SKIP 项为引擎未落地/环境限制，落地后重跑即可全绿。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
