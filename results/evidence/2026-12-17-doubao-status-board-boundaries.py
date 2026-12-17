"""status_board 独立边界评审；仅写临时目录，不修改仓库任务、结果或看板。"""
from __future__ import annotations

import importlib.util
import sys
import tempfile
import traceback
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("status_board_review", REPO / "tools" / "status_board.py")
assert SPEC and SPEC.loader
sb = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sb)

SELF_39 = "**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)\n"
THIRD_38 = "**VERDICT: PASS** · 总分 38 / 40 · 评审人：第三方\n"


def parse_text(text: str) -> dict:
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "synthetic.review.md"
        path.write_text(text, encoding="utf-8")
        return sb.parse_review(path)


def evaluate_text(review_text: str, *, result_text: str | None = "真实交付正文\n") -> dict:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        result = None
        review = None
        if result_text is not None:
            result = root / "synthetic.result.md"
            result.write_text(result_text, encoding="utf-8")
            review = root / "synthetic.review.md"
            review.write_text(review_text, encoding="utf-8")
        task = {
            "stem": "synthetic", "title": "synthetic", "assignee": "doubao",
            "file": "", "header_status": "", "claimed_by": "",
            "cancelled": False, "explicit_results": [],
        }
        return sb.evaluate_task(task, result, review)


def assert_review(parsed: dict, *, self_score=None, independent_score=None, independent_reviewer="") -> None:
    assert parsed["self"]["score"] == self_score, parsed["self"]
    assert parsed["independent"]["score"] == independent_score, parsed["independent"]
    assert parsed["independent"]["reviewer"] == independent_reviewer, parsed["independent"]


def test_exact_heading() -> None:
    parsed = parse_text(SELF_39 + "\n## 独立评审\n" + THIRD_38)
    assert_review(parsed, self_score=39, independent_score=38, independent_reviewer="第三方")


def test_suffix_cn_heading() -> None:
    text = SELF_39 + "\n## 独立评审（Muse）\n**VERDICT: PASS** · 总分 37 / 40 · 评审人：Muse\n"
    parsed = parse_text(text)
    assert_review(parsed, self_score=39, independent_score=37, independent_reviewer="Muse")


def test_suffix_ascii_heading() -> None:
    text = SELF_39 + "\n## 独立评审(Muse)\n**VERDICT: PASS** · 总分 36 / 40 · 评审人：Muse\n"
    parsed = parse_text(text)
    assert_review(parsed, self_score=39, independent_score=36, independent_reviewer="Muse")


def test_fallback_independent_only() -> None:
    parsed = parse_text(THIRD_38)
    assert_review(parsed, independent_score=38, independent_reviewer="第三方")


def test_empty_review() -> None:
    parsed = parse_text("")
    assert not parsed["self"]["verdict"] and not parsed["independent"]["verdict"]


def test_placeholder_review() -> None:
    parsed = parse_text("placeholder_invalid: true\n" + SELF_39)
    assert parsed["fallback"] and not parsed["self"]["verdict"] and not parsed["independent"]["verdict"]


def test_prefer_last_verdict_same_reviewer() -> None:
    text = SELF_39 + "\n## 独立评审\n评审人：第三方\nVERDICT: PASS · 30 / 40\nVERDICT: FAIL · 28 / 40\n"
    parsed = parse_text(text)
    assert parsed["independent"]["verdict"] == "FAIL", parsed["independent"]
    assert parsed["independent"]["score"] == 28, parsed["independent"]


def test_low_score_pass_coerced() -> None:
    parsed = parse_text("VERDICT: PASS · 23 / 40 · 评审人：Muse\n")
    assert parsed["independent"]["verdict"] == "REVIEW", parsed["independent"]
    assert parsed["independent"]["score"] == 23


def test_eval_self_pending() -> None:
    assert evaluate_text(SELF_39)["status_key"] == "pending_review"


def test_eval_independent_done() -> None:
    task = evaluate_text(SELF_39 + "\n## 独立评审\n" + THIRD_38)
    assert task["status_key"] == "done", task


def test_eval_low_score_review() -> None:
    text = SELF_39 + "\n## 独立评审\nVERDICT: PASS · 23 / 40 · 评审人：第三方\n"
    assert evaluate_text(text)["status_key"] == "review"


def test_eval_missing_score_structure() -> None:
    text = SELF_39 + "\n## 独立评审\nVERDICT: PASS · 评审人：第三方\n"
    task = evaluate_text(text)
    assert task["status_key"] == "structure" and task["reason"] == "独立评审缺总分", task


def test_eval_invalid_reviewer_pending() -> None:
    text = SELF_39 + "\n## 独立评审\nVERDICT: PASS · 39 / 40 · 评审人：self\n"
    assert evaluate_text(text)["status_key"] == "pending_review"


def test_eval_empty_result_structure() -> None:
    task = evaluate_text(SELF_39, result_text="# 只有标题\n")
    assert task["status_key"] == "structure" and task["reason"] == "结果正文为空", task


def test_eval_missing_result_dispatched() -> None:
    task = evaluate_text("", result_text=None)
    assert task["status_key"] == "dispatched" and task["reason"] == "待结果回写", task


def test_eval_placeholder_void() -> None:
    task = evaluate_text(SELF_39, result_text="placeholder_invalid: true\n作废占位\n")
    assert task["status_key"] == "void", task


def test_eval_missing_independent_verdict_pending() -> None:
    text = SELF_39 + "\n## 独立评审\n评审人：第三方 · 总分 39 / 40 · 结论 PASS\n"
    assert evaluate_text(text)["status_key"] == "pending_review"


def test_real_five_suffix_self_scores() -> None:
    expected = {
        "2026-12-17-doubao-cost-block-race.review.md": (39, 38),
        "2026-12-17-workbuddy-usenv-integration.review.md": (37, 37),
        "2026-12-17-workbuddy-usenv-gui.review.md": (38, 38),
        "2026-12-17-doubao-usenv-v01-hardening.review.md": (38, 39),
        "2026-12-17-doubao-usenv-apply.review.md": (36, 37),
    }
    actual = {}
    for name in expected:
        parsed = sb.parse_review(REPO / "results" / name)
        actual[name] = (parsed["self"]["score"], parsed["independent"]["score"])
    assert actual == expected, actual


def test_multi_sections_reviewer_matches_latest() -> None:
    text = SELF_39 + "\n## 独立评审\n" + THIRD_38 + "\n## 独立评审（Muse）\nVERDICT: PASS · 37 / 40 · 评审人：Muse\n"
    synthetic = parse_text(text)["independent"]
    real_mismatches = []
    for name in ("2026-12-17-doubao-usenv-apply.review.md", "2026-12-17-doubao-usenv-v01-hardening.review.md"):
        parsed = sb.parse_review(REPO / "results" / name)["independent"]
        if parsed["reviewer"] != "Muse":
            real_mismatches.append((name, parsed["reviewer"], parsed["score"]))
    assert synthetic["reviewer"] == "Muse" and not real_mismatches, {
        "synthetic": synthetic, "real_mismatches": real_mismatches,
    }


def test_score_above_40_not_done() -> None:
    text = SELF_39 + "\n## 独立评审\nVERDICT: PASS · 41 / 40 · 评审人：第三方\n"
    task = evaluate_text(text)
    assert task["status_key"] != "done", task


def test_no_heading_mixed_not_done() -> None:
    text = SELF_39 + "\n" + THIRD_38
    parsed = parse_text(text)
    task = evaluate_text(text)
    assert parsed["self"]["verdict"] == "PASS" and not parsed["independent"]["verdict"], parsed
    assert task["status_key"] != "done", task


def main() -> int:
    tests = [
        test_exact_heading,
        test_suffix_cn_heading,
        test_suffix_ascii_heading,
        test_fallback_independent_only,
        test_empty_review,
        test_placeholder_review,
        test_prefer_last_verdict_same_reviewer,
        test_low_score_pass_coerced,
        test_eval_self_pending,
        test_eval_independent_done,
        test_eval_low_score_review,
        test_eval_missing_score_structure,
        test_eval_invalid_reviewer_pending,
        test_eval_empty_result_structure,
        test_eval_missing_result_dispatched,
        test_eval_placeholder_void,
        test_eval_missing_independent_verdict_pending,
        test_real_five_suffix_self_scores,
        test_multi_sections_reviewer_matches_latest,
        test_score_above_40_not_done,
        test_no_heading_mixed_not_done,
    ]
    failures = []
    for test in tests:
        try:
            test()
        except Exception as exc:
            failures.append(test.__name__)
            print(f"FAIL {test.__name__}: {type(exc).__name__}: {exc}")
            traceback.print_exc(limit=1)
        else:
            print(f"PASS {test.__name__}")
    print(f"SUMMARY total={len(tests)} passed={len(tests)-len(failures)} failed={len(failures)}")
    if failures:
        print("FAILED_CASES " + ", ".join(failures))
        return 1
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
