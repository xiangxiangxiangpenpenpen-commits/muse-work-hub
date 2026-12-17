# 仓库一致性体检器 tools/repo_doctor.py

> 更正注记（2026-12-17 复核补记）：下文小结散文“21 个旧 review”与逐项清单不符；在 `cbb8c05` 干净快照重放实证为 **22 个待独立评审 + 11 个反引号路径 + 5 个其它项 = 38**，以逐项清单为准，历史正文其余内容不改。

- 执行：豆包（本体）
- 来源任务：`tasks/2026-12-17-doubao-repo-doctor.md`
- 工具：`tools/repo_doctor.py`（仅 Python 标准库、只读、离线）
- 文档：`docs/PLATFORM_GUIDE.md` 新增 3.4 用法与退出码

## 实现范围

1. **任务检查**：标题、受支持指派人、缺结果 / 缺评审清单；`done` 缺结果或缺评审列确定问题，正常待回写列需 Muse 判断。
2. **命名与归属**：canonical 结果 / 评审、任务显式别名、旧命名回退、孤儿结果 / 评审、任务名字段不匹配。
3. **评审结构**：首行 VERDICT、0–40 总分、评审人；PASS <24 直接报错，FAIL ≥24 列需 Muse 判断；复用评审闸门解析器区分 self、Muse、第三方与 fallback。
4. **INDEX 对照**：五列双评审格式、任务覆盖、重复 / 漏项 / 多项、完成判定、两列分数、结果文件、作废占位附表；只报告，不改 INDEX。
5. **相对引用**：检查 README、平台手册和结果文件。Markdown 坏链接为确定问题；反引号中的示例、运行时文件、已释放锁或已清理探针只列需 Muse 判断。
6. **密钥扫描**：仅 Git 跟踪文件，覆盖 GitHub PAT / classic 或 OAuth token、OpenAI 风格 key、AWS Access Key ID、私钥块；输出只有规则名、文件、行号，不保存或展示匹配内容。
7. **自测与 CI 退出码**：`--selftest` 在临时目录构造正反例；`0` 无确定问题，`1` 有确定问题或自测失败，`2` 工具异常。默认不联网、不自动修复、不在仓库写报告，复用模块前设置 `sys.dont_write_bytecode`，连 `__pycache__` 也不生成。

## 自测证据

`python3 tools/repo_doctor.py --selftest` 全部通过：

- 正常夹具：self + Muse 双评审、INDEX、链接和 Git 跟踪文件扫描；
- 反例覆盖：缺结果、首行坏 VERDICT、PASS 20/40 分数冲突、INDEX 漏项、坏相对链接、模拟 GitHub PAT、孤儿结果、未知指派；
- 密钥报告断言不包含完整模拟密钥；
- audit 前后临时工作树逐字节一致；
- 正常夹具退出 0，反例夹具退出 1。

## 真实仓库首跑（消歧后的最终口径）

命令：`PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py > /tmp/repo-doctor-real-report.txt 2>&1`。

- 任务 28；**确定问题 7，需 Muse 判断 38，工具限制 0**；退出码 **1**（由 7 项确定问题触发，不是工具崩溃）。
- 运行前后 `git status --porcelain=v1 -z --untracked-files=all` 完全相等，确认真实工作区未被体检器改变。
- **未发现高置信度密钥、孤儿结果 / 评审、INDEX 覆盖或分数错配。**

### 确定问题 7 项（只报告，未改别人的成果）

| 文件 | 问题 |
|---|---|
| `tasks/2026-12-16-doubao-workflow-retry.md` | 状态头 done、真实结果存在，但没有配套 review |
| `results/2026-12-15-gushi.review.md` | 首行缺 VERDICT |
| `results/2026-12-15-gushi.review.md` | 首行缺总分 |
| `results/2026-12-16-workbuddy-resident-smoke.review.md` | 首行缺可识别评审人 |
| `results/2026-12-17-workbuddy-loop-checker.review.md` | 首行缺可识别评审人 |
| `results/2026-12-17-workbuddy-proposals-tracker.review.md` | 首行缺可识别评审人 |
| `results/2026-12-17-workbuddy-smoke-checks.review.md` | 首行缺可识别评审人 |

### 需 Muse 判断 38 项的构成

- 21 个旧 review 目前只有自评或缺可机读独立评审；
- 11 个反引号路径指向示例、建议中的旧任务名、运行时数据、已释放锁或已清理探针，需按语义决定是否更新历史文字；
- 2 个 workflow canonical 作废墓碑、2 个待回写任务、1 个非 done 缺评审、1 个旧命名结果回退。

### 工具限制

本轮 0 项。工具能力边界：密钥扫描是高置信度规则而非通用熵扫描；链接检查覆盖行内 Markdown 与已知目录 / 后缀的反引号路径，不宣称覆盖所有纯文本路径或参考式 Markdown 链接。

## 首跑后修正的检查器消歧

首版真实运行还发现两处“检查器自身过严”，已修正并复跑：

1. 结果正文引用其它任务不再等同于来源任务错误；现在只读“来源任务 / 任务 / 关联任务”字段，canonical 文件无来源字段时按文件名匹配。WorkBuddy 的提案跟踪结果不再被误判。
2. 反引号路径缺失从确定问题改为需 Muse 判断；真正的 Markdown 坏链接仍保持错误级别。

相应调整了 `tools/status_board.py` 的来源任务引用提取，保持看板与体检器同一口径。

## 给 Muse 的建议

先决定 7 个结构问题是否统一批量补格式；21 个纯自评旧评审可按评审闸门格式逐步补独立评审，不建议为了消灭数量而批量无证据写 PASS。11 个反引号路径多为历史证据，不应为了报告清零而删除真实验证记录。
