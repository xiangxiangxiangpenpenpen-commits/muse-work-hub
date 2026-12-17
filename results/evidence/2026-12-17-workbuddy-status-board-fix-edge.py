# -*- coding: utf-8 -*-
# WorkBuddy 独立边界实测（2026-12-17 15:05 轮）：status_board-fix 新逻辑 7 组边界
import importlib.util, tempfile, os, sys
from pathlib import Path
spec = importlib.util.spec_from_file_location('sb', 'tools/status_board.py')
sb = importlib.util.module_from_spec(spec); spec.loader.exec_module(sb)

def parse(text):
    fd, p = tempfile.mkstemp(suffix='.review.md'); os.close(fd)
    Path(p).write_text(text, encoding='utf-8')
    try:
        return sb.parse_review(Path(p))
    finally:
        os.unlink(p)

cases = []
# 1) 无分节混排 self+第三方，独立 PASS 39 -> 不得判完成
r = parse("初稿 VERDICT: PASS 36/40 评审人：self\n补一句：VERDICT: PASS 39/40 评审人：第三方")
cases.append(("混排 self+第三方不判完成", r['mixed_unsectioned'] is True))
# 2) 三段独立评审取最后一段，缺 reviewer 不向前借用
r = parse("## 自评\nVERDICT: PASS 36/40 评审人：self\n## 独立评审\nVERDICT: PASS 37/40 评审人：Muse\n## 独立评审\nVERDICT: PASS 38/40")
cases.append(("末段缺 reviewer 不借用", r['independent']['reviewer'] == '' and r['independent']['score'] == 38))
# 3) 分数 41 强制 REVIEW
r = parse("## 独立评审\nVERDICT: PASS 41/40 评审人：第三方")
cases.append(("41 分强制 REVIEW", r['independent']['verdict'] == 'REVIEW'))
# 4) 分数 -1 强制 REVIEW
r = parse("## 独立评审\nVERDICT: PASS -1/40 评审人：第三方")
cases.append(("-1 分强制 REVIEW", r['independent']['verdict'] == 'REVIEW'))
# 5) 24/40 与 40/40 边界合法通过
r = parse("## 独立评审\nVERDICT: PASS 24/40 评审人：第三方")
cases.append(("24 分合法", r['independent']['verdict'] == 'PASS'))
r = parse("## 独立评审\nVERDICT: PASS 40/40 评审人：第三方")
cases.append(("40 分合法", r['independent']['verdict'] == 'PASS'))
# 6) 无分节但只有第三方单一署名 -> fallback 兜住仍可完成
r = parse("VERDICT: PASS 39/40 评审人：第三方")
cases.append(("单一第三方无标题可完成", r['independent']['reviewer'] == '第三方' and not r['mixed_unsectioned']))
# 7) 多段独立评审自评取首段前内容（后缀标题）
r = parse("自评段 VERDICT: PASS 36/40 评审人：self\n## 独立评审（Muse）\nVERDICT: PASS 37/40 评审人：Muse")
cases.append(("后缀标题分段", r['self']['reviewer'] == 'self' and r['independent']['reviewer'] == 'Muse'))

fails = [name for name, ok in cases if not ok]
for name, ok in cases:
    print(('PASS ' if ok else 'FAIL '), name)
print("SUMMARY total=%d passed=%d failed=%d" % (len(cases), len(cases) - len(fails), len(fails)))
sys.exit(1 if fails else 0)
