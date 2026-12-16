"""命令行入口。

用法（在 agent-hub 目录下）：
    python -m agenthub.main --once            # 跑一次轮询
    python -m agenthub.main --poll            # 常驻轮询
    python -m agenthub.main --poll --interval 600   # 每 10 分钟一次
    python -m agenthub.main --status          # 查看适配器与密钥状态
    python -m agenthub.main --selftest        # 冒烟自检（不联网、不改仓库）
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
    print(f"  自动 push：{cfg.auto_push}")
    print(f"  评审模型：{cfg.reviewer}")
    if os.environ.get("GITHUB_ACTIONS", "").lower() == "true":
        print("  运行环境：GitHub Actions（pull 已自动禁用）")
    print("提示：密钥只在环境变量中读取，不会出现在本程序输出的文件里。")


def cmd_selftest() -> None:
    """冒烟自检：不联网、不改动仓库内容，验证核心逻辑可用。"""
    import tempfile
    from pathlib import Path as _Path

    from .hub import Config, parse_task
    from .reviewer import PASS_SCORE, _try_parse_json, parse_verdict_line, render_review_md

    # 1) 任务解析
    with tempfile.TemporaryDirectory() as td:
        p = _Path(td) / "demo.md"
        p.write_text(
            "# 任务：测试\n- 指派给：deepseek\n## 任务内容\n写一首诗\n",
            encoding="utf-8",
        )
        t = parse_task(p)
        assert t.assignee == "deepseek", f"指派解析失败: {t.assignee}"
        assert "写一首诗" in t.content, "正文提取失败"
        assert t.result_filename == "demo.result.md"
    print("  [1/6] 任务解析          OK")

    # 2) 评审 JSON 解析（容忍 ```json 包裹）
    sample = (
        '```json\n{"scores":{"完成度":9,"正确性":8,"质量":9,"合规性":9},'
        '"total":35,"verdict":"PASS","comment":"ok"}\n```'
    )
    parsed = _try_parse_json(sample)
    assert parsed and parsed["total"] == 35, "评审 JSON 解析失败"
    print("  [2/6] 评审 JSON 解析    OK")

    # 3) 阈值判定
    assert PASS_SCORE == 24, "PASS_SCORE 阈值异常"
    print("  [3/6] 评审阈值          OK")

    # 4) 评审渲染 + VERDICT 结论头（04 号方案 B 增强项 3）
    md = render_review_md(parsed, "测试任务")
    assert "评审：测试任务" in md and "35 / 40" in md, "评审渲染失败"
    assert md.startswith("**VERDICT: PASS**"), "评审文件缺少 VERDICT 结论头"
    assert parse_verdict_line(md.splitlines()[0]) == ("PASS", 35), "VERDICT 行解析失败"
    print("  [4/6] 评审渲染+VERDICT  OK")

    # 5) 注册表与别名
    reg = build_registry()
    assert reg.get("deepseek-harness") is not None, "别名 deepseek-harness 失效"
    assert reg.get("豆包") is not None, "别名 豆包 失效"
    assert reg.get("no-such-adapter") is None, "未知适配器应返回 None"
    print("  [5/6] 适配器注册表      OK")

    # 6) 配置探测（仓库路径自动发现）
    cfg = Config.from_env()
    assert (cfg.repo_path / "tasks").is_dir(), f"仓库探测失败: {cfg.repo_path}"
    print("  [6/6] 仓库路径探测      OK")

    print("=== 自检通过 6/6 ===")


def main() -> None:
    parser = argparse.ArgumentParser(description="agenthub 多智能体调度网关")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--once", action="store_true", help="执行一次轮询后退出")
    group.add_argument("--poll", action="store_true", help="常驻轮询")
    group.add_argument("--status", action="store_true", help="查看状态")
    group.add_argument("--selftest", action="store_true", help="冒烟自检（不联网不改仓库）")
    parser.add_argument("--interval", type=int, default=300, help="轮询间隔秒数（默认 300）")
    args = parser.parse_args()

    _load_dotenv()

    if args.status:
        cmd_status()
        return
    if args.selftest:
        cmd_selftest()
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
