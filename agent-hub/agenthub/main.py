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

    from .adapters import AdapterResult
    from .hub import Config, Hub, parse_task
    from .reviewer import PASS_SCORE, _try_parse_json, parse_verdict_line, render_review_md

    # 1) 任务解析（兼容「指派给：」与「指派：」两种写法及括号注解）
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

        p2 = _Path(td) / "demo2.md"
        p2.write_text(
            "# 任务：测试2\n- 指派：workbuddy（本体执行）\n## 任务内容\n内容\n",
            encoding="utf-8",
        )
        t2 = parse_task(p2)
        assert t2.assignee == "workbuddy", f"「指派：」格式或括号注解剥离失败: {t2.assignee}"
    print("  [1/7] 任务解析          OK")

    # 2) 评审 JSON 解析（容忍 ```json 包裹）
    sample = (
        '```json\n{"scores":{"完成度":9,"正确性":8,"质量":9,"合规性":9},'
        '"total":35,"verdict":"PASS","comment":"ok"}\n```'
    )
    parsed = _try_parse_json(sample)
    assert parsed and parsed["total"] == 35, "评审 JSON 解析失败"
    print("  [2/7] 评审 JSON 解析    OK")

    # 3) 阈值判定
    assert PASS_SCORE == 24, "PASS_SCORE 阈值异常"
    print("  [3/7] 评审阈值          OK")

    # 4) 评审渲染 + VERDICT 结论头（04 号方案 B 增强项 3）
    md = render_review_md(parsed, "测试任务")
    assert "评审：测试任务" in md and "35 / 40" in md, "评审渲染失败"
    assert md.startswith("**VERDICT: PASS**"), "评审文件缺少 VERDICT 结论头"
    assert parse_verdict_line(md.splitlines()[0]) == ("PASS", 35), "VERDICT 行解析失败"
    print("  [4/7] 评审渲染+VERDICT  OK")

    # 5) 注册表与别名
    reg = build_registry()
    assert reg.get("deepseek-harness") is not None, "别名 deepseek-harness 失效"
    assert reg.get("豆包") is not None, "别名 豆包 失效"
    assert reg.get("no-such-adapter") is None, "未知适配器应返回 None"
    print("  [5/7] 适配器注册表      OK")

    # 6) 配置探测（仓库路径自动发现）
    cfg = Config.from_env()
    assert (cfg.repo_path / "tasks").is_dir(), f"仓库探测失败: {cfg.repo_path}"
    print("  [6/7] 仓库路径探测      OK")

    # 7) 失败处理（design/02、03 P0 前置改动）：
    #    失败不写结果文件 → 下一轮重跑 → 成功后写出 → 再下一轮被正确去重
    with tempfile.TemporaryDirectory() as td:
        root = _Path(td)
        (root / "tasks").mkdir()
        (root / "results").mkdir()
        task_file = root / "tasks" / "flaky.md"
        task_file.write_text(
            "# 任务：重跑测试\n- 指派给：flaky\n## 任务内容\n随便写点什么\n",
            encoding="utf-8",
        )

        class _FlakyAdapter:
            """第 1 次调用失败、第 2 次成功的模拟适配器。"""

            name = "flaky"

            def __init__(self):
                self.calls = 0

            def run(self, prompt: str) -> AdapterResult:
                self.calls += 1
                if self.calls == 1:
                    return AdapterResult(text="", ok=False, mode="api", error="模拟故障")
                return AdapterResult(text="重跑成功产出", ok=True, mode="api")

        flaky = _FlakyAdapter()
        reg = build_registry()
        reg.register(flaky)  # type: ignore[arg-type]

        # reviewer="none"：注册表无 doubao/deepseek/codex，review() 走安全默认值，
        # 且不会额外调用 flaky（保证 calls 计数只反映任务执行）
        hub = Hub(
            Config(repo_path=root, auto_pull=False, auto_commit=False,
                   auto_push=False, reviewer="none"),
            reg,  # type: ignore[arg-type]
        )
        task = parse_task(task_file)

        # 第 1 轮：失败 → 不写结果文件，留档 failures/
        s1 = hub._handle_task(task)
        assert s1["status"] == "failed", f"第1轮状态应为 failed: {s1['status']}"
        assert not (root / "results" / "flaky.result.md").exists(), \
            "失败不应写出结果文件（否则会被永久跳过）"
        failure_log = root / "results" / "failures" / "flaky.failed.md"
        assert failure_log.exists(), "失败留档缺失"
        assert "模拟故障" in failure_log.read_text(encoding="utf-8"), "留档未记录错误信息"

        # 第 2 轮：重跑 → 成功写出结果文件
        s2 = hub._handle_task(task)
        assert s2["status"] == "done", f"第2轮应重跑成功: {s2['status']}"
        assert (root / "results" / "flaky.result.md").exists(), "成功后应写出结果文件"

        # 第 3 轮：结果文件存在 → 被正确去重，不再执行
        s3 = hub._handle_task(task)
        assert s3["status"] == "skipped", f"第3轮应被去重跳过: {s3['status']}"
        assert flaky.calls == 2, f"适配器应恰好被调用 2 次，实际 {flaky.calls}"

        # 同轮去重：run_once 对同一任务文件不处理两次
        seen = set()
        for t in hub.scan_tasks():
            assert t.path.stem not in seen or False, "同轮重复处理"
            seen.add(t.path.stem)
    print("  [7/7] 失败重跑+去重     OK")

    print("=== 自检通过 7/7 ===")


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
