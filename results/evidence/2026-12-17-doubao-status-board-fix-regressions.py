"""status_board 三项返工的专项回归；仅写临时目录，不修改仓库任务或结果。"""
from __future__ import annotations

import importlib.util
import tempfile
import traceback
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("status_board_fix", REPO / "tools" / "status_board.py")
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


def evaluate_text(review_text: str) -> dict:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        result = root / "synthetic.result.md"
        review = root / "synthetic.review.md"
        result.write_text("真实交付正文\n", encoding="utf-8")
        review.write_text(review_text, encoding="utf-8")
        task = {
            "stem": "synthetic", "title": "synthetic", "assignee": "doubao",
            "file": "", "header_status": "", "claimed_by": "",
            "cancelled": False, "explicit_results": [],
        }
        return sb.evaluate_task(task, result, review)


def test_1_all_sections_use_latest_fields() -> None:
    text = (
        SELF_39
        + "\n## 独立评审\n" + THIRD_38
        + "\n## 独立评审（Muse）\nVERDICT: PASS · 37 / 40 · 评审人：Muse\n"
        + "\n## 独立评审(Muse)\nVERDICT: PASS · 36 / 40 · 评审人：Muse\n"
    )
    parsed = parse_text(text)["independent"]
    assert (parsed["verdict"], parsed["score"], parsed["reviewer"]) == ("PASS", 36, "Muse"), parsed
    for name, score in (
        ("2026-12-17-doubao-usenv-apply.review.md", 37),
        ("2026-12-17-doubao-usenv-v01-hardening.review.md", 39),
    ):
        real = sb.parse_review(REPO / "results" / name)["independent"]
        assert (real["score"], real["reviewer"]) == (score, "Muse"), (name, real)
    missing_reviewer = text + "\n## 独立评审（Muse）\nVERDICT: PASS · 35 / 40\n"
    latest = parse_text(missing_reviewer)["independent"]
    assert latest["score"] == 35 and latest["reviewer"] == "", latest
    assert evaluate_text(missing_reviewer)["status_key"] != "done"


def test_2_score_bounds_are_enforced() -> None:
    for score in (-1, 41):
        text = SELF_39 + f"\n## 独立评审\nVERDICT: PASS · {score} / 40 · 评审人：第三方\n"
        parsed = parse_text(text)["independent"]
        task = evaluate_text(text)
        assert parsed["verdict"] == "REVIEW" and parsed["score"] == score, parsed
        assert task["status_key"] == "review", task
    for score in (24, 40):
        text = SELF_39 + f"\n## 独立评审\nVERDICT: PASS · {score} / 40 · 评审人：第三方\n"
        assert evaluate_text(text)["status_key"] == "done", score


def test_3_unsectioned_mixed_never_completes() -> None:
    self_first = SELF_39 + "\n" + THIRD_38
    parsed = parse_text(self_first)
    assert parsed["self"]["score"] == 39 and not parsed["independent"]["verdict"], parsed
    assert evaluate_text(self_first)["status_key"] != "done"

    independent_first = THIRD_38 + "\n" + SELF_39
    parsed = parse_text(independent_first)
    assert parsed["mixed_unsectioned"] and parsed["independent"]["score"] == 38, parsed
    assert evaluate_text(independent_first)["status_key"] != "done"

    later_reviewer_only = SELF_39 + "\n\n\n\n\n评审人：第三方\n"
    parsed = parse_text(later_reviewer_only)
    assert parsed["mixed_unsectioned"] and not parsed["independent"]["verdict"], parsed
    assert evaluate_text(later_reviewer_only)["status_key"] != "done"

    assert evaluate_text(THIRD_38)["status_key"] == "done"


def main() -> int:
    tests = [
        test_1_all_sections_use_latest_fields,
        test_2_score_bounds_are_enforced,
        test_3_unsectioned_mixed_never_completes,
    ]
    failures = []
    for number, test in enumerate(tests, 1):
        try:
            test()
        except Exception as exc:
            failures.append(test.__name__)
            print(f"FAIL [{number}/3] {test.__name__}: {type(exc).__name__}: {exc}")
            traceback.print_exc(limit=1)
        else:
            print(f"PASS [{number}/3] {test.__name__}")
    print(f"SUMMARY total=3 passed={3-len(failures)} failed={len(failures)}")
    if failures:
        print("FAILED_CASES " + ", ".join(failures))
        return 1
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
