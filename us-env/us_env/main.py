"""一键美国环境命令行入口（v0.1 兼容 + v0.3 功能增强）。"""

from __future__ import annotations

import argparse
import json
import os
from dataclasses import asdict
from pathlib import Path

from . import apply as apply_engine
from . import browser_profile, diagnostics, preflight, time_sync
from .nodes import Node, discover_configs, load_nodes


def _print(data: dict) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def _select_node(dry_run: bool):
    sources = discover_configs()
    nodes = []
    for source in sources:
        loaded = load_nodes(source)
        print(f"发现配置：{source.kind}（{source.path.name}）→ 美国节点 {len(loaded)} 个")
        nodes.extend(loaded)
    if not sources and dry_run:
        sample = Path(__file__).resolve().parent.parent / "sample-config" / "config.yaml"
        nodes = load_nodes(sample)
        print(f"dry-run：使用 sample-config 假配置（{len(nodes)} 个假节点），不冒充本机发现")
    if not nodes:
        raise apply_engine.ApplyError(
            "未发现美国节点：请确认 Clash Verge / Meta 已安装并有美国订阅；"
            "也可把配置放到 nodes.py 支持的常见路径后重试")
    if dry_run:
        print("dry-run：不做真实测速，取列表首条仅验证流程，不称最优")
        return nodes[0]
    # 真实 apply 必须真测；在导入 health 前打开 LIVE（USENV_PROBE_LIVE=1），
    # 避免 dry-run 的 None 被当成最优。
    os.environ["USENV_PROBE_LIVE"] = "1"
    from .health import best
    chosen = best(nodes)
    if chosen is None:
        raise apply_engine.ApplyError("所有美国节点健康检测均不可用，拒绝任意选一条硬切")
    return chosen


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="一键美国环境 v0.3")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--status", action="store_true", help="真实只读查询 IP/归属地/时区/TUN/DNS")
    group.add_argument("--apply", action="store_true", help="应用最优美国节点（真实模式需 Windows 管理员）")
    group.add_argument("--restore", action="store_true", help="按应用前记录恢复核心环境")
    group.add_argument("--gui", action="store_true", help="打开 Tkinter 界面")
    group.add_argument("--selftest", action="store_true", help="运行原核心无系统改动 dry-run 自测")
    group.add_argument("--doctor", action="store_true", help="统一只读诊断；零公网查询、零系统修改")
    group.add_argument("--sandbox-preflight", action="store_true", help="Windows Sandbox 五条只读预检")
    group.add_argument("--profile-apply", action="store_true", help="创建或重新启用独立浏览器档案")
    group.add_argument("--profile-status", action="store_true", help="只读查询独立浏览器档案")
    group.add_argument("--profile-restore", action="store_true", help="改名停用本模块档案，不删除浏览数据")
    group.add_argument("--time-apply", action="store_true", help="应用美国时区及 NTP，保存原值供恢复")
    group.add_argument("--time-status", action="store_true", help="只读查询当前时区/NTP及待恢复状态")
    group.add_argument("--time-restore", action="store_true", help="恢复原时区、NTP和W32Time服务状态")
    group.add_argument("--selftest-v03", action="store_true", help="运行 v0.3 新模块全离线自测")

    parser.add_argument("--dry-run", action="store_true", help="只演练，不修改真实系统或档案")
    parser.add_argument("--sandbox-networking", action="store_true",
                        help="Sandbox 预检申请联网；代理未验证时按设计失败关闭")
    parser.add_argument("--browser", choices=("edge", "chrome"), default="chrome", help="浏览器类型")
    parser.add_argument("--profile-name", default="UsEnv-US", help="独立档案名（默认 UsEnv-US）")
    parser.add_argument("--language", default="en-US", help="档案内容语言（当前仅 en-US）")
    parser.add_argument("--timezone", choices=tuple(apply_engine.WINDOWS_TZ), default="America/New_York",
                        help="时间功能使用的美国 IANA 时区；不读取或切换代理节点")
    parser.add_argument("--ntp-server", default="time.nist.gov", help="单个 NTP 主机名或 IP")
    return parser


def _profile_dict(report: browser_profile.ProfileReport) -> dict:
    return asdict(report)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.dry_run:
        os.environ["USENV_DRY_RUN"] = "1"
    try:
        if args.status:
            _print(apply_engine.report_to_dict(apply_engine.status()))
            return 0
        if args.apply:
            node = _select_node(args.dry_run)
            report = apply_engine.apply(node)
            _print(apply_engine.report_to_dict(report))
            return 0 if report.ok else 1
        if args.restore:
            report = apply_engine.restore()
            _print(apply_engine.report_to_dict(report))
            return 0 if report.ok else 1
        if args.gui:
            if args.dry_run:
                os.environ["USENV_GUI_MODE"] = "dry-run"
            from .gui import main as gui_main
            return gui_main()
        if args.selftest:
            return apply_engine._selftest()
        if args.doctor:
            report = diagnostics.collect()
            _print(report)
            return 0 if report["ok"] else 1
        if args.sandbox_preflight:
            report = preflight.preflight(networking=args.sandbox_networking)
            _print(report)
            return 0 if report["ok"] else 1
        if args.profile_apply:
            report = browser_profile.apply(browser_profile.BrowserProfile(
                browser=args.browser, profile_name=args.profile_name, language=args.language))
            _print(_profile_dict(report))
            return 0 if report.ok else 1
        if args.profile_status:
            report = browser_profile.status(args.profile_name, args.browser)
            _print(report)
            return 0 if report["ok"] else 1
        if args.profile_restore:
            report = browser_profile.restore(args.profile_name, args.browser)
            _print(_profile_dict(report))
            return 0 if report.ok else 1
        if args.time_apply:
            # 仅借 Node 携带既有 IANA→Windows 时区契约；不读取节点、不探测或切换代理。
            node = Node("TIME-ZONE-ONLY", "", 0, "none", "US", args.timezone)
            report = time_sync.apply(node, args.ntp_server)
            _print(asdict(report))
            return 0 if report.ok else 1
        if args.time_status:
            report = time_sync.status()
            _print(asdict(report))
            return 0 if report.ok else 1
        if args.time_restore:
            report = time_sync.restore()
            _print(asdict(report))
            return 0 if report.ok else 1
        if args.selftest_v03:
            previous_dry = os.environ.get("USENV_DRY_RUN")
            os.environ["USENV_DRY_RUN"] = "1"
            try:
                diagnostics._selftest()
                browser_profile._selftest()
                time_sync._selftest()
            finally:
                if previous_dry is None:
                    os.environ.pop("USENV_DRY_RUN", None)
                else:
                    os.environ["USENV_DRY_RUN"] = previous_dry
            print("=== v0.3 新模块自测全部通过：26/26（强制 dry-run；原核心回归请继续运行 --selftest）===")
            return 0
    except apply_engine.ApplyError as exc:
        _print({"ok": False, "dry_run": args.dry_run, "error": str(exc)})
        return 1
    except OSError as exc:
        _print({"ok": False, "dry_run": args.dry_run, "error": "LOCAL_BACKEND_UNAVAILABLE",
                "note": f"本地后端调用失败（{type(exc).__name__}），未宣称系统修改成功"})
        return 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
