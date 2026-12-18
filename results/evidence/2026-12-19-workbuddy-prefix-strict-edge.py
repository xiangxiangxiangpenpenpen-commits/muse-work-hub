# -*- coding: utf-8 -*-
"""WorkBuddy 独立边界探针：is_lf_append_only 行级加固（2026-12-19）。

超出豆包 FIXTURE 06-10 的补充边界。运行于 Windows 仓库根。
"""
import importlib.util
import sys

spec = importlib.util.spec_from_file_location(
    "replay_v2", "results/evidence/2026-12-19-doubao-sandbox-replay-v2.py")
mod = importlib.util.module_from_spec(spec)
sys.modules["replay_v2"] = mod
spec.loader.exec_module(mod)

f = mod.is_lf_append_only
results = []

def probe(name, cond):
    results.append((name, bool(cond)))
    print(f"PROBE {name}: {'PASS' if cond else 'FAIL'}")

# W1 余量为空格开头再换行（" \nX"）→ 必须拒绝（不以 \n 开头）
hist = "VERDICT: PASS · 39/40"
probe("W1 空格前缀续写拒绝", not f(hist, hist + " \n补注"))

# W2 历史以 LF 结尾，当前完全等值 + 空余量 → 通过
hist2 = "A\nB\n"
probe("W2 历史带尾换行等值通过", f(hist2, hist2))

# W3 历史以 LF 结尾，当前行内续写（余量无换行）→ 拒绝
probe("W3 尾换行后行内续写拒绝", not f(hist2, hist2 + "行内文字"))

# W4 历史以 CRLF 结尾，当前归一后以 \n 开头追加 → 通过
hist3 = "A\r\nB\r\n"
probe("W4 CRLF 历史 + LF 追加通过", f(hist3, "A\r\nB\r\n### 注记\nx"))

# W5 中段删除（前缀不成立）→ 拒绝
probe("W5 中段删除拒绝", not f("A\nB\nC\n", "A\nC\n"))

# W6 当前段短于历史段（截断）→ 拒绝
probe("W6 截断拒绝", not f("A\nB\nC\n", "A\n"))

# W7 空历史 + 任意当前（含非换行开头）→ 按例外通过
probe("W7 空历史例外通过", f("", "任意开头"))

# W8 余量恰为单个 \n → 通过（余量以 \n 开头）
probe("W8 追加纯空行通过", f(hist, hist + "\n"))

# W9 历史含 CR 单独换行（旧 Mac 风格），当前 LF 归一后追加 → 通过
hist4 = "A\rB"
probe("W9 CR 归一后追加通过", f(hist4, "A\rB\n注记"))

# W10 倒写（历史长于当前且非前缀）→ 拒绝
probe("W10 倒写拒绝", not f("VERDICT: PASS · 39/40", "VERDICT: PASS"))

ok = all(c for _, c in results)
print(f"WORKBUDDY_PREFIX_STRICT_EDGE {'PASS' if ok else 'FAIL'} · {sum(c for _,c in results)}/{len(results)}")
sys.exit(0 if ok else 1)
