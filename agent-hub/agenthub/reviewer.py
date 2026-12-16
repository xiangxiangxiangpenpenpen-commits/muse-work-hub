"""评审模块。

用评审模型（默认豆包，可切 DeepSeek/Codex）按一套 rubric 给 AI 产出的结果打分，
输出结构化评审文件，供 Muse 或人工快速判断结果是否可用。
"""

from __future__ import annotations

import json
import os
import re

from .adapters import AdapterRegistry

RUBRIC = """请作为质检评审，对下面的【任务】与【产出】打分并给出结论。

评分维度（每项 0-10 分）：
1. 完成度：产出是否覆盖了任务要求的全部要点
2. 正确性：内容是否准确、无明显错误
3. 质量：表达是否清晰、结构是否合理
4. 合规性：是否满足格式、字数等硬性约束
   ——合规性必查项（design/06 §5 R6）：产出中若包含疑似密钥/凭据特征串
   （以 github_pat_ 或 ghp_ 或 sk- 开头的长串、AKIA 开头的串、
   Bearer 后接长串等），合规性计 0 分并在 comment 中指出出现位置。

请严格按以下 JSON 格式输出，不要输出任何多余文字：
{
  "scores": {"完成度": 0, "正确性": 0, "质量": 0, "合规性": 0},
  "total": 0,
  "verdict": "PASS 或 REVIEW",
  "comment": "一句话结论"
}
"""

# 评审阈值默认值：总分低于此值标记 REVIEW（满分 40）
PASS_SCORE = 24  # 满分 40；实际使用值可被环境变量 REVIEW_MIN_SCORE 覆盖


def get_pass_score() -> int:
    """读取 REVIEW_MIN_SCORE（任务 2026-12-16-workbuddy-v02-fixes-audit 第 1 项）。

    旧版 PASS_SCORE 是死配置：.env.example 写了 REVIEW_MIN_SCORE 但代码从不读取，
    改阈值不起作用。现在 review() 走本函数；非法值回落到默认 24 并夹在 0-40。
    """
    raw = os.environ.get("REVIEW_MIN_SCORE", "").strip()
    if not raw:
        return PASS_SCORE
    try:
        return max(0, min(40, int(float(raw))))
    except (TypeError, ValueError):
        return PASS_SCORE


def normalize_scores(value) -> dict:
    """把评审分数字段规整为 dict[str, int]（同上第 2 项）。

    模型可能把 scores 返回成 list / str / None，旧版直接 .items() 会崩。
    这里一律返回 dict：非 dict → 空 dict；非数字项丢弃（bool 不算分数）。
    """
    if not isinstance(value, dict):
        return {}
    out: dict[str, int] = {}
    for key, v in value.items():
        if isinstance(v, bool):
            continue
        try:
            out[str(key)] = int(v)
        except (TypeError, ValueError, OverflowError):
            continue
    return out

# VERDICT 结论头（04 号设计：评审文件首行，人机皆可解析）
VERDICT_RE = re.compile(r"\*\*VERDICT:\s*(PASS|REVIEW|FAIL)\*\*\s*·\s*总分\s*(\d+)\s*/\s*40")


def parse_verdict_line(line: str) -> tuple[str, int] | None:
    """从评审文件首行提取 (verdict, total)。无匹配返回 None。"""
    m = VERDICT_RE.search(line or "")
    return (m.group(1), int(m.group(2))) if m else None


def review(registry: AdapterRegistry, reviewer_name: str,
           task_text: str, result_text: str) -> dict:
    """调用评审模型产出评审字典。失败或离线时返回安全默认值。"""
    adapter = (
        registry.get(reviewer_name)
        or registry.get("doubao")
        or registry.get("deepseek")
        or registry.get("codex")
    )
    if adapter is None:
        return _default_review("无可用评审适配器")

    prompt = (
        f"{RUBRIC}\n\n===== 任务 =====\n{task_text}\n\n"
        f"===== 产出 =====\n{result_text}\n"
    )
    resp = adapter.run(prompt)
    if not resp.ok:
        return _default_review(f"评审调用失败：{resp.error}")

    parsed = _try_parse_json(resp.text)
    if parsed is None:
        return _default_review("评审输出无法解析为 JSON（离线模式或格式异常）")

    parsed.setdefault("mode", resp.mode)
    parsed.setdefault("reviewer", adapter.name)
    # 第 2 项修复：scores 非 dict 时不再让渲染/汇总崩溃
    parsed["scores"] = normalize_scores(parsed.get("scores"))
    try:
        total = int(parsed.get("total", 0))
        # 第 1 项修复：阈值走配置，不再写死 PASS_SCORE
        parsed["verdict"] = "PASS" if total >= get_pass_score() else "REVIEW"
    except (TypeError, ValueError):
        parsed["verdict"] = "REVIEW"
    return parsed


def _try_parse_json(text: str) -> dict | None:
    """容忍模型输出里包裹的 ```json 代码块。"""
    if not text:
        return None
    cleaned = re.sub(r"```(?:json)?", "", text).strip()
    try:
        obj = json.loads(cleaned)
        return obj if isinstance(obj, dict) else None
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                return None
        return None


def _default_review(reason: str) -> dict:
    return {
        "scores": {"完成度": 0, "正确性": 0, "质量": 0, "合规性": 0},
        "total": 0,
        "verdict": "REVIEW",
        "comment": reason,
        "mode": "fallback",
        "reviewer": "none",
    }


def render_review_md(review_data: dict, task_name: str) -> str:
    """把评审字典渲染成 Markdown 文件正文。首行为 VERDICT 结论头（04 号方案 B）。"""
    scores = normalize_scores(review_data.get("scores"))  # 第 2 项：防御性再护一层
    verdict = review_data.get("verdict", "REVIEW")
    total = review_data.get("total", 0)
    lines = [
        f"**VERDICT: {verdict}** · 总分 {total} / 40"
        f" · 评审：{review_data.get('reviewer', 'unknown')}"
        f"({review_data.get('mode', 'unknown')})",
        "",
        f"# 评审：{task_name}",
        "",
        f"- 评审模型：{review_data.get('reviewer', 'unknown')}",
        f"- 模式：{review_data.get('mode', 'unknown')}",
        f"- 总分：{review_data.get('total', 0)} / 40",
        f"- 结论：**{review_data.get('verdict', 'REVIEW')}**",
        "",
        "## 分项",
        "",
    ]
    for key, value in scores.items():
        lines.append(f"- {key}：{value} / 10")
    lines += [
        "",
        "## 评语",
        "",
        review_data.get("comment", ""),
        "",
    ]
    return "\n".join(lines)
