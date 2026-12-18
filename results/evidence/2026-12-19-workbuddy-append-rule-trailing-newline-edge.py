# -*- coding: utf-8 -*-
"""WorkBuddy 独立边界探针：append-rule-trailing-newline 第四态语义核查。

用例口径：
- T 组：第四态（历史段以 \\n 结尾）行为边界。
- X 组：第四态下仍须拒绝的删改/倒写/混合面。
独立于豆包 FIXTURE 11/12 的输入构造。
"""
import importlib.util
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "2026-12-19-doubao-sandbox-replay-v2.py"
spec = importlib.util.spec_from_file_location("wb_probe_replay_v2", SCRIPT)
mod = importlib.util.module_from_spec(spec)
sys.modules["wb_probe_replay_v2"] = mod
spec.loader.exec_module(mod)

is_lf_append_only = mod.is_lf_append_only

failures = []


def check(name: str, cond: bool) -> None:
    print(f"CHECK {name} {'PASS' if cond else 'FAIL'}")
    if not cond:
        failures.append(name)


# --- T 组：第四态合法追加 ---
# T1 豆包上轮 W4 场景：CRLF 历史 + LF 新行（上轮被误拒，本轮须通过）
t1_hist = "评审人：第三方\nVERDICT: PASS · 总分 39 / 40\n".replace("\n", "\r\n")
t1_cur = "评审人：第三方\nVERDICT: PASS · 总分 39 / 40\n### 更正注记\n接受调整。\n"
check("T1 CRLF历史+LF新行直接追加通过(上轮W4闭环)", is_lf_append_only(t1_hist, t1_cur))

# T2 历史以 \n 结尾，追加多行
t2_hist = "A\nB\n"
t2_cur = "A\nB\nC\nD"
check("T2 尾换行历史追加多行通过", is_lf_append_only(t2_hist, t2_cur))

# T3 历史以 \n 结尾，余量为空（等值）
check("T3 尾换行历史等值通过", is_lf_append_only("A\n", "A\n"))

# T4 历史以 \n 结尾，余量单字符（新行开头无换行符，属新行首字符）
check("T4 尾换行历史新行首字符通过", is_lf_append_only("A\n", "A\nB"))

# --- X 组：第四态下仍须拒绝 ---
# X1 尾换行历史末行行内续写（豆包 FIXTURE 12 的独立重构）
check("X1 尾换行历史末行行内续写拒绝", not is_lf_append_only("A\n", "Ainline\n"))

# X2 删除：尾换行历史，当前缺尾换行（前缀断裂）
check("X2 尾换行历史缺尾换行拒绝", not is_lf_append_only("A\n", "A"))

# X3 倒写：历史 "A\nB\n"，当前 "A\nX\nB\n"（历史 B 前被插行，前缀断裂）
check("X3 尾换行历史中间插行拒绝", not is_lf_append_only("A\nB\n", "A\nX\nB\n"))

# X4 尾换行历史 + 余量以 \r 起头（归一后仍须按行评估；\r 会归一成 \n 起头）
check("X4 余量CR归一为换行开头通过", is_lf_append_only("A\n", "A\n\r\nB"))

# X5 无尾换行历史行内续写仍拒绝（第三态行为不回归）
check("X5 无尾换行行内续写仍拒绝", not is_lf_append_only("A", "AB"))

# X6 无尾换行历史换行开头追加仍通过（第三态行为不回归）
check("X6 无尾换行换行开头追加仍通过", is_lf_append_only("A", "A\nB"))

# X7 空历史通过（第一态不回归）
check("X7 空历史通过", is_lf_append_only("", "anything\n"))

# X8 尾换行历史 + CRLF 余量多行（混合行尾归一）
t8_cur = "A\n\r\nB\r\nC"
check("X8 尾换行历史CRLF余量通过", is_lf_append_only("A\n", t8_cur))

print()
print(f"WB_EDGE_PROBE {'PASS' if not failures else 'FAIL'} · failures={len(failures)} · total=12")
sys.exit(1 if failures else 0)
