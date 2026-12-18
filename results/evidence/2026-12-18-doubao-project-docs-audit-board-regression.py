#!/usr/bin/env python3
"""看板不得把其它已有任务的结果误认领为复核任务自身成果。"""
from __future__ import annotations

import importlib.util
from pathlib import Path
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("status_board_audit_regression", ROOT / "tools" / "status_board.py")
assert SPEC and SPEC.loader
board = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(board)

with tempfile.TemporaryDirectory(prefix="board-cross-task-") as temp:
    root = Path(temp)
    tasks = root / "tasks"
    results = root / "results"
    tasks.mkdir()
    results.mkdir()
    owner = "2026-12-18-doubao-project-docs-audit"
    reviewer = "2026-12-18-workbuddy-project-docs-verify"
    reference = f"results/{owner}.result.md"
    (tasks / f"{owner}.md").write_text(
        f"# 任务：审计\n指派：doubao\n交付\n- `{reference}`\n", encoding="utf-8")
    (tasks / f"{reviewer}.md").write_text(
        f"# 任务：复核\n指派：workbuddy\n复核输入\n- `{reference}`\n", encoding="utf-8")
    (results / f"{owner}.result.md").write_text("# 审计结果\n", encoding="utf-8")

    old_root, old_tasks, old_results = board.ROOT, board.TASKS_DIR, board.RESULTS_DIR
    try:
        board.ROOT, board.TASKS_DIR, board.RESULTS_DIR = root, tasks, results
        owner_task = board.parse_task(tasks / f"{owner}.md")
        reviewer_task = board.parse_task(tasks / f"{reviewer}.md")
        assert owner_task["explicit_results"] == [reference]
        assert reviewer_task["explicit_results"] == []
        print("[1/3] PASS 本任务自己的结果路径仍被保留")
        print("[2/3] PASS 复核输入不会被误认领为复核任务自己的结果")

        legacy_reference = "results/2026-12-15-legacy-alias.result.md"
        legacy_task = tasks / "2026-12-18-doubao-legacy-alias.md"
        legacy_task.write_text(
            f"# 任务：旧别名\n指派：doubao\n交付\n- `{legacy_reference}`\n", encoding="utf-8")
        parsed_legacy = board.parse_task(legacy_task)
        assert parsed_legacy["explicit_results"] == [legacy_reference]
        print("[3/3] PASS 没有同名任务的旧别名仍保留全文唯一回退")
    finally:
        board.ROOT, board.TASKS_DIR, board.RESULTS_DIR = old_root, old_tasks, old_results

print("看板跨任务引用回归：3/3 PASS")
