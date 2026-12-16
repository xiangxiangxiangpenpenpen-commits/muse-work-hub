"""一键美国环境命令行入口：--status / --apply / --restore / --gui。"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import apply as apply_engine
from .nodes import discover_configs, load_nodes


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
    # 真实 apply 必须真测；在导入 health 前打开 LIVE，避免 dry-run 的 None 被当成最优。
    os.environ["USENV_PROBE_LIVE"] = "1"
    from .health import best
    chosen = best(nodes)
    if chosen is None:
        raise apply_engine.ApplyError("所有美国节点健康检测均不可用，拒绝任意选一条硬切")
    return chosen


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="一键美国环境 v0.1")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--status", action="store_true", help="真实只读查询 IP/归属地/时区/TUN/DNS")
    group.add_argument("--apply", action="store_true", help="应用最优美国节点（真实模式需 Windows 管理员）")
    group.add_argument("--restore", action="store_true", help="按应用前记录恢复")
    group.add_argument("--gui", action="store_true", help="打开 Tkinter 界面")
    group.add_argument("--selftest", action="store_true", help="运行无系统改动 dry-run 自测")
    parser.add_argument("--dry-run", action="store_true", help="只演练，不修改系统、不查询真实节点")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.dry_run:
        os.environ["USENV_DRY_RUN"] = "1"
    try:
        if args.status:
            _print(apply_engine.report_to_dict(apply_engine.status()))
            return 0  # 查询失败也在 ok/errors/ip/geo 中如实返回，便于状态面板展示。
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
    except apply_engine.ApplyError as exc:
        _print({"ok": False, "dry_run": args.dry_run, "error": str(exc)})
        return 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
