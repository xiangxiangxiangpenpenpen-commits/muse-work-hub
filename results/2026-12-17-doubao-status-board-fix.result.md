# 结果：修复 tools/status_board.py 三项边界缺陷

来源任务：tasks/2026-12-17-doubao-status-board-fix.md
执行环境：云主机 Linux，Python 3.12.11；实现范围仅 `tools/status_board.py` 及本任务证据、结果和看板产物。

## 1. 修复内容

1. **多段独立评审同源解析**：`parse_review()` 现在按全部“独立评审”标题分段，自评取首个标题前内容，独立评审取最后一段；最后一段的 VERDICT、分数与 reviewer 不再与上一段拼接。最新段缺少 reviewer 时不会向历史段借用。
2. **分数上下限**：评分正则同时识别负整数；`parse_verdict()` 对不在 0–40 内的分数强制改为 REVIEW，因此 `PASS 41/40`、`PASS -1/40` 均不能判完成。24 和 40 两个合法边界仍可完成。
3. **无标题混合内容**：新增 `verdict_contexts()` 将 reviewer 绑定到所选 VERDICT 邻近文本，新增 `reviewer_declarations()` 检测 self 与 Muse / 第三方署名混排；无分节混排不会直接判完成。无标题且只有独立评审的合法 fallback 保持原行为。
4. 看板说明和回炉原因同步注明有效独立通过分数为 24–40，避免文案仍只写下限。

## 2. 自测与原始证据

- 原独立边界脚本 `results/evidence/2026-12-17-doubao-status-board-boundaries.py`：**21/21 PASS，rc=0**；原三项 FAIL 全转绿，五份 Muse 后缀标题文件自评分、精确标题和合法 fallback 均无回归。原始输出：`results/evidence/2026-12-17-doubao-status-board-fix-original-21.txt`。
- 新增专项脚本 `results/evidence/2026-12-17-doubao-status-board-fix-regressions.py`：**3/3 PASS，rc=0**。新增编号：
  - **[1/3]** `test_1_all_sections_use_latest_fields`：三段独立评审取最后一段，真实两份 Muse 文件恢复署名，最新段缺 reviewer 时不向前段借用；
  - **[2/3]** `test_2_score_bounds_are_enforced`：-1、41 强制 REVIEW，24、40 合法通过；
  - **[3/3]** `test_3_unsectioned_mixed_never_completes`：self 在前、独立在前、只有后文第三方署名三种混排均不判完成，独立-only fallback 仍可完成。
- 专项原始输出：`results/evidence/2026-12-17-doubao-status-board-fix-regressions.txt`。
- `python3 -m py_compile tools/status_board.py results/evidence/2026-12-17-doubao-status-board-fix-regressions.py` 通过，`git diff --check` 通过。

复验命令：

```bash
python3 results/evidence/2026-12-17-doubao-status-board-boundaries.py
python3 results/evidence/2026-12-17-doubao-status-board-fix-regressions.py
python3 tools/status_board.py
```

## 3. 真实看板核对

交付结果写入前复跑为 **50 任务 / 独立评审完成 24 / 待独立评审 22**；较上一轮增加的完成任务来自 `status-board-review` 获得独立 39/40，新返工任务尚无结果、不计待独立评审。写入本任务结果与自评后，最终复跑为 **50 任务 / 独立评审完成 24 / 待独立评审 23，rc=0**，本任务正确列为“待独立评审”。最终计数和 INDEX 对照见 `results/evidence/2026-12-17-doubao-status-board-fix-real.txt`。

两份真实失真数据已恢复：

| 评审文件 | 自评 | 修复后独立评审 |
|---|---|---|
| `2026-12-17-doubao-usenv-apply.review.md` | self 36/40 | Muse PASS 37/40 |
| `2026-12-17-doubao-usenv-v01-hardening.review.md` | self 38/40 | Muse PASS 39/40 |

## 4. LF 归一化 SHA-256

以下哈希均先将 CRLF 转为 LF，再计算 SHA-256：

- `tools/status_board.py`：`671ac258e324afa20ff332582be397f955f7901603b2bab692dbcc720acbc857`
- `results/evidence/2026-12-17-doubao-status-board-fix-regressions.py`：`6cb56187b67540b0efa62f675463d95b857b999a206fcf8359a1db77287f8081`
- `results/evidence/2026-12-17-doubao-status-board-fix-original-21.txt`：`f3ff552a1f6abdaeb139f118c9549bfc2fb4595934fcb5bddc9aeb19954715c0`
- `results/evidence/2026-12-17-doubao-status-board-fix-regressions.txt`：`95c5157be30407a6fcc0e3da43232dea6d2f21ed46aa7a837627ff4cfe2f2f31`
- `results/evidence/2026-12-17-doubao-status-board-fix-real.txt`：`79b0e53070b2b59a8b6aac1ed149144941134f53612015dfa80070a893a653e2`

## 5. 边界与未验证项

本轮只在 Linux / Python 3.12.11 实测，未宣称 Windows 真机验证；Windows 复验可直接运行上述三条命令。未修改 `agent-hub/`、`design/`，未使用网络、API key 或真实凭据，历史评分未改动。
