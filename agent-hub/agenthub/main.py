"""命令行入口。

用法（在 agent-hub 目录下）：
    python -m agenthub.main --once            # 跑一次轮询
    python -m agenthub.main --poll            # 常驻轮询
    python -m agenthub.main --poll --interval 600   # 每 10 分钟一次
    python -m agenthub.main --status          # 查看适配器与密钥状态
"""

from __future__ import annotations

import argparse
import os
import time

from .adapters import build_registry
from .hub import Config, Hub


def _load_dotenv() -> None:
    """尽力加载 .env（若安装了 python-dotenv 则用之，否则跳过）。"""
    try:
        from dotenv import load_dotenv  # type: ignore

        load_dotenv()
    except ImportError:
        pass


def cmd_status() -> None:
    reg = build_registry()
    print("=== 适配器状态 ===")
    for name in reg.names():
        adapter = reg.get(name)
        flag = "可用(API)" if adapter and adapter.available else "离线降级(未配置密钥)"
        print(f"  {name:<12} {flag}")
    cfg = Config.from_env()
    print("=== 配置 ===")
    print(f"  仓库路径：{cfg.repo_path}")
    print(f"  自动 pull：{cfg.auto_pull}")
    print(f"  自动 commit：{cfg.auto_commit}")
    print(f"  评审模型：{cfg.reviewer}")
    print("提示：密钥只在环境变量中读取，不会出现在本程序输出的文件里。")


def main() -> None:
    parser = argparse.ArgumentParser(description="agenthub 多智能体调度网关")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--once", action="store_true", help="执行一次轮询后退出")
    group.add_argument("--poll", action="store_true", help="常驻轮询")
    group.add_argument("--status", action="store_true", help="查看状态")
    parser.add_argument("--interval", type=int, default=300, help="轮询间隔秒数（默认 300）")
    args = parser.parse_args()

    _load_dotenv()

    if args.status:
        cmd_status()
        return

    hub = Hub(Config.from_env(), build_registry())

    if args.once:
        _run(hub)
        return

    print(f"[hub] 进入常驻轮询模式，间隔 {args.interval}s。Ctrl+C 退出。")
    try:
        while True:
            _run(hub)
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\n[hub] 已停止。")


def _run(hub: Hub) -> None:
    print("=" * 60)
    summaries = hub.run_once()
    if not summaries:
        print("[hub] tasks/ 中没有任务。")
        return
    print("[hub] 本轮摘要：")
    for s in summaries:
        print(f"  - {s['task']}: {s['status']}"
              + (f" (verdict={s['verdict']}, mode={s['mode']})" if s.get("mode") else ""))


if __name__ == "__main__":
    main()
