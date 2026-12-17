"""reviewer_declarations 两处误报返工专项；编号续接 status-board-fix 的 [1/3]–[3/3]。"""
from __future__ import annotations

import importlib.util
import tempfile
import traceback
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("status_board_reviewer_decl", REPO / "tools" / "status_board.py")
assert SPEC and SPEC.loader
sb = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sb)

SELF_39 = "**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)\n"
THIRD_38 = "**VERDICT: PASS** · 总分 38 / 40 · 评审人：第三方\n"
PREVIOUS_FALSE_POSITIVES = (
    "2026-12-16-codex-design.review.md",
    "2026-12-16-doubao-guide-freshness.review.md",
    "2026-12-16-doubao-platform-guide.review.md",
    "2026-12-16-doubao-platform-quickref.review.md",
    "2026-12-16-doubao-status-auto-refresh.review.md",
    "2026-12-16-workbuddy-dag.review.md",
    "2026-12-16-workbuddy-failure-handling.review.md",
    "2026-12-16-workbuddy-file-queue.review.md",
    "2026-12-16-workbuddy-fix-design-docs.review.md",
    "2026-12-16-workbuddy-idempotency.review.md",
    "2026-12-16-workbuddy-resident-runner.review.md",
    "2026-12-16-workbuddy-security-audit.review.md",
    "2026-12-16-workbuddy-v02-enhance.review.md",
    "2026-12-16-workbuddy-v02-fixes-audit.review.md",
    "2026-12-17-doubao-usenv-engine.review.md",
)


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


def test_4_heading_is_not_reviewer_and_real_15_clear() -> None:
    text = "# 评审：实现 DAG 编排（02）\n" + SELF_39
    parsed = parse_text(text)
    assert sb.reviewer_declarations(text) == ["self"], sb.reviewer_declarations(text)
    assert not parsed["mixed_unsectioned"] and parsed["self"]["score"] == 39, parsed
    for name in PREVIOUS_FALSE_POSITIVES:
        real = sb.parse_review(REPO / "results" / name)
        assert not real["mixed_unsectioned"], name
        print(f"REAL_FALSE {name}")
    all_mixed = [path.name for path in (REPO / "results").glob("*.review.md")
                 if sb.parse_review(path)["mixed_unsectioned"]]
    assert not all_mixed, all_mixed
    print(f"REAL_FALSE_SUMMARY {len(PREVIOUS_FALSE_POSITIVES)}/{len(PREVIOUS_FALSE_POSITIVES)}; ALL_REAL_MIXED=0")


def test_5_muse_requires_token_boundary() -> None:
    assert sb.reviewer_declarations("评审：MuseX") != ["Muse"]
    parsed = parse_text("VERDICT: PASS · 39 / 40 · 评审：MuseX\n")
    assert parsed["independent"]["reviewer"] != "Muse", parsed["independent"]
    for valid in ("Muse", "Muse（独立评审）", "muse"):
        text = f"VERDICT: PASS · 39 / 40 · 评审：{valid}\n"
        assert sb.reviewer_kind(text) == "Muse", valid


def test_6_true_unsectioned_mixed_is_still_blocked() -> None:
    for text in (SELF_39 + "\n" + THIRD_38, THIRD_38 + "\n" + SELF_39):
        parsed = parse_text(text)
        assert parsed["mixed_unsectioned"], parsed
        assert evaluate_text(text)["status_key"] != "done"
    assert evaluate_text(THIRD_38)["status_key"] == "done"


def main() -> int:
    tests = [
        test_4_heading_is_not_reviewer_and_real_15_clear,
        test_5_muse_requires_token_boundary,
        test_6_true_unsectioned_mixed_is_still_blocked,
    ]
    failures = []
    for number, test in enumerate(tests, 4):
        try:
            test()
        except Exception as exc:
            failures.append(test.__name__)
            print(f"FAIL [{number}/6] {test.__name__}: {type(exc).__name__}: {exc}")
            traceback.print_exc(limit=1)
        else:
            print(f"PASS [{number}/6] {test.__name__}")
    print(f"SUMMARY total=3 passed={3-len(failures)} failed={len(failures)}")
    if failures:
        print("FAILED_CASES " + ", ".join(failures))
        return 1
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
