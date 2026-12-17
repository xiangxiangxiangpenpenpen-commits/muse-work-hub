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
import re
import time
from datetime import datetime
from pathlib import Path

from .adapters import build_registry
from .hub import Config, Hub


def _parse_dotenv_file(path: Path, env: dict | None = None,
                       override: bool = False) -> int:
    """内置 .env 解析器（无 python-dotenv 时的兜底，v0.2 遗留修复第 4 项）。

    支持 KEY=VALUE、可选 export 前缀、# 注释、单双引号包裹；已存在的环境变量
    默认不覆盖（与 python-dotenv 的 load_dotenv 默认行为一致）。返回加载项数。
    """
    target = os.environ if env is None else env
    loaded = 0
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if not override and key in target:
            continue
        target[key] = value
        loaded += 1
    return loaded


def _load_dotenv() -> str:
    """加载 agent-hub/.env。装了 python-dotenv 就用它；没有则内置解析并给出提示。

    返回实际方式："dotenv" / "builtin" / "missing"，便于自测断言。
    """
    path = Path(__file__).resolve().parent.parent / ".env"
    if not path.exists():
        return "missing"
    try:
        from dotenv import load_dotenv  # type: ignore
    except ImportError:
        loaded = _parse_dotenv_file(path)
        print(f"[dotenv] 未安装 python-dotenv，已用内置解析器加载 {path.name}（{loaded} 项）"
              '；如需标准实现可单独执行 pip install "python-dotenv>=1.0.0"')
        return "builtin"
    load_dotenv(path)
    return "dotenv"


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
    from .reviewer import get_pass_score

    print(f"  评审通过线：{get_pass_score()} / 40（REVIEW_MIN_SCORE，默认 24）")
    print(f"  幂等存储：{'启用（agent-hub/data/idempotency.db，常驻模式）' if cfg.idempotency else '关闭'}")
    from .audit import default_audit_path

    print(f"  审计日志：{default_audit_path()}")
    print(f"  文件队列：{'启用' if cfg.queue_enabled else '关闭'}（design/01，仅常驻模式）")
    webhook_current = os.environ.get("HUB_WEBHOOK_SECRET", "").strip()
    webhook_prev = os.environ.get("HUB_WEBHOOK_SECRET_PREVIOUS", "").strip()
    print(f"  Webhook secret：{'已配置' if webhook_current else '未配置'}"
          f"（轮换并存旧 secret：{'已配置' if webhook_prev else '无'}，仅存环境变量）")
    if os.environ.get("GITHUB_ACTIONS", "").lower() == "true":
        print("  运行环境：GitHub Actions（pull 已自动禁用）")
    print("提示：密钥只在环境变量中读取，不会出现在本程序输出的文件里。")

    # 成本看板（design/05）：本月用量、费用估算、告警线与剩余额度
    from .cost import get_tracker

    for line in get_tracker().status_lines():
        print(line)

    # 常驻运行器健康信号（任务 2026-12-16-workbuddy-resident-runner）
    from .resident import ResidentRunner, default_heartbeat_path

    hb = ResidentRunner.read_heartbeat(default_heartbeat_path())
    print("=== 常驻运行器健康 ===")
    if hb is None:
        print("  心跳：尚无（常驻进程从未运行过，或 data/heartbeat.json 未生成）")
    else:
        print(f"  心跳时间：{hb.get('ts')}")
        print(f"  上次运行：{hb.get('last_run_at') or '—'}（状态：{hb.get('status')}）")
        print(f"  上次成功：{hb.get('last_success_at') or '—'}")
        print(f"  连续失败：{hb.get('consecutive_failures', 0)} 次")
        print(f"  队列深度：{hb.get('queue_depth', 0)}")
        if hb.get("last_error"):
            print(f"  最近错误：{hb.get('last_error')}")
    if os.environ.get("QUEUE_ENABLED", "").strip().lower() == "true":
        hub_live = Hub(Config.from_env(), build_registry())
        if hub_live.queue is not None:
            print(f"  实时队列深度：{hub_live.queue.size()}（QUEUE_ENABLED=true）")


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
    print("  [1/34] 任务解析          OK")

    # 2) 评审 JSON 解析（容忍 ```json 包裹）
    sample = (
        '```json\n{"scores":{"完成度":9,"正确性":8,"质量":9,"合规性":9},'
        '"total":35,"verdict":"PASS","comment":"ok"}\n```'
    )
    parsed = _try_parse_json(sample)
    assert parsed and parsed["total"] == 35, "评审 JSON 解析失败"
    print("  [2/34] 评审 JSON 解析    OK")

    # 3) 阈值判定
    assert PASS_SCORE == 24, "PASS_SCORE 阈值异常"
    print("  [3/34] 评审阈值          OK")

    # 4) 评审渲染 + VERDICT 结论头（04 号方案 B 增强项 3）
    md = render_review_md(parsed, "测试任务")
    assert "评审：测试任务" in md and "35 / 40" in md, "评审渲染失败"
    assert md.startswith("**VERDICT: PASS**"), "评审文件缺少 VERDICT 结论头"
    assert parse_verdict_line(md.splitlines()[0]) == ("PASS", 35), "VERDICT 行解析失败"
    print("  [4/34] 评审渲染+VERDICT  OK")

    # 5) 注册表与别名
    reg = build_registry()
    assert reg.get("deepseek-harness") is not None, "别名 deepseek-harness 失效"
    assert reg.get("豆包") is not None, "别名 豆包 失效"
    assert reg.get("no-such-adapter") is None, "未知适配器应返回 None"
    print("  [5/34] 适配器注册表      OK")

    # 6) 配置探测（仓库路径自动发现）
    cfg = Config.from_env()
    assert (cfg.repo_path / "tasks").is_dir(), f"仓库探测失败: {cfg.repo_path}"
    print("  [6/34] 仓库路径探测      OK")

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
    print("  [7/34] 失败重跑+去重    OK")

    # ===== 以下为 DAG 编排用例（design/02）=====

    def _make_temp_hub(tasks_text: dict[str, str], adapter=None, reviewer: str = "none"):
        """构建临时仓库 + Hub 的辅助函数（DAG 用例共用）。"""
        root = _Path(tempfile.mkdtemp())
        (root / "tasks").mkdir()
        (root / "results").mkdir()
        for stem, text in tasks_text.items():
            (root / "tasks" / f"{stem}.md").write_text(text, encoding="utf-8")
        reg = build_registry()
        if adapter is not None:
            reg.register(adapter)  # type: ignore[arg-type]
        hub = Hub(
            Config(repo_path=root, auto_pull=False, auto_commit=False,
                   auto_push=False, reviewer=reviewer),
            reg,  # type: ignore[arg-type]
        )
        return root, hub

    # 8) 环依赖报错（design/02 §4）：a→b→c→a，报环路径，全链不调度、不写结果文件
    root8, hub8 = _make_temp_hub({
        "a": "# 任务：a\n- 指派给：deepseek\n- depends_on：b\n## 任务内容\n内容\n",
        "b": "# 任务：b\n- 指派给：deepseek\n- depends_on：c\n## 任务内容\n内容\n",
        "c": "# 任务：c\n- 指派给：deepseek\n- depends_on：a\n## 任务内容\n内容\n",
    })
    tasks8 = hub8.scan_tasks()
    _, batches8, cycles8, missing8 = hub8.build_dag(tasks8)
    assert not batches8, "环依赖不应产生可执行批次"
    assert not missing8, "环依赖不应被误报为依赖缺失"
    assert cycles8 and len(cycles8[0]) >= 4, f"环路径还原失败: {cycles8}"
    assert cycles8[0][0] == cycles8[0][-1], "环路径首尾应相同"
    s8 = hub8.run_once()
    assert all(x["status"] in {"skipped_cycle"} for x in s8), f"环依赖任务应全链 skipped: {s8}"
    assert not list((root8 / "results").glob("*.result.md")), "环依赖不应写任何结果文件"
    print("  [8/34] 环依赖报错       OK")

    # 9) 缺失依赖报错（design/02 §2）：引用不存在的 id → "依赖缺失"而非环依赖
    root9, hub9 = _make_temp_hub({
        "x": "# 任务：x\n- 指派给：deepseek\n- depends_on：2026-12-15-nonexistent\n## 任务内容\n内容\n",
        "y": "# 任务：y\n- 指派给：deepseek\n## 任务内容\n内容\n",
    })
    tasks9 = hub9.scan_tasks()
    _, batches9, cycles9, missing9 = hub9.build_dag(tasks9)
    assert missing9 == {"x": ["2026-12-15-nonexistent"]}, f"缺失依赖识别失败: {missing9}"
    assert not cycles9, "缺失依赖不应误报为环依赖"
    s9 = hub9.run_once()
    statuses9 = {x["task"]: x["status"] for x in s9}
    assert statuses9.get("x") == "skipped_missing", f"x 应报依赖缺失: {statuses9}"
    y_status = statuses9.get("y") or statuses9.get("任务：y")
    assert y_status == "done", f"无依赖任务 y 应照常执行: {statuses9}"
    print("  [9/34] 缺失依赖报错     OK")

    # 10) 失败只重跑失败节点（design/02 §5）：base 成功复用，mid 失败重跑，leaf 随后就绪
    class _FailOnceAdapter:
        """按任务标记统计调用次数：MID 标记第 1 次调用失败，之后成功。"""

        name = "failonce"

        def __init__(self):
            self.calls: dict[str, int] = {}
            self.prompts: dict[str, list[str]] = {}

        def run(self, prompt: str) -> AdapterResult:
            # 扫描顺序按拓扑逆序（LEAF→MID→BASE）：任务的"自有标记"优先于
            # 上游产出里出现的其他标记（上游 result 正文会包含上游的标记）
            marker = next((m for m in ("LEAF", "MID", "BASE") if f"[{m}]" in prompt), "OTHER")
            self.calls[marker] = self.calls.get(marker, 0) + 1
            self.prompts.setdefault(marker, []).append(prompt)
            if marker == "MID" and self.calls[marker] == 1:
                return AdapterResult(text="", ok=False, mode="api", error="MID 第 1 次失败")
            return AdapterResult(text=f"产出[{marker}]", ok=True, mode="api")

    root10, hub10 = _make_temp_hub({
        "base": "# 任务：base\n- 指派给：failonce\n## 任务内容\n[BASE]\n",
        "mid": "# 任务：mid\n- 指派给：failonce\n- depends_on：base\n## 任务内容\n[MID]\n",
        "leaf": "# 任务：leaf\n- 指派给：failonce\n- depends_on：mid\n## 任务内容\n[LEAF]\n",
    }, adapter=_FailOnceAdapter())
    ad10 = hub10.registry.get("failonce")
    s10_r1 = hub10.run_once()
    st_r1 = {x["task"]: x["status"] for x in s10_r1}
    assert st_r1.get("任务：base") == "done", f"round1 base: {st_r1}"
    assert st_r1.get("任务：mid") == "failed", f"round1 mid 应失败: {st_r1}"
    assert st_r1.get("任务：leaf") == "skipped_by_dependency", f"round1 leaf 应随上游跳过: {st_r1}"
    # 第 2 轮：base 复用不重跑；mid 重跑成功；leaf 解锁执行
    s10_r2 = hub10.run_once()
    st_r2 = {x["task"]: x["status"] for x in s10_r2}
    assert st_r2.get("任务：base") == "skipped", f"round2 base 应复用跳过: {st_r2}"
    assert st_r2.get("任务：mid") == "done", f"round2 mid 应重跑成功: {st_r2}"
    assert st_r2.get("任务：leaf") == "done", f"round2 leaf 应执行: {st_r2}"
    assert ad10.calls["BASE"] == 1, f"base 应只执行 1 次（复用）: {ad10.calls}"
    assert ad10.calls["MID"] == 2, f"mid 应恰好执行 2 次（失败+重跑）: {ad10.calls}"
    assert ad10.calls["LEAF"] == 1, f"leaf 应只执行 1 次: {ad10.calls}"
    # 下游 prompt 引用上游产出（design/02 §8）：leaf 的 prompt 应注入 mid 的产出
    leaf_prompt = ad10.prompts["LEAF"][0]
    assert "===== 上游任务 mid 的产出 =====" in leaf_prompt, "leaf 未收到 mid 的上游产出"
    assert "产出[MID]" in leaf_prompt, "上游产出内容未进入下游 prompt"
    print("  [10/34] 失败只重跑失败节点 OK")

    # 11) 并行上限（design/02 §3）：6 个无依赖任务，max_concurrent=3，观测并发 ≤3 且 ≥2
    import threading as _threading

    class _SlowAdapter:
        name = "slow"

        def __init__(self):
            self._lock = _threading.Lock()
            self._running = 0
            self.max_observed = 0

        def run(self, prompt: str) -> AdapterResult:
            with self._lock:
                self._running += 1
                self.max_observed = max(self.max_observed, self._running)
            time.sleep(0.15)
            with self._lock:
                self._running -= 1
            return AdapterResult(text="ok", ok=True, mode="api")

    slow = _SlowAdapter()
    root11, hub11 = _make_temp_hub(
        {f"p{i}": f"# 任务：p{i}\n- 指派给：slow\n## 任务内容\n内容\n" for i in range(6)},
        adapter=slow,
    )
    hub11.run_once(max_concurrent=3)
    assert slow.max_observed <= 3, f"并发超出上限: {slow.max_observed}"
    assert slow.max_observed >= 2, f"未发生并行（max={slow.max_observed}）"
    print("  [11/34] 并行上限        OK")

    # ===== 以下为幂等存储用例（design/03）=====

    # 12) 重复投递去重 + 状态语义（design/03 §3、§4）
    from .idempotency import IdempotencyStore

    with tempfile.TemporaryDirectory() as td:
        store = IdempotencyStore(_Path(td) / "data" / "idempotency.db")
        # 新投递领取成功；同 (delivery_id, task_id) 再次领取被拒（去重）
        assert store.try_claim("d1", "t1") is True, "首次领取应成功"
        assert store.try_claim("d1", "t1") is False, "重复领取应被拒绝"
        # done 不可重跑（与 results 存在性一致）
        store.mark_done("d1", "t1")
        assert store.try_claim("d1", "t1") is False, "done 后不应可重跑"
        # failed 允许重试，attempt 递增（先领取 → 失败 → 再领取）
        assert store.try_claim("d1", "t2") is True, "t2 首次领取应成功"
        store.mark_failed("d1", "t2")
        assert store.try_claim("d1", "t2") is True, "failed 应允许重试"
        attempt = store.conn.execute(
            "SELECT attempt FROM idempotency WHERE delivery_id='d1' AND task_id='t2'"
        ).fetchone()[0]
        assert attempt == 2, f"failed 重试后 attempt 应为 2: {attempt}"
        # 心跳刷新 updated_at
        before = store.conn.execute(
            "SELECT updated_at FROM idempotency WHERE delivery_id='d1' AND task_id='t2'"
        ).fetchone()[0]
        store.heartbeat("d1", "t2")
        after = store.conn.execute(
            "SELECT updated_at FROM idempotency WHERE delivery_id='d1' AND task_id='t2'"
        ).fetchone()[0]
        assert after >= before, "心跳应刷新 updated_at"
        store.close()
    print("  [12/34] 重复投递去重    OK")

    # 13) claimed 超时回收（design/03 §3：崩溃残留 600s 后 → failed，可重试）
    with tempfile.TemporaryDirectory() as td:
        store = IdempotencyStore(_Path(td) / "data" / "idempotency.db")
        assert store.try_claim("d2", "t2") is True
        assert store.try_claim("d2", "t2") is False, "未超时 claimed 不应被抢"
        # 模拟崩溃残留：把 updated_at 回拨 700 秒（超过 600s 回收线）
        store.conn.execute(
            "UPDATE idempotency SET updated_at = datetime('now', '-700 seconds', 'localtime')"
            " WHERE delivery_id='d2' AND task_id='t2'"
        )
        store.conn.commit()
        reclaimed = store.reclaim_stale()
        assert reclaimed == 1, f"应回收 1 条超时 claimed: {reclaimed}"
        status = store.conn.execute(
            "SELECT status FROM idempotency WHERE delivery_id='d2' AND task_id='t2'"
        ).fetchone()[0]
        assert status == "failed", f"回收后应为 failed: {status}"
        # failed 可再次领取（重试），同投递下一 delivery 也可
        assert store.try_claim("d3", "t2") is True, "回收后新投递应能领取"
        # 未超时的 claimed 不被误回收
        assert store.reclaim_stale() == 0, "未超时 claimed 不应被回收"
        store.close()
    print("  [13/34] claimed 超时回收 OK")

    # 14) 数据库文件不被 git 提交（design/03 §2：.gitignore 排除 *.db / data/）
    project_dir = _Path(__file__).resolve().parent.parent  # agent-hub/
    ignore_text = (project_dir / ".gitignore").read_text(encoding="utf-8")
    for pattern in ("*.db", "*.db-wal", "*.db-shm", "data/"):
        assert pattern in ignore_text, f".gitignore 缺少 {pattern}"
    import subprocess as _subprocess

    for rel in ("data/idempotency.db", "data/x.db-wal"):
        probe = _subprocess.run(
            ["git", "check-ignore", "-q", rel],  # 注意：-q 只接受单个路径
            cwd=str(project_dir), capture_output=True,
        )
        assert probe.returncode == 0, f"git check-ignore 未命中 {rel}"
    print("  [14/34] DB 不进 git     OK")

    # ===== 以下为安全审计用例（design/06）=====

    # 15) 审计日志 schema 与禁止字段（design/06 §4）：白名单外/禁止字段绝不落盘
    from .audit import AuditLogger, EVENTS, FORBIDDEN_FIELDS
    from .security import scan_secrets, redact_secrets

    with tempfile.TemporaryDirectory() as td:
        logger = AuditLogger(_Path(td) / "data" / "audit.log.jsonl")
        rec = logger.log(
            "task_done", task_id="demo", assignee="deepseek", adapter="deepseek",
            mode="api", verdict="PASS", total=35, duration_ms=1200,
            delivery_id="d-sec-1", attempt=1,
            # 禁止字段：即使被恶意/误传入也必须丢弃
            api_key="sk-" + "A1b2C3d4E5f6G7h8I9j0K1l2", token="ghp_" + "Zz9Yy8Xx7Ww6Vv5Uu4Tt3Ss2Rr1Qq0Pp2Oo",
            password="hunter2", authorization="Bearer x",
            prompt="任务全文……", result="产出全文……", junk_field="应被丢弃",
        )
        assert rec is not None, "合法事件应被写入"
        assert rec["task_id"] == "demo" and rec["verdict"] == "PASS", "合法字段应保留"
        assert set(rec) & FORBIDDEN_FIELDS == set(), "禁止字段绝不能出现在日志记录中"
        assert rec.get("redacted") and set(rec["redacted"]) >= {
            "api_key", "token", "password", "authorization", "prompt", "result", "junk_field",
        }, f"被丢弃字段应记录在 redacted 里: {rec.get('redacted')}"
        rows = logger.read_all()
        raw = (_Path(td) / "data" / "audit.log.jsonl").read_text(encoding="utf-8")
        for banned in ("hunter2", "A1b2C3d4E5f6G7h8I9j0K1l2", "Zz9Yy8Xx7Ww6Vv5Uu4Tt3Ss2Rr1Qq0Pp2Oo"):
            assert banned not in raw, f"禁止字段值泄漏进了日志文件: {banned}"
        assert logger.log("not_an_event", task_id="x") is None, "枚举外事件应拒写"
        # detail 侧门防护：疑似密钥进 detail 会被脱敏
        rec2 = logger.log("push_result", detail="error sk-" + "A1b2C3d4E5f6G7h8I9j0K1l2 leak")
        assert "sk-" + "A1b2C3d4E5f6G7h8I9j0K1l2" not in (rec2 or {}).get("detail", ""), \
            "detail 中的疑似密钥应被脱敏"
    print("  [15/34] 审计日志禁止字段 OK")

    # 16) 密钥特征扫描（design/06 §5 R4）：scan + redact + rubric/system_prompt 合规项
    sample_token = "sk-" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4"
    assert scan_secrets(f"key={sample_token}") == ["sk_key"], "sk- 特征串应命中"
    assert scan_secrets("普通文本没有密钥") == [], "普通文本不应误报"
    red = redact_secrets(f"oops {sample_token}")
    assert "[REDACTED:sk_key]" in red and sample_token not in red, "脱敏应替换特征串"
    from .adapters import BaseAdapter as _BA  # noqa: PLC0415
    from . import reviewer as _reviewer_mod

    # system_prompt 固化"不输出密钥"（design/06 §5 R6 ①）
    _p = _BA.__new__(_BA)
    _BA.__init__(_p, "NO_SUCH_ENV", "NO_SUCH_ENV2", "NO_SUCH_ENV3", "u", "m")
    assert "不得输出" in _p.system_prompt and "密钥" in _p.system_prompt, \
        "system_prompt 未固化密钥约束（design/06 §5 R6 ①）"
    assert "疑似密钥" in _reviewer_mod.RUBRIC, "评审 rubric 未含疑似密钥检查（R6 ③）"
    print("  [16/34] 密钥扫描+R6 合规项 OK")

    # 17) Webhook：签名双 secret 轮换 + 防重放（design/06 §2、§5 R2/R3 按修正版）
    import hashlib as _hashlib
    import hmac as _hmac

    from .webhook import verify_signature, WebhookGuard

    payload = b'{"action":"opened"}'
    new_secret, old_secret = "rotating-new-secret", "still-valid-old-secret"

    def _sign(secret: str) -> str:
        return "sha256=" + _hmac.new(secret.encode(), payload, _hashlib.sha256).hexdigest()

    # 当前 secret 通过；旧 secret 在并存期同样通过（SOP 第 1 步）
    assert verify_signature(payload, _sign(new_secret), new_secret, old_secret), "新 secret 校验失败"
    assert verify_signature(payload, _sign(old_secret), new_secret, old_secret), "旧 secret 并存接受失败"
    # 移除旧 secret 支持（SOP 第 3 步）后旧签名被拒
    assert not verify_signature(payload, _sign(old_secret), new_secret, ""), "移除旧 secret 后旧签名应被拒"
    # 坏签名 / 空 secret / 无 sha256 前缀容错
    assert not verify_signature(payload, _sign("wrong"), new_secret, old_secret), "错误签名应被拒"
    assert not verify_signature(payload, _sign(new_secret), "", old_secret), "空当前 secret 应被拒"
    assert verify_signature(payload, _sign(new_secret).replace("sha256=", ""), new_secret), "容错：允许无前缀签名"

    with tempfile.TemporaryDirectory() as td:
        store17 = IdempotencyStore(_Path(td) / "data" / "idempotency.db")
        audit17 = AuditLogger(_Path(td) / "data" / "audit.log.jsonl")
        guard = WebhookGuard(store17, audit17, current_secret=new_secret,
                             previous_secret=old_secret)
        d1 = guard.handle("delivery-A", "push", payload, _sign(new_secret))
        assert d1.accepted and d1.reason == "ok", f"首次投递应放行: {d1}"
        # 防重放（R2 按修正版）：同一 delivery 第二次投递，即使签名合法也拒收
        d2 = guard.handle("delivery-A", "push", payload, _sign(new_secret))
        assert not d2.accepted and d2.reason == "replay", f"重复投递应被拒收: {d2}"
        # 伪造请求（R3）：坏签名只记日志，不执行任何任务
        d3 = guard.handle("delivery-B", "push", payload, "sha256=" + "0" * 64)
        assert not d3.accepted and d3.reason == "bad_signature", f"伪造请求应被拒: {d3}"
        # 轮换事件：旧→新，旧 secret 降级为 previous 并存接受；审计记录 secret_rotation
        guard.rotate_secret("brand-new-secret", note="selftest 轮换")
        assert verify_signature(payload, _sign("brand-new-secret"), guard.current_secret,
                                guard.previous_secret), "轮换后新 secret 应生效"
        assert verify_signature(payload, _sign(new_secret), guard.current_secret,
                                guard.previous_secret), "轮换后上一代 secret 应并存接受"
        # 只保留一代并存：再上一次的 old_secret 在二次轮换后不再被接受（SOP 第 3 步语义）
        assert not verify_signature(payload, _sign(old_secret), guard.current_secret,
                                    guard.previous_secret), "二次轮换后最早的 secret 应退出"
        events = {r["event"] for r in audit17.read_all()}
        assert {"webhook_received", "webhook_sig_invalid", "secret_rotation"} <= events, \
            f"审计事件缺失: {events}"
        store17.close()
    print("  [17/34] Webhook 签名+轮换+防重放 OK")

    # 18) R1 兜底链核实 + §6 检查清单逐项自动核对（design/06 §5、§6）
    repo_root = project_dir.parent  # muse-work-hub/
    # R1 ①：workflow 只监听 tasks/** 与 agent-hub/**
    wf = (repo_root / ".github" / "workflows" / "agenthub.yml").read_text(encoding="utf-8")
    assert '"tasks/**"' in wf and '"agent-hub/**"' in wf, "R1① workflow paths 未限定"
    assert "results/" not in wf.split("permissions:")[0].replace(
        "# ", "").split("paths:", 1)[-1].split("workflow_dispatch")[0], \
        "workflow 不应监听 results/（R1①）"
    # R1 ②：结果回写 commit 带 [skip ci]
    hub_src = (project_dir / "agenthub" / "hub.py").read_text(encoding="utf-8")
    assert "[skip ci]" in hub_src, "R1② hub.py 未带 [skip ci]"
    # R1 ③：幂等层已落地（design/03，可导入且提供领取/回收/心跳）
    from . import idempotency as _idem_mod
    assert hasattr(_idem_mod.IdempotencyStore, "try_claim"), "R1③ 幂等领取缺失"
    assert hasattr(_idem_mod.IdempotencyStore, "reclaim_stale"), "R1③ 超时回收缺失"
    # §6 清单：.env 不在 git 追踪中
    ls = _subprocess.run(["git", "ls-files", ".env"], cwd=str(repo_root),
                         capture_output=True, text=True)
    assert not (ls.stdout or "").strip(), "§6 清单：.env 不应被 git 追踪"
    # §6 清单：workflow permissions 仅 contents: write
    perm_block = wf.split("permissions:", 1)[1].split("concurrency:", 1)[0]
    assert "contents: write" in perm_block, "§6 清单：workflow 权限应仅 contents: write"
    assert "packages" not in perm_block and "actions" not in perm_block.replace("workflow_dispatch", ""), \
        "§6 清单：workflow 不得有多余权限"
    print("  [18/34] R1 兜底链+§6 清单 OK")

    # ===== 以下为文件队列用例（design/01）=====

    # 19) FileQueue 基础：入队出队 FIFO、ack、retry 退避、3 次进死信（design/01 §3、§4）
    import json as _json

    from .queue import FileQueue, backoff, MAX_ATTEMPTS

    assert backoff(1) == 60 and backoff(3) == 240 and backoff(9) == 600, \
        f"退避公式不符 design/01 §4: {backoff(1)},{backoff(3)},{backoff(9)}"
    with tempfile.TemporaryDirectory() as td:
        qdir = _Path(td) / "data"
        q = FileQueue(qdir)
        assert q.size() == 0, "新队列应为空"
        qid1 = q.enqueue({"type": "push", "task": "task-a"})
        qid2 = q.enqueue({"type": "push", "task": "task-b"})
        qid3 = q.enqueue({"type": "webhook", "task": "task-c"})
        assert q.size() == 3, "入队后 size 应为 3"
        # FIFO 顺序
        batch = q.dequeue(limit=2)
        assert [b["task"] for b in batch] == ["task-a", "task-b"], f"FIFO 顺序错误: {batch}"
        assert q.inflight_size() == 2, "dequeue 应标记 in-flight"
        rest = q.dequeue(limit=5)
        assert [b["task"] for b in rest] == ["task-c"], f"仅非 in-flight 事件可取出: {rest}"
        assert q.dequeue(limit=5) == [], "全部 in-flight 时不应再取出任何事件"
        # ack 永久移除
        q.ack(batch[0]["id"])
        assert q.size() == 2 and q.inflight_size() == 2, "ack 后应移除并退出 in-flight"
        # retry：attempt+1 + 退避延迟（到期的 next_retry 才可再取）
        q.retry(batch[1]["id"], delay_seconds=0)
        rec = q.dequeue(limit=5)
        assert [b["task"] for b in rec] == ["task-b"], \
            f"retry(delay=0) 后 task-b 应可立即重取（task-c 仍 in-flight）: {rec}"
        assert rec[0]["attempt"] == 2, f"retry 后 attempt 应为 2: {rec[0]}"
        q.ack(rec[0]["id"])
        q.ack(rest[0]["id"])
        assert q.size() == 0, "全部 ack 后队列应为空"
        # 死信：3 次失败后移入 queue.dead.jsonl，不再出现在队列
        qd = q.enqueue({"type": "push", "task": "doomed"})
        for _ in range(MAX_ATTEMPTS):
            got = q.dequeue(limit=1)
            assert got and got[0]["id"] == qd, "死信测试：事件应可取出"
            q.retry(qd, delay_seconds=0)
        assert q.size() == 0, "3 次失败后应移出队列"
        dead_lines = (qdir / "queue.dead.jsonl").read_text(encoding="utf-8").strip().splitlines()
        dead = _json.loads(dead_lines[-1])
        assert dead["task"] == "doomed" and dead["attempt"] == 3, f"死信内容错误: {dead}"
        assert q.dequeue(limit=5) == [], "死信事件不应再被取出"
    print("  [19/34] 队列 FIFO+ack+退避+死信 OK")

    # 20) 崩溃续跑（design/01 §5 第 1 步）：位点/in-flight 不落盘，重启后未 ack 事件
    #     自动重回队列（不丢）；配合幂等表任务级去重保证不重；损坏半行被跳过
    with tempfile.TemporaryDirectory() as td:
        qdir = _Path(td) / "data"
        q_a = FileQueue(qdir)
        q_a.enqueue({"type": "push", "task": "crash-1"})
        q_a.enqueue({"type": "push", "task": "crash-2"})
        got = q_a.dequeue(limit=2)
        assert len(got) == 2, "崩溃前应取出 2 个事件（in-flight）"
        q_a.ack(got[0]["id"])  # 模拟：处理完第一个后进程崩溃，第二个未 ack
        # 模拟追加写入时崩溃留下半行损坏
        with (qdir / "queue.jsonl").open("a", encoding="utf-8") as fh:
            fh.write('{"op":"enq","id":"broken-half-l')
        # "重启"：全新实例重放日志
        q_b = FileQueue(qdir)
        assert q_b.size() == 1, f"重启后应剩 1 个未 ack 事件: {q_b.size()}"
        recovered = q_b.dequeue(limit=5)
        assert [r["task"] for r in recovered] == ["crash-2"], \
            f"崩溃时 in-flight 的事件应自动重回队列（不丢）: {recovered}"
        # 不重的另一半由幂等表兜底（design/03，见用例 12-13），此处断言协同点存在
        assert hasattr(IdempotencyStore, "try_claim"), "队列重放去重依赖幂等表（design/03）"
        print("  [20/34] 崩溃续跑+损坏行跳过 OK")

    # 21) 形态边界（design/01 §0）：Actions 模式不走队列；poll 模式才启用
    saved_actions = os.environ.pop("GITHUB_ACTIONS", None)
    saved_queue = os.environ.pop("QUEUE_ENABLED", None)
    try:
        cfg_default = Config.from_env()
        assert cfg_default.queue_enabled is False, "未显式开启时队列应默认关闭"
        hub_no_queue = Hub(cfg_default, build_registry())
        assert hub_no_queue.queue is None, "Actions/once 模式 hub.queue 必须为 None"
        os.environ["GITHUB_ACTIONS"] = "true"
        cfg_actions = Config.from_env()
        assert cfg_actions.queue_enabled is False, "Actions 模式不应启用队列"
        # 显式开启（等价 poll 模式 main() 设置 QUEUE_ENABLED=true 的路径）
        os.environ["QUEUE_ENABLED"] = "true"
        cfg_queue = Config.from_env()
        assert cfg_queue.queue_enabled is True, "QUEUE_ENABLED=true 应启用队列"
        hub_with_queue = Hub(cfg_queue, build_registry())
        assert hub_with_queue.queue is not None, "常驻模式应创建 FileQueue"
        qpath = hub_with_queue.queue.path
        assert "data" in str(qpath) and qpath.name == "queue.jsonl", f"队列路径异常: {qpath}"
    finally:
        if saved_actions is not None:
            os.environ["GITHUB_ACTIONS"] = saved_actions
        else:
            os.environ.pop("GITHUB_ACTIONS", None)
        if saved_queue is not None:
            os.environ["QUEUE_ENABLED"] = saved_queue
        else:
            os.environ.pop("QUEUE_ENABLED", None)
    print("  [21/34] 形态边界：Actions 不走队列 OK")

    # ===== 以下为成本看板用例（design/05）=====

    # 22) 用量计数累加：API 调用记次数+token+费用，离线只记次数不计费
    from .cost import CostTracker, DEFAULT_MONTHLY_LIMIT

    with tempfile.TemporaryDirectory() as td:
        tracker = CostTracker(_Path(td) / "data" / "cost.jsonl",
                              prices={"*": 0.002, "codex": 0.02},
                              monthly_limit=100, audit=AuditLogger(
                                  _Path(td) / "data" / "audit.log.jsonl"))
        ts_a = datetime(2026, 12, 10, 12, 0, 0)
        tracker.record("deepseek", "deepseek-chat", "api",
                       tokens_in=2000, tokens_out=1000, ts=ts_a)
        tracker.record("codex", "gpt-4o", "api",
                       tokens_in=1000, tokens_out=1000, ts=ts_a)
        tracker.record("deepseek", "deepseek-chat", "offline", ts=ts_a)
        s = tracker.month_summary("2026-12")
        assert s["api_calls"] == 2 and s["offline_calls"] == 1, f"计数累加错误: {s}"
        # 费用：deepseek 3k tok × 0.002 + codex 2k tok × 0.02 = 0.006 + 0.04 = 0.046
        assert abs(s["cost_yuan"] - 0.046) < 1e-9, f"费用估算错误: {s['cost_yuan']}"
        assert s["tokens"] == 5000, f"token 汇总错误: {s}"
        # 按适配器覆盖单价生效（codex 用 0.02，不用默认 0.002）
        assert tracker.price_for("codex") == 0.02 and tracker.price_for("deepseek") == 0.002
        # 失败调用只记次数不计费
        tracker.record("deepseek", "deepseek-chat", "api", ok=False, ts=ts_a)
        s2 = tracker.month_summary("2026-12")
        assert s2["failed_calls"] == 1 and s2["tokens"] == 5000, f"失败调用计费错误: {s2}"
    print("  [22/34] 成本计数累加    OK")

    # 23) 跨月分开算（design/05 §2）：相邻两月的用量与费用互不混算
    with tempfile.TemporaryDirectory() as td:
        tracker = CostTracker(_Path(td) / "data" / "cost.jsonl", prices={"*": 0.002})
        ts_nov = datetime(2026, 11, 30, 23, 59, 0)
        ts_dec = datetime(2026, 12, 1, 0, 1, 0)
        tracker.record("deepseek", "deepseek-chat", "api",
                       tokens_in=1000, tokens_out=0, ts=ts_nov)
        tracker.record("deepseek", "deepseek-chat", "api",
                       tokens_in=1000, tokens_out=0, ts=ts_dec)
        nov = tracker.month_summary("2026-11")
        dec = tracker.month_summary("2026-12")
        assert nov["api_calls"] == 1 and dec["api_calls"] == 1, \
            f"跨月未分开算: nov={nov}, dec={dec}"
        assert abs(nov["cost_yuan"] - 0.002) < 1e-9
        assert abs(dec["cost_yuan"] - 0.002) < 1e-9
        assert nov["tokens"] == 1000 and dec["tokens"] == 1000, "跨月 token 混算"
    print("  [23/34] 跨月分开算      OK")

    # 24) 阈值告警触发点（design/05 §3 修正临界点）：80% 预警、超额按动作告警/阻断
    with tempfile.TemporaryDirectory() as td:
        audit24 = AuditLogger(_Path(td) / "data" / "audit.log.jsonl")
        tracker = CostTracker(_Path(td) / "data" / "cost.jsonl",
                              prices={"*": 0.0}, monthly_limit=10,
                              action="warn", audit=audit24)
        ts24 = datetime(2026, 12, 2)
        for _ in range(7):
            tracker.record("deepseek", "m", "api", ok=True, ts=ts24)
            assert not tracker.check_limit()[0], "80% 之前不应告警/阻断"
        assert not tracker.threshold_state()["warn_zone"], "7 次未达 80%，不应进告警区"
        # 第 8 次（=80%）：放行，但进入告警区并写审计 cost_alert
        tracker.record("deepseek", "m", "api", ok=True, ts=ts24)
        blocked, _ = tracker.check_limit()
        assert not blocked and tracker.threshold_state()["warn_zone"], \
            "用量达 80% 应进入告警区但不阻断"
        alerts = [r for r in audit24.read_all() if r["event"] == "cost_alert"]
        assert alerts, "告警区应写审计 cost_alert"
        # 继续用到超额：warn 模式不阻断，只继续告警
        for _ in range(2):
            tracker.record("deepseek", "m", "api", ok=True, ts=ts24)
            assert not tracker.check_limit()[0], "warn 模式超额不应阻断"
        assert tracker.threshold_state()["over_limit"], "10 次后应超额"
        # block 模式：超额即拒（新 tracker 实例指向同一个月账本）
        tracker_block = CostTracker(_Path(td) / "data" / "cost_block.jsonl",
                                    prices={"*": 0.0}, monthly_limit=2,
                                    action="block", audit=audit24)
        tracker_block.record("deepseek", "m", "api", ok=True,
                             ts=datetime(2026, 12, 2))
        tracker_block.record("deepseek", "m", "api", ok=True,
                             ts=datetime(2026, 12, 2))
        blocked, msg = tracker_block.check_limit()
        assert blocked and "阻断" in msg, f"block 模式超额应拦截: {blocked}, {msg}"
        alerts2 = [r for r in audit24.read_all() if r["event"] == "cost_alert"]
        assert len(alerts2) > len(alerts), "超额拦截应再次写审计 cost_alert"
        # 默认告警线 = design/05 修正后的保守临界点 2786
        assert DEFAULT_MONTHLY_LIMIT == 2786, \
            f"默认告警线应按 design/05 修正临界点 2786: {DEFAULT_MONTHLY_LIMIT}"
    print("  [24/34] 阈值告警触发点  OK")

    # 25) 单价走配置（COST_PRICE_*_PER_1K 环境变量），不写死在代码里
    saved_price = os.environ.pop("COST_PRICE_PER_1K", None)
    saved_ds = os.environ.pop("COST_PRICE_DEEPSEEK_PER_1K", None)
    saved_limit = os.environ.pop("COST_MONTHLY_LIMIT", None)
    saved_action = os.environ.pop("COST_LIMIT_ACTION", None)
    try:
        os.environ["COST_PRICE_PER_1K"] = "0.01"
        os.environ["COST_PRICE_DEEPSEEK_PER_1K"] = "0.003"
        os.environ["COST_MONTHLY_LIMIT"] = "123"
        os.environ["COST_LIMIT_ACTION"] = "block"
        from .cost import reset_tracker

        reset_tracker()
        with tempfile.TemporaryDirectory() as td:
            from .cost import default_cost_path

            tracker = CostTracker.from_env(_Path(td) / "data" / "cost.jsonl")
            assert tracker.price_for("doubao") == 0.01, "通用单价应来自环境变量"
            assert tracker.price_for("deepseek") == 0.003, "按适配器单价应来自环境变量"
            assert tracker.monthly_limit == 123 and tracker.action == "block", \
                f"告警线/动作应来自环境变量: {tracker.monthly_limit}, {tracker.action}"
            rec = tracker.record("deepseek", "m", "api", tokens_in=1000,
                                 tokens_out=0, ts=datetime(2026, 12, 3))
            assert abs(rec["cost_yuan"] - 0.003) < 1e-9, \
                f"按适配器单价计费错误: {rec['cost_yuan']}"
            rec2 = tracker.record("doubao", "m", "api", tokens_in=1000,
                                  tokens_out=0, ts=datetime(2026, 12, 3))
            assert abs(rec2["cost_yuan"] - 0.01) < 1e-9, \
                f"通用单价计费错误: {rec2['cost_yuan']}"
    finally:
        for name, value in (("COST_PRICE_PER_1K", saved_price),
                            ("COST_PRICE_DEEPSEEK_PER_1K", saved_ds),
                            ("COST_MONTHLY_LIMIT", saved_limit),
                            ("COST_LIMIT_ACTION", saved_action)):
            if value is not None:
                os.environ[name] = value
            else:
                os.environ.pop(name, None)
        reset_tracker()
    print("  [25/34] 单价走配置      OK")

    # ===== 以下为常驻运行器用例（任务 2026-12-16-workbuddy-resident-runner）=====

    # 26) 单轮异常不死进程：run_once 抛异常只影响本轮（审计 runner_error），
    #     下一轮恢复成功后连续失败清零
    from .resident import ResidentRunner

    class _BoomHub:
        """第 1 次 run_once 抛异常、之后成功的模拟 hub。"""

        def __init__(self):
            self.calls = 0

        def run_once(self, max_concurrent: int = 3):
            self.calls += 1
            if self.calls == 1:
                raise RuntimeError("模拟单轮崩溃")
            return []

    with tempfile.TemporaryDirectory() as td:
        boom = _BoomHub()
        runner = ResidentRunner(
            boom, base_interval=1,
            audit=AuditLogger(_Path(td) / "data" / "audit.log.jsonl"),
            heartbeat_path=_Path(td) / "data" / "heartbeat.json",
        )
        s1 = runner.run_cycle()
        assert s1 == "failed" and runner.consecutive_failures == 1, \
            f"单轮异常应记为失败但进程不死: {s1}, {runner.consecutive_failures}"
        assert boom.calls == 1, "异常后应继续存活"
        events26 = {r["event"] for r in runner.audit.read_all()}
        assert "runner_error" in events26, f"单轮异常应写审计 runner_error: {events26}"
        assert "模拟单轮崩溃" in (runner.audit.read_all()[-1].get("detail", "")), \
            "审计 detail 应含错误摘要"
        s2 = runner.run_cycle()
        assert s2 == "ok" and runner.consecutive_failures == 0, \
            f"恢复成功后连续失败应清零: {s2}, {runner.consecutive_failures}"
        assert runner.last_success_at is not None, "成功时间应更新"
    print("  [26/34] 单轮异常不死    OK")

    # 27) 退避节流：连续失败指数退避（base×2^n），封顶 backoff_cap；成功后回到基间隔
    with tempfile.TemporaryDirectory() as td:
        runner = ResidentRunner(_BoomHub(), base_interval=10, backoff_cap=60,
                                heartbeat_path=_Path(td) / "data" / "heartbeat.json")
        assert runner.next_delay() == 10, f"基间隔应原样返回: {runner.next_delay()}"
        runner.consecutive_failures = 1
        assert runner.next_delay() == 20, f"1 次失败应退避 20s: {runner.next_delay()}"
        runner.consecutive_failures = 3
        assert runner.next_delay() == 60, f"2^3×10=80 应被上限 60 封顶: {runner.next_delay()}"
        runner.consecutive_failures = 20
        assert runner.next_delay() == 60, f"极端失败次数也应封顶 60: {runner.next_delay()}"
        runner.consecutive_failures = 0
        assert runner.next_delay() == 10, "失败清零后应回到基间隔"
        # 走真实 run_cycle 路径验证失败计数与退避联动
        s = runner.run_cycle()  # _BoomHub 第 1 次调用失败
        assert s == "failed" and runner.next_delay() == 20, \
            f"run_cycle 失败 1 次后退避应为 20s: {runner.next_delay()}"
    print("  [27/34] 退避节流封顶    OK")

    # 28) 心跳写盘：每轮结束原子写 heartbeat.json，字段完整、可读回、反映真实状态
    with tempfile.TemporaryDirectory() as td:
        hb_path = _Path(td) / "data" / "heartbeat.json"
        boom = _BoomHub()
        runner = ResidentRunner(boom, base_interval=1, audit=None, heartbeat_path=hb_path)
        runner.run_cycle()  # 第 1 次：失败
        hb1 = ResidentRunner.read_heartbeat(hb_path)
        assert hb1 is not None, "心跳文件应已写盘"
        assert hb1["status"] == "failed" and hb1["consecutive_failures"] == 1, \
            f"心跳应反映失败状态: {hb1['status']}, {hb1['consecutive_failures']}"
        assert isinstance(hb1["pid"], int) and hb1["last_run_at"], "心跳应含 pid 与 last_run_at"
        assert hb1["queue_depth"] == 0, f"无队列时深度应为 0: {hb1['queue_depth']}"
        assert "next_run_in_seconds" in hb1, "心跳应含下次运行延迟"
        runner.run_cycle()  # 第 2 次：成功
        hb2 = ResidentRunner.read_heartbeat(hb_path)
        assert hb2["status"] == "ok" and hb2["consecutive_failures"] == 0, \
            f"心跳应反映恢复: {hb2['status']}"
        assert hb2["last_success_at"], "成功后 last_success_at 应非空"
        assert hb2["last_error"] == "", "成功后 last_error 应清空"
        # 损坏/缺失容错
        hb_path.write_text("{broken json", encoding="utf-8")
        assert ResidentRunner.read_heartbeat(hb_path) is None, "损坏心跳应返回 None"
        assert ResidentRunner.read_heartbeat(_Path(td) / "nope.json") is None, \
            "缺失心跳应返回 None"
    print("  [28/34] 心跳写盘+读回  OK")

    # ===== 以下为 v0.2 六项遗留核查修复用例（任务 2026-12-16-workbuddy-v02-fixes-audit）=====

    # 29) 第 1 项：REVIEW_MIN_SCORE 接线（review() 用配置阈值，不再写死 24）
    from .reviewer import get_pass_score, normalize_scores, review as do_review

    saved_score = os.environ.pop("REVIEW_MIN_SCORE", None)
    try:
        assert get_pass_score() == 24, "未配置时阈值应回落默认 24"

        class _ScoreAdapter:
            name = "scoretest"

            def run(self, prompt: str) -> AdapterResult:
                return AdapterResult(
                    text='{"scores":{"完成度":9},"total":30,"comment":"ok"}',
                    ok=True, mode="api",
                )

        reg29 = build_registry()
        reg29.register(_ScoreAdapter())  # type: ignore[arg-type]
        os.environ["REVIEW_MIN_SCORE"] = "35"
        assert get_pass_score() == 35, "环境变量阈值应生效"
        assert do_review(reg29, "scoretest", "任务", "产出")["verdict"] == "REVIEW", \
            "总分 30 < 阈值 35 应判 REVIEW"
        os.environ["REVIEW_MIN_SCORE"] = "20"
        assert do_review(reg29, "scoretest", "任务", "产出")["verdict"] == "PASS", \
            "总分 30 >= 阈值 20 应判 PASS"
        os.environ["REVIEW_MIN_SCORE"] = "not-a-number"
        assert get_pass_score() == 24, "非法阈值应回落默认 24"
    finally:
        if saved_score is not None:
            os.environ["REVIEW_MIN_SCORE"] = saved_score
        else:
            os.environ.pop("REVIEW_MIN_SCORE", None)
    print("  [29/34] 评审阈值接线    OK")

    # 30) 第 2 项：scores 非 dict 不崩溃（normalize_scores + render_review_md 双层保护）
    assert normalize_scores(["bad", "list"]) == {}, "list 应规整为空 dict"
    assert normalize_scores(None) == {} and normalize_scores("oops") == {}, \
        "None/str 应规整为空 dict"
    assert normalize_scores({"完成度": "9", "正确性": None, "质量": True}) == {"完成度": 9}, \
        "数字字符串保留、None/bool 丢弃"
    md30 = render_review_md(
        {"scores": ["bad"], "verdict": "PASS", "total": 30, "reviewer": "x", "mode": "api"},
        "类型保护测试",
    )
    assert md30.startswith("**VERDICT: PASS**") and "总分 30 / 40" in md30, \
        "scores 非 dict 时评审渲染不应崩溃"
    print("  [30/34] 分数字段类型保护 OK")

    # 31) 第 3 项：坏任务文件只影响自己，不拖垮整轮 poll
    with tempfile.TemporaryDirectory() as td:
        root31 = _Path(td)
        (root31 / "tasks").mkdir()
        (root31 / "results").mkdir()
        (root31 / "tasks" / "good.md").write_text(
            "# 任务：正常\n- 指派给：nosuchadapter\n## 任务内容\n内容\n", encoding="utf-8")
        (root31 / "tasks" / "bad.md").write_bytes(b"# \xff\xfe invalid utf-8 task")
        hub31 = Hub(Config(repo_path=root31, auto_pull=False, auto_commit=False,
                           auto_push=False, reviewer="none"), build_registry())
        tasks31 = hub31.scan_tasks()
        assert [t.path.stem for t in tasks31] == ["good"], \
            f"坏任务文件应被跳过: {[t.path.stem for t in tasks31]}"
        s31 = hub31.run_once()
        assert len(s31) == 1 and s31[0]["status"] == "no_adapter", \
            f"整轮不应因坏文件崩溃: {s31}"
    print("  [31/34] 坏任务隔离      OK")

    # 32) 第 4 项：未装 python-dotenv 时内置解析 .env（不静默忽略）
    with tempfile.TemporaryDirectory() as td:
        env32 = {"KEEP": "original"}
        path32 = _Path(td) / ".env"
        path32.write_text(
            "# 注释\nSELFTEST_A=1\nexport SELFTEST_B=\"two words\"\n"
            "KEEP=changed\nINVALID LINE\nSELFTEST_C='three'\n",
            encoding="utf-8",
        )
        n32 = _parse_dotenv_file(path32, env=env32)
        assert n32 == 3, f"应加载 3 项有效配置: {n32}"
        assert env32 == {"KEEP": "original", "SELFTEST_A": "1",
                         "SELFTEST_B": "two words", "SELFTEST_C": "three"}, \
            f"解析结果错误: {env32}"
        env32b = {"KEEP": "original"}
        _parse_dotenv_file(path32, env=env32b, override=True)
        assert env32b["KEEP"] == "changed", "override=True 时应覆盖已有值"
        assert _load_dotenv.__doc__ and "内置" in _load_dotenv.__doc__, \
            "_load_dotenv 应说明内置兜底行为"
    print("  [32/34] dotenv 内置兜底 OK")

    # 33) 第 5 项：.env.example 覆盖代码实际读取的全部配置项
    project_dir = _Path(__file__).resolve().parent.parent
    example33 = (project_dir / ".env.example").read_text(encoding="utf-8")
    expected_keys = (
        "HUB_REPO_PATH", "AUTO_PULL", "AUTO_COMMIT", "AUTO_PUSH", "REVIEWER",
        "REVIEW_MIN_SCORE", "IDEMPOTENCY_ENABLED", "QUEUE_ENABLED",
        "HUB_WEBHOOK_SECRET", "HUB_WEBHOOK_SECRET_PREVIOUS",
        "COST_MONTHLY_LIMIT", "COST_LIMIT_ACTION", "COST_PRICE_PER_1K",
        "DEEPSEEK_API_KEY", "DEEPSEEK_BASE_URL", "DEEPSEEK_MODEL",
        "ARK_API_KEY", "ARK_BASE_URL", "ARK_MODEL",
        "OPENAI_API_KEY", "OPENAI_BASE_URL", "OPENAI_MODEL",
    )
    missing33 = [k for k in expected_keys if f"{k}=" not in example33]
    assert not missing33, f".env.example 缺少配置项: {missing33}"
    assert "REVIEW_MIN_SCORE" in (project_dir / "agenthub" / "reviewer.py").read_text(
        encoding="utf-8"), "REVIEW_MIN_SCORE 应已在代码中接线"
    print("  [33/34] 环境配置对齐    OK")

    # 34) 第 6 项：requirements.txt 注释规范（无被注释掉的双 # 依赖行）
    req34 = (project_dir / "requirements.txt").read_text(encoding="utf-8")
    bad_lines = [ln for ln in req34.splitlines()
                 if re.match(r"^#\s*[A-Za-z0-9_.-]+[<>=!~]", ln.strip())]
    assert not bad_lines, f"requirements.txt 仍有注释掉的依赖行: {bad_lines}"
    assert "python-dotenv" in req34 and "内置" in req34, \
        "requirements.txt 应说明内置兜底与可选依赖安装方式"
    print("  [34/34] 依赖注释规范    OK")

    # 35) 启动脚本 %VAR% 闭合检查（P1-5：防止 cd /d "%HUB_DIR" 漏 % 的 typo 再溜过去）
    scripts_dir = project_dir.parent / "scripts"
    cmd_files = sorted(scripts_dir.glob("*.cmd")) if scripts_dir.exists() else []
    assert cmd_files, "scripts/ 下应至少有 start-resident.cmd 可供自检"
    for cmd_file in cmd_files:
        text35 = cmd_file.read_text(encoding="utf-8", errors="replace")
        # 形如 %VAR" 或 %VAR 紧跟引号/空白/行尾（应为 %VAR%）：抓未闭合的变量引用
        # 排除批处理 for-loop 的 %%I / %%I 引用；单独未闭合的 %VAR 仍会被抓。
        unclosed = re.findall(r"(?<!%)%[A-Za-z_][A-Za-z0-9_]*(?=[\"'\s]|$)", text35)
        assert not unclosed, \
            f"{cmd_file.name} 存在未闭合的 %VAR（漏尾部 %）: {unclosed[:5]}"
    print("  [35/36] 启动脚本 %VAR% 闭合 OK")

    # 36) 启动脚本关键命令存在（cd 切目录 + python -m agenthub.main）
    starter = scripts_dir / "start-resident.cmd"
    assert starter.exists(), "缺 scripts/start-resident.cmd"
    starter_txt = starter.read_text(encoding="utf-8", errors="replace")
    low36 = starter_txt.lower()
    assert "cd /d" in low36, "start-resident.cmd 应含 cd /d 切换到 agent-hub"
    assert "%hub_dir%" in low36, "cd /d 的目标应为 %HUB_DIR%"
    assert "python -m agenthub.main" in low36, "应含 python -m agenthub.main 启动命令"
    assert "goto" in low36, "应含崩溃重启循环（goto）"
    assert "rem " in low36 or "@echo off" in low36, "脚本应有基本批处理结构"
    print("  [36/36] 启动脚本关键命令   OK")

    # 37) 认领感知扫描：他人活跃锁跳过，自己的锁/过期锁/无锁正常，坏锁 fail closed
    import json as _json

    with tempfile.TemporaryDirectory() as td:
        root37 = _Path(td)
        tasks37_dir = root37 / "tasks"
        tasks37_dir.mkdir()
        (root37 / "results").mkdir()
        stems37 = ("other-active", "own-active", "expired", "no-lock", "bad-lock")
        for stem in stems37:
            (tasks37_dir / f"{stem}.md").write_text(
                f"# 任务：{stem}\n- 指派给：deepseek\n## 任务内容\n内容\n", encoding="utf-8")

        def _write_lock37(stem: str, worker: str, expires: str) -> None:
            (tasks37_dir / f"{stem}.claim.json").write_text(
                _json.dumps({"version": 1, "task": stem, "worker": worker,
                             "created_at": "2026-01-01T00:00:00Z", "expires_at": expires,
                             "ttl_seconds": 7200}, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8")

        _write_lock37("other-active", "workbuddy", "2999-01-01T00:00:00Z")
        _write_lock37("own-active", "doubao", "2999-01-01T00:00:00Z")
        _write_lock37("expired", "workbuddy", "2000-01-01T00:00:00Z")
        (tasks37_dir / "bad-lock.claim.json").write_text("{bad json", encoding="utf-8")
        locks_before37 = {p.name: p.read_bytes() for p in tasks37_dir.glob("*.claim.json")}
        hub37 = Hub(Config(repo_path=root37, auto_pull=False, auto_commit=False,
                           auto_push=False, reviewer="none"), build_registry())
        scanned37 = hub37.scan_tasks(worker="doubao")
        by_stem37 = {t.path.stem: t for t in scanned37}
        assert set(by_stem37) == {"own-active", "expired", "no-lock"}, \
            f"他人活跃锁/坏锁应跳过，自己的锁/过期锁/无锁应保留: {set(by_stem37)}"
        own37 = by_stem37["own-active"]
        assert own37.claimed and own37.claimed_by == "doubao" and own37.claim_status == "own"
        assert own37.claim_expires_at == "2999-01-01T00:00:00Z"
        expired37 = by_stem37["expired"]
        assert not expired37.claimed and expired37.claim_status == "expired"
        none37 = by_stem37["no-lock"]
        assert not none37.claimed and none37.claim_status == "none"
        anonymous37 = hub37.scan_tasks(worker="")
        assert {t.path.stem for t in anonymous37} == {"expired", "no-lock"}, \
            "未配置执行者时，所有活跃锁都必须按他人处理"
        locks_after37 = {p.name: p.read_bytes() for p in tasks37_dir.glob("*.claim.json")}
        assert locks_after37 == locks_before37, "scan_tasks 不得创建、续期、改写或删除锁文件"

        saved_worker37 = os.environ.get("HUB_WORKER")
        os.environ["HUB_WORKER"] = "doubao"
        try:
            env_scan37 = hub37.scan_tasks()
        finally:
            if saved_worker37 is None:
                os.environ.pop("HUB_WORKER", None)
            else:
                os.environ["HUB_WORKER"] = saved_worker37
        assert "own-active" in {t.path.stem for t in env_scan37}, \
            "scan_tasks() 默认应读取 HUB_WORKER 识别自己的锁"
    print("  [37/37] 认领感知扫描     OK")

    # 38) front-matter 状态感知：done/cancelled 跳过，旧任务/open/未知状态保留
    with tempfile.TemporaryDirectory() as td:
        root38 = _Path(td)
        tasks38_dir = root38 / "tasks"
        tasks38_dir.mkdir()
        (root38 / "results").mkdir()
        body38 = "- 指派给：deepseek\n## 任务内容\n内容\n"
        texts38 = {
            "done": f"---\nstatus: done\n---\n# 任务：done\n{body38}",
            "cancelled": f"---\nstatus: cancelled\n---\n# 任务：cancelled\n{body38}",
            "legacy": f"# 任务：legacy\n{body38}status: done\n",  # 正文 status 不是头部
            "open": f"---\nstatus: open\n---\n# 任务：open\n{body38}",
            "unknown": f"---\nstatus: in_progress\n---\n# 任务：unknown\n{body38}",
            "open-other-lock": f"---\nstatus: open\n---\n# 任务：open-other-lock\n{body38}",
        }
        for stem, text in texts38.items():
            (tasks38_dir / f"{stem}.md").write_text(text, encoding="utf-8")
        assert parse_task(tasks38_dir / "done.md").task_status == "done"
        assert parse_task(tasks38_dir / "cancelled.md").task_status == "cancelled"
        assert parse_task(tasks38_dir / "legacy.md").task_status == "open"
        assert parse_task(tasks38_dir / "open.md").task_status == "open"
        assert parse_task(tasks38_dir / "unknown.md").task_status == "in_progress"
        (tasks38_dir / "open-other-lock.claim.json").write_text(
            _json.dumps({"version": 1, "task": "open-other-lock", "worker": "workbuddy",
                         "created_at": "2026-01-01T00:00:00Z",
                         "expires_at": "2999-01-01T00:00:00Z", "ttl_seconds": 7200},
                        ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        hub38 = Hub(Config(repo_path=root38, auto_pull=False, auto_commit=False,
                           auto_push=False, reviewer="none"), build_registry())
        scanned38 = hub38.scan_tasks(worker="doubao")
        by_stem38 = {t.path.stem: t for t in scanned38}
        assert set(by_stem38) == {"legacy", "open", "unknown"}, \
            f"done/cancelled 和 open+他人锁应跳过，其余应保留: {set(by_stem38)}"
        assert by_stem38["legacy"].task_status == "open"
        assert by_stem38["open"].task_status == "open"
        assert by_stem38["unknown"].task_status == "in_progress"
    print("  [38/38] front-matter 状态扫描 OK")

    # 39) front-matter 引号+注释组合，以及 done 跳过的 task_skipped 审计
    from .hub import _front_matter_status

    with tempfile.TemporaryDirectory() as td:
        root39 = _Path(td)
        tasks39_dir = root39 / "tasks"
        tasks39_dir.mkdir()
        (root39 / "results").mkdir()
        body39 = "- 指派给：deepseek\n## 任务内容\n内容\n"
        texts39 = {
            "quoted-done-comment": '"done" # comment',
            "quoted-cancelled-comment": "'cancelled'  # x",
            "plain-done": "done",
            "quoted-done": '"done"',
            "plain-done-comment": "done # x",
            "open-comment": "open # keep",
        }
        for stem, status in texts39.items():
            (tasks39_dir / f"{stem}.md").write_text(
                f"---\nstatus: {status}\n---\n# 任务：{stem}\n{body39}", encoding="utf-8")
        assert _front_matter_status((tasks39_dir / "quoted-done-comment.md").read_text(encoding="utf-8")) == "done"
        assert _front_matter_status((tasks39_dir / "quoted-cancelled-comment.md").read_text(encoding="utf-8")) == "cancelled"
        assert parse_task(tasks39_dir / "quoted-done.md").task_status == "done"
        assert parse_task(tasks39_dir / "plain-done-comment.md").task_status == "done"

        hub39 = Hub(Config(repo_path=root39, auto_pull=False, auto_commit=False,
                           auto_push=False, reviewer="none"), build_registry())
        hub39._audit = AuditLogger(root39 / "data" / "audit.log.jsonl")
        scanned39 = hub39.scan_tasks(worker="doubao")
        assert {t.path.stem for t in scanned39} == {"open-comment"}, \
            f"引号+注释的终态应跳过，open+注释应保留: {[t.path.stem for t in scanned39]}"
        assert scanned39[0].task_status == "open"
        assert "task_skipped" in EVENTS, "task_skipped 必须登记在审计事件枚举中"
        skipped39 = {r.get("task_id") for r in hub39.audit.read_all()
                     if r.get("event") == "task_skipped"}
        assert skipped39 == {"quoted-done-comment", "quoted-cancelled-comment",
                             "plain-done", "quoted-done", "plain-done-comment"}, \
            f"done/cancelled 扫描跳过必须写 task_skipped 审计: {skipped39}"
    print("  [39/39] 状态解析与审计补片 OK")

    # 40) 重复 front-matter 只取首块并告警，普通正文分隔线不误报
    import contextlib as _contextlib
    import io as _io

    with tempfile.TemporaryDirectory() as td:
        root40 = _Path(td)
        tasks40_dir = root40 / "tasks"
        tasks40_dir.mkdir()
        (root40 / "results").mkdir()
        body40 = "- 指派给：deepseek\n## 任务内容\n内容\n"
        texts40 = {
            "single": f"---\nstatus: done\n---\n# 任务：single\n{body40}",
            "done-first": f"---\nstatus: done\n---\n# 任务：done-first\n{body40}"
                          f"---\nstatus: open\ndepends_on: should-not-load\n---\n",
            "open-first": f"---\nstatus: open\n---\n# 任务：open-first\n{body40}"
                          f"---\nstatus: done\n---\n",
            "missing-status": f"---\nassignee: doubao\n---\n# 任务：missing-status\n{body40}"
                              f"---\nstatus: done\n---\n",
            "separators": f"---\nstatus: open\n---\n# 任务：separators\n{body40}"
                          f"---\n普通分隔线，不是字段\n---\n",
        }
        for stem, text in texts40.items():
            (tasks40_dir / f"{stem}.md").write_text(text, encoding="utf-8")

        def _parse40(stem: str):
            warning = _io.StringIO()
            with _contextlib.redirect_stderr(warning):
                task = parse_task(tasks40_dir / f"{stem}.md")
            return task, warning.getvalue()

        single40, warning_single40 = _parse40("single")
        assert single40.task_status == "done" and not warning_single40
        done_first40, warning_done40 = _parse40("done-first")
        assert done_first40.task_status == "done" and "额外 front-matter" in warning_done40
        assert done_first40.depends_on == [], "后续样块不得参与 depends_on 字段解析"
        assert "should-not-load" in done_first40.content, "额外样块仍只作为正文保留"
        open_first40, warning_open40 = _parse40("open-first")
        assert open_first40.task_status == "open" and "额外 front-matter" in warning_open40
        missing40, warning_missing40 = _parse40("missing-status")
        assert missing40.task_status == "open" and "额外 front-matter" in warning_missing40
        separators40, warning_separators40 = _parse40("separators")
        assert separators40.task_status == "open" and not warning_separators40
        assert "普通分隔线" in separators40.content

        hub40 = Hub(Config(repo_path=root40, auto_pull=False, auto_commit=False,
                           auto_push=False, reviewer="none"), build_registry())
        hub40._audit = AuditLogger(root40 / "data" / "audit.log.jsonl")
        scanned40 = hub40.scan_tasks(worker="doubao")
        assert {t.path.stem for t in scanned40} == {"open-first", "missing-status", "separators"}, \
            f"双块状态只能由首块决定: {[t.path.stem for t in scanned40]}"
    print("  [40/40] 重复 front-matter 防护 OK")

    # 41) 解析失败按内容哈希留档：原文/错误/路径/时间齐备，重扫幂等
    import hashlib as _hashlib

    with tempfile.TemporaryDirectory() as td:
        root41 = _Path(td)
        tasks41_dir = root41 / "tasks"
        tasks41_dir.mkdir()
        (root41 / "results").mkdir()
        bad_bytes41 = b"\xff\xfe\x00bad task"
        (tasks41_dir / "bad.md").write_bytes(bad_bytes41)
        (tasks41_dir / "normal.md").write_text(
            "# 任务：normal\n- 指派给：deepseek\n## 任务内容\n正常内容\n", encoding="utf-8")
        hub41 = Hub(Config(repo_path=root41, auto_pull=False, auto_commit=False,
                           auto_push=False, reviewer="none"), build_registry())
        hub41._audit = AuditLogger(root41 / "data" / "audit.log.jsonl")

        scanned41_first = hub41.scan_tasks(worker="doubao")
        assert [t.path.stem for t in scanned41_first] == ["normal"], "正常任务不得受坏任务影响"
        digest41 = _hashlib.sha256(bad_bytes41).hexdigest()
        failures41_dir = root41 / "results" / "failures"
        archive41 = failures41_dir / f"bad.{digest41[:8]}.failed.md"
        assert archive41.exists(), f"解析失败留档不存在: {archive41}"
        assert [p.name for p in failures41_dir.iterdir()] == [archive41.name], \
            "正常任务不得产生多余 failures 文件"
        archive_text41 = archive41.read_text(encoding="utf-8")
        assert "tasks/bad.md" in archive_text41 and "留档时间：" in archive_text41
        assert digest41 in archive_text41 and "UnicodeDecodeError" in archive_text41
        assert "\\xff\\xfe" in archive_text41 and "bad task" in archive_text41
        archive_events41 = [r for r in hub41.audit.read_all()
                            if r.get("event") == "parse_failure_archive"]
        assert len(archive_events41) == 1, f"首次留档应登记一次审计: {archive_events41}"
        assert archive_events41[0].get("task_id") == "bad"
        assert archive41.name in archive_events41[0].get("detail", "")
        first_archive_hash41 = _hashlib.sha256(archive41.read_bytes()).hexdigest()
        first_archive_mtime41 = archive41.stat().st_mtime_ns

        scanned41_second = hub41.scan_tasks(worker="doubao")
        assert [t.path.stem for t in scanned41_second] == ["normal"]
        assert [p.name for p in failures41_dir.iterdir()] == [archive41.name], "重扫不得新增留档"
        assert _hashlib.sha256(archive41.read_bytes()).hexdigest() == first_archive_hash41
        assert archive41.stat().st_mtime_ns == first_archive_mtime41, "重扫不得改写既有留档"
        archive_events_after41 = [r for r in hub41.audit.read_all()
                                  if r.get("event") == "parse_failure_archive"]
        assert len(archive_events_after41) == 1, "同内容重扫不得重复登记 parse_failure_archive"
    print("  [41/41] 解析失败留档与幂等 OK")

    # 42) 留档同时记录本地时区与 UTC，二者必须表示同一时刻
    from datetime import timezone as _timezone

    with tempfile.TemporaryDirectory() as td:
        root42 = _Path(td)
        (root42 / "tasks").mkdir()
        (root42 / "results").mkdir()
        bad_bytes42 = b"\xff\xfe\x00bad utc task"
        (root42 / "tasks" / "bad42.md").write_bytes(bad_bytes42)
        hub42 = Hub(Config(repo_path=root42, auto_pull=False, auto_commit=False,
                           auto_push=False, reviewer="none"), build_registry())
        hub42._audit = AuditLogger(root42 / "data" / "audit.log.jsonl")
        assert hub42.scan_tasks(worker="doubao") == []
        digest42 = _hashlib.sha256(bad_bytes42).hexdigest()
        archive42 = root42 / "results" / "failures" / f"bad42.{digest42[:8]}.failed.md"
        assert archive42.exists(), "UTC 用例不得改变原有内容哈希文件名"
        archive_text42 = archive42.read_text(encoding="utf-8")
        local_match42 = re.search(r"^- 留档时间：(\S+)$", archive_text42, re.MULTILINE)
        utc_match42 = re.search(r"^- 留档时间\(UTC\)：(\S+Z)$", archive_text42, re.MULTILINE)
        assert local_match42 and utc_match42, f"本地或 UTC 时间戳缺失: {archive_text42}"
        local42 = datetime.fromisoformat(local_match42.group(1))
        utc42 = datetime.fromisoformat(utc_match42.group(1)[:-1] + "+00:00")
        assert local42.utcoffset() is not None, "本地留档时间必须保留时区"
        assert local42.astimezone(_timezone.utc) == utc42, \
            f"UTC 与本地时间不是同一时刻: {local42} / {utc42}"
    print("  [42/42] 留档 UTC 时间对照 OK")

    # ===== 以下为成本看板返工回归用例（豆包交叉评审返工点 1/2/3）=====

    # 43) 畸形 usage 容错（返工点 1）：token 解析失败/负数按 0 记账，
    #     成功调用不逃出 run()、不漏记账
    from .cost import reset_tracker
    from . import cost as _cost_mod
    from .adapters import BaseAdapter as _BaseAdapter

    class _FakeUsageAdapter(_BaseAdapter):
        name = "fake-usage"
        model = "fake-usage-model"

        def __init__(self):
            super().__init__("WB_ST_KEY", "WB_ST_URL", "WB_ST_MODEL",
                             "http://localhost:1", "fake-usage-model")

        def _call_api(self, prompt):
            return "ok", {"prompt_tokens": "bad", "completion_tokens": -3}

    saved_key43 = os.environ.pop("WB_ST_KEY", None)
    saved_limit43 = os.environ.pop("AGENTHUB_COST_LIMIT", None)
    saved_limit43b = os.environ.pop("COST_MONTHLY_LIMIT", None)
    try:
        os.environ["WB_ST_KEY"] = "test-key"
        reset_tracker()
        with tempfile.TemporaryDirectory() as td:
            tracker43 = CostTracker(_Path(td) / "data" / "cost.jsonl",
                                    prices={"*": 0.0}, monthly_limit=1000)
            _cost_mod._tracker = tracker43
            adapter43 = _FakeUsageAdapter()
            r43 = adapter43.run("hi")
            assert r43.ok and r43.mode == "api", \
                f"畸形 usage 不应让成功调用失败: ok={r43.ok}, mode={r43.mode}"
            assert r43.tokens_in == 0 and r43.tokens_out == 0, \
                f"畸形/负数 token 应按 0 记账: {r43.tokens_in}, {r43.tokens_out}"
            rows43 = tracker43.month_summary("2026-12")
            assert rows43["api_calls"] == 1, f"成功调用必须入账: {rows43}"
            assert rows43["tokens"] == 0, f"畸形 usage 应按 0 token: {rows43}"
    finally:
        reset_tracker()
        if saved_key43 is not None:
            os.environ["WB_ST_KEY"] = saved_key43
        else:
            os.environ.pop("WB_ST_KEY", None)
        for _k, _v in (("AGENTHUB_COST_LIMIT", saved_limit43),
                       ("COST_MONTHLY_LIMIT", saved_limit43b)):
            if _v is not None:
                os.environ[_k] = _v
    print("  [43/47] 畸形 usage 容错记账 OK")

    # 44) block 达线不阻断免费 offline（返工点 2）：无密钥路径先放行，
    #     真实 API 调用仍被拦截
    class _NoKeyAdapter(_BaseAdapter):
        name = "nokey"
        model = "nokey-model"

        def __init__(self):
            super().__init__("WB_NK2_KEY", "WB_NK2_URL", "WB_NK2_MODEL",
                             "http://localhost:1", "nokey-model")

        def _call_api(self, prompt):  # pragma: no cover - 断言不应触发
            raise AssertionError("无密钥替身不应发起网络调用")

    class _HasKeyAdapter(_NoKeyAdapter):
        name = "haskey"

        def _call_api(self, prompt):  # pragma: no cover - 应在调用前被拦截
            raise AssertionError("超额 block 后不应发起网络调用")

    saved_key44 = os.environ.pop("WB_NK2_KEY", None)
    try:
        reset_tracker()
        with tempfile.TemporaryDirectory() as td:
            tracker44 = CostTracker(_Path(td) / "data" / "cost.jsonl",
                                    prices={"*": 0.0}, monthly_limit=1,
                                    action="block")
            _cost_mod._tracker = tracker44
            tracker44.record("x", "m", "api", ok=True,
                             ts=datetime(2026, 12, 17))
            os.environ.pop("WB_NK2_KEY", None)
            r44_off = _NoKeyAdapter().run("hi")
            assert r44_off.ok and r44_off.mode == "offline", \
                f"超额 block 不得阻断免费 offline: mode={r44_off.mode}"
            os.environ["WB_NK2_KEY"] = "test-key"
            r44_api = _HasKeyAdapter().run("hi")
            assert not r44_api.ok and r44_api.mode == "blocked", \
                f"超额 block 应拦截真实 API 调用: mode={r44_api.mode}"
    finally:
        reset_tracker()
        if saved_key44 is not None:
            os.environ["WB_NK2_KEY"] = saved_key44
        else:
            os.environ.pop("WB_NK2_KEY", None)
    print("  [44/47] block 不阻断 offline OK")

    # 45) 账本合法 JSON 但非对象（[]/"x"/5/null）按坏行跳过（返工点 3），
    #     month_summary 不崩、有效记录照常汇总
    with tempfile.TemporaryDirectory() as td:
        tracker45 = CostTracker(_Path(td) / "data" / "cost.jsonl",
                                prices={"*": 0.002})
        tracker45.record("deepseek", "m", "api", tokens_in=1000, tokens_out=0,
                         ts=datetime(2026, 12, 17))
        with tracker45.path.open("a", encoding="utf-8") as fh45:
            fh45.write("[]\n")
            fh45.write('"not-a-dict"\n')
            fh45.write("5\n")
            fh45.write("null\n")
        s45 = tracker45.month_summary("2026-12")
        assert s45["api_calls"] == 1 and s45["tokens"] == 1000, \
            f"非对象行应被跳过、有效记录照常汇总: {s45}"
    print("  [45/47] 账本非对象行容错 OK")

    # 46) block 模式并发预占/提交：20 线程、limit=10，真实 BaseAdapter.run()
    #     路径只允许 10 次进入 API 替身；warn 模式仍允许多次超额调用。
    import threading as _threading
    from concurrent.futures import ThreadPoolExecutor as _ThreadPoolExecutor

    class _RaceAdapter(_BaseAdapter):
        name = "race46"

        def __init__(self):
            super().__init__("COST_RACE46_UNSET_KEY", "COST_RACE46_UNSET_URL",
                             "COST_RACE46_UNSET_MODEL", "http://localhost:1", "race46")
            self._network_lock = _threading.Lock()
            self.network_calls = 0

        @property
        def available(self):
            return True  # 只选择 API 路径；_call_api 是无网络测试替身

        def _call_api(self, prompt):
            with self._network_lock:
                self.network_calls += 1
            return "ok", {"prompt_tokens": 1, "completion_tokens": 1}

    reset_tracker()
    try:
        with tempfile.TemporaryDirectory() as td:
            audit46 = AuditLogger(_Path(td) / "audit46.jsonl")
            tracker46 = CostTracker(_Path(td) / "block.jsonl", prices={"*": 0.0},
                                    monthly_limit=10, action="block", audit=audit46)
            _cost_mod._tracker = tracker46
            adapter46 = _RaceAdapter()
            # block 的真实并发点是 reserve_api / commit_api；同锁预占与提交
            # 保证本用例的并发正确性，无需向已不再经过的 check_limit 注入屏障。
            # 旧实现竞态的确定性复现证据见
            # results/evidence/2026-12-17-cost-block-race-repro.py。
            start46 = _threading.Barrier(20)

            def invoke46(_):
                start46.wait(timeout=10)
                return adapter46.run("race")

            with _ThreadPoolExecutor(max_workers=20) as pool46:
                futures46 = [pool46.submit(invoke46, i) for i in range(20)]
                results46 = [f.result(timeout=15) for f in futures46]
            succeeded46 = sum(r.ok and r.mode == "api" for r in results46)
            blocked46 = sum((not r.ok) and r.mode == "blocked" for r in results46)
            summary46 = tracker46.month_summary()
            assert succeeded46 == 10 and blocked46 == 10, \
                f"block 应仅放行限额内调用: success={succeeded46}, blocked={blocked46}"
            assert adapter46.network_calls == 10, \
                f"网络调用不得超过限额: {adapter46.network_calls}"
            assert summary46["api_calls"] == 10, f"成功入账不得超过限额: {summary46}"
            assert tracker46._reserved_by_month == {}, "完成后不得残留预占"
            alerts46 = [r for r in audit46.read_all() if r.get("event") == "cost_alert"]
            assert alerts46, "并发预占/阻断应在锁外写入 cost_alert，且不得死锁"

            tracker_warn46 = CostTracker(_Path(td) / "warn.jsonl", prices={"*": 0.0},
                                         monthly_limit=1, action="warn")
            _cost_mod._tracker = tracker_warn46
            adapter_warn46 = _RaceAdapter()
            warn_results46 = [adapter_warn46.run("warn") for _ in range(3)]
            assert all(r.ok and r.mode == "api" for r in warn_results46), \
                "warn 模式必须保持只告警、不阻断"
            assert tracker_warn46.month_summary()["api_calls"] == 3, \
                "warn 模式超额成功调用仍应全部入账"
    finally:
        reset_tracker()
    print("  [46/47] block 并发预占与 warn 语义回归 OK")

    # 47) 非 dict usage 容错（返工点 1 补闭环，豆包 N7 独立评审发现）：
    #     usage 为字符串/非空数组/数字时成功调用不逃出 run()、按 0 token 入账
    class _NonDictUsageAdapter(_BaseAdapter):
        name = "nondict-usage"
        model = "nondict-usage-model"

        def __init__(self, usage):
            super().__init__("WB_ST47_KEY", "WB_ST47_URL", "WB_ST47_MODEL",
                             "http://localhost:1", "nondict-usage-model")
            self._usage = usage

        def _call_api(self, prompt):
            return "ok", self._usage

    saved_key47 = os.environ.pop("WB_ST47_KEY", None)
    try:
        os.environ["WB_ST47_KEY"] = "test-key"
        reset_tracker()
        with tempfile.TemporaryDirectory() as td:
            tracker47 = CostTracker(_Path(td) / "data" / "cost.jsonl",
                                    prices={"*": 0.0}, monthly_limit=1000)
            _cost_mod._tracker = tracker47
            for bad_usage47 in ("bad", ["bad"], 42):
                r47 = _NonDictUsageAdapter(bad_usage47).run("hi")
                assert r47.ok and r47.mode == "api", \
                    f"非 dict usage {bad_usage47!r} 不应让成功调用失败: {r47.mode}"
                assert r47.tokens_in == 0 and r47.tokens_out == 0, \
                    f"非 dict usage {bad_usage47!r} 应按 0 token: {r47.tokens_in}/{r47.tokens_out}"
            rows47 = tracker47.month_summary("2026-12")
            assert rows47["api_calls"] == 3, \
                f"三次非 dict usage 成功调用必须全部入账: {rows47}"
            assert rows47["tokens"] == 0, \
                f"非 dict usage 应按 0 token 汇总: {rows47}"
    finally:
        reset_tracker()
        if saved_key47 is not None:
            os.environ["WB_ST47_KEY"] = saved_key47
        else:
            os.environ.pop("WB_ST47_KEY", None)
    print("  [47/47] 非 dict usage 容错记账 OK")

    print("=== 自检通过 47/47 ===")


def main() -> None:
    parser = argparse.ArgumentParser(description="agenthub 多智能体调度网关")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--once", action="store_true", help="执行一次轮询后退出")
    group.add_argument("--poll", action="store_true", help="常驻轮询")
    group.add_argument("--status", action="store_true", help="查看状态")
    group.add_argument("--selftest", action="store_true", help="冒烟自检（不联网不改仓库）")
    parser.add_argument("--interval", type=int, default=300, help="轮询间隔秒数（默认 300）")
    parser.add_argument("--max-concurrent", type=int, default=3,
                        help="DAG 同批并行执行上限（默认 3，design/02 §3）")
    args = parser.parse_args()

    _load_dotenv()

    if args.status:
        cmd_status()
        return
    if args.selftest:
        cmd_selftest()
        return

    # design/01 §0：队列只对常驻形态有意义——poll 模式默认开启，
    # 可用 QUEUE_ENABLED=false 显式关闭；--once（Actions）保持不走队列
    if args.poll and not os.environ.get("QUEUE_ENABLED"):
        os.environ["QUEUE_ENABLED"] = "true"

    hub = Hub(Config.from_env(), build_registry())

    if args.once:
        _run(hub, max_concurrent=args.max_concurrent)
        return

    print(f"[hub] 进入常驻轮询模式，间隔 {args.interval}s。Ctrl+C 退出。")
    if hub.queue is not None:
        print(f"[hub] 文件队列已启用（design/01，仅常驻模式）：{hub.queue.path}")
    # 常驻运行器（任务 2026-12-16-workbuddy-resident-runner）：
    # 单轮异常不死进程、连续失败指数退避（封顶节流）、心跳落盘
    # heartbeat.json、Ctrl+C 干净退出。崩溃自动重启由外层脚本负责
    # （仓库根目录 scripts/start-resident.cmd：退出码 0 不重启，非 0 退避重启）。
    from .resident import ResidentRunner

    runner = ResidentRunner(hub, base_interval=args.interval)
    runner.run_forever(
        max_concurrent=args.max_concurrent,
        pre_run=lambda: _drain_queue(hub, max_concurrent=args.max_concurrent),
    )


def _drain_queue(hub: Hub, max_concurrent: int) -> None:
    """常驻模式队列消费（design/01）。

    事件语义 = "有活要干"的触发信号：dequeue → 立即跑一轮 run_once → ack；
    run_once 异常则事件按退避重回队列（3 次后进死信 queue.dead.jsonl）。
    任务级去重仍由幂等表兜底（design/03），重复触发无副作用。
    队列仅在常驻模式启用（design/01 §0）；Actions 模式 hub.queue 为 None，直接跳过。
    """
    q = hub.queue
    if q is None:
        return
    batch = q.dequeue(limit=8)
    if not batch:
        return
    print(f"[hub] 队列：取到 {len(batch)} 个事件，立即触发一轮处理")
    try:
        hub.run_once(max_concurrent=max_concurrent)
    except Exception as exc:  # noqa: BLE001 - 队列消费必须兜住一切异常，否则事件卡死
        for ev in batch:
            q.retry(ev["id"])
        print(f"[hub] 队列：本轮处理异常（{exc}），{len(batch)} 个事件已按退避重回队列")
        return
    for ev in batch:
        q.ack(ev["id"])


def _run(hub: Hub, max_concurrent: int = 3) -> None:
    print("=" * 60)
    summaries = hub.run_once(max_concurrent=max_concurrent)
    if not summaries:
        print("[hub] tasks/ 中没有任务。")
        return
    print("[hub] 本轮摘要：")
    for s in summaries:
        print(f"  - {s['task']}: {s['status']}"
              + (f" (verdict={s['verdict']}, mode={s['mode']})" if s.get("mode") else ""))


if __name__ == "__main__":
    main()
