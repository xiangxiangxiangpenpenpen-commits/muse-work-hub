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
    print(f"  幂等存储：{'启用（agent-hub/data/idempotency.db，常驻模式）' if cfg.idempotency else '关闭'}")
    from .audit import default_audit_path

    print(f"  审计日志：{default_audit_path()}")
    webhook_current = os.environ.get("HUB_WEBHOOK_SECRET", "").strip()
    webhook_prev = os.environ.get("HUB_WEBHOOK_SECRET_PREVIOUS", "").strip()
    print(f"  Webhook secret：{'已配置' if webhook_current else '未配置'}"
          f"（轮换并存旧 secret：{'已配置' if webhook_prev else '无'}，仅存环境变量）")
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
    print("  [1/18] 任务解析          OK")

    # 2) 评审 JSON 解析（容忍 ```json 包裹）
    sample = (
        '```json\n{"scores":{"完成度":9,"正确性":8,"质量":9,"合规性":9},'
        '"total":35,"verdict":"PASS","comment":"ok"}\n```'
    )
    parsed = _try_parse_json(sample)
    assert parsed and parsed["total"] == 35, "评审 JSON 解析失败"
    print("  [2/18] 评审 JSON 解析    OK")

    # 3) 阈值判定
    assert PASS_SCORE == 24, "PASS_SCORE 阈值异常"
    print("  [3/18] 评审阈值          OK")

    # 4) 评审渲染 + VERDICT 结论头（04 号方案 B 增强项 3）
    md = render_review_md(parsed, "测试任务")
    assert "评审：测试任务" in md and "35 / 40" in md, "评审渲染失败"
    assert md.startswith("**VERDICT: PASS**"), "评审文件缺少 VERDICT 结论头"
    assert parse_verdict_line(md.splitlines()[0]) == ("PASS", 35), "VERDICT 行解析失败"
    print("  [4/18] 评审渲染+VERDICT  OK")

    # 5) 注册表与别名
    reg = build_registry()
    assert reg.get("deepseek-harness") is not None, "别名 deepseek-harness 失效"
    assert reg.get("豆包") is not None, "别名 豆包 失效"
    assert reg.get("no-such-adapter") is None, "未知适配器应返回 None"
    print("  [5/18] 适配器注册表      OK")

    # 6) 配置探测（仓库路径自动发现）
    cfg = Config.from_env()
    assert (cfg.repo_path / "tasks").is_dir(), f"仓库探测失败: {cfg.repo_path}"
    print("  [6/18] 仓库路径探测      OK")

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
    print("  [7/18] 失败重跑+去重    OK")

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
    print("  [8/18] 环依赖报错       OK")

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
    print("  [9/18] 缺失依赖报错     OK")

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
    print("  [10/18] 失败只重跑失败节点 OK")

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
    print("  [11/18] 并行上限        OK")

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
    print("  [12/18] 重复投递去重    OK")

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
    print("  [13/18] claimed 超时回收 OK")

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
    print("  [14/18] DB 不进 git     OK")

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
    print("  [15/18] 审计日志禁止字段 OK")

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
    print("  [16/18] 密钥扫描+R6 合规项 OK")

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
    print("  [17/18] Webhook 签名+轮换+防重放 OK")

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
    print("  [18/18] R1 兜底链+§6 清单 OK")

    print("=== 自检通过 18/18 ===")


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

    hub = Hub(Config.from_env(), build_registry())

    if args.once:
        _run(hub, max_concurrent=args.max_concurrent)
        return

    print(f"[hub] 进入常驻轮询模式，间隔 {args.interval}s。Ctrl+C 退出。")
    try:
        while True:
            _run(hub, max_concurrent=args.max_concurrent)
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\n[hub] 已停止。")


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
