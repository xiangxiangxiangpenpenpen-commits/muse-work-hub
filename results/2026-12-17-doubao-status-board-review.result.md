# 结果：tools/status_board.py 独立评审

- 评审对象：`tools/status_board.py` 全文及 WorkBuddy 提交 `72542e4` 的独立评审分节正则修改。
- 独立结论：**PASS 34 / 40**。后缀标题修复有效，真实看板计数符合本轮预期；另发现三项解析/闸门边界缺口，已保留失败证据并提出返工建议。
- 本任务未修改 `tools/status_board.py` 或其他网关代码，只交付评审、结果和证据。

## 1. 真实看板复跑

执行 `python3 tools/status_board.py`，本轮交付前快照为：

- 任务总数：**49**；
- 独立评审完成：**22**，与任务预期一致；
- 待独立评审：**23**。

五份使用 `## 独立评审（Muse）` 后缀标题的文件均恢复自评列，独立评审分数未重复计数：

| 文件对应任务 | 自评 | 最新独立分数 |
|---|---:|---:|
| cost-block-race | 39/40 | 38/40 |
| usenv-integration | 37/40 | 37/40 |
| usenv-gui | 38/40 | 38/40 |
| usenv-v01-hardening | 38/40 | 39/40 |
| usenv-apply | 36/40 | 37/40 |

抽查三份文件的 INDEX 与解析结果：`usenv-gui` 的自评/Muse 两列一致，`usage-container-review` 的自评/第三方两列一致；`usenv-apply` 分数一致，但最新 Muse 被显示为“第三方”，见缺陷 1。

## 2. 独立边界实测

证据脚本共 **21 项：18 PASS / 3 FAIL，rc=1**。rc=1 是三项真实缺陷的复现结果，不写成全绿。

已通过边界包括：

- 精确标题、中文/英文括号后缀标题；
- 无标题但只有独立评审的 fallback；
- 空文件、占位文本、多 VERDICT 取最后一条；
- 低于 24 的 PASS 强制 REVIEW；
- 结果缺失、正文为空、缺独立评分、非法评审人、缺独立 VERDICT、纯自评、合法独立完成及占位作废；
- 五份真实后缀标题文件的自评分数恢复。

### 缺陷 1：多段独立评审的分数与评审人来源不一致

`parse_review()` 只在第一个独立标题处切分一次，随后对整个剩余块执行 `parse_verdict(..., prefer_last=True)`，但 `reviewer_kind()` 从该块开头取第一位评审人。因此会出现“最后一段分数 + 第一段评审人”。

实际影响：

- `2026-12-17-doubao-usenv-apply.review.md:19-21` 最新为 Muse 37/40，INDEX 显示第三方 37/40；
- `2026-12-17-doubao-usenv-v01-hardening.review.md:19-21` 最新为 Muse 39/40，INDEX 显示第三方 39/40。

临时样例同样复现：最后一段 Muse 37/40 被解析为第三方 37/40。当前完成判定和分数未因此改变，但评审来源失真。

### 缺陷 2：超出 0–40 的评分仍可判完成

`SCORE_RE` 只提取数字，`evaluate_task()` 只检查 `score >= 24`，未检查 `score <= 40`。临时独立评审 `VERDICT: PASS · 41 / 40 · 评审人：第三方` 被判定为 `status_key=done`。当前真实仓库未发现 41/40 评审，此项为合成边界缺陷。

### 缺陷 3：无分节的混合自评/独立评审可把自评当成独立评审

无独立标题时，`parse_verdict(text)` 取全文第一条 VERDICT，而 `reviewer_kind(text)` 可在后文找到 `评审人：第三方`。临时文件依次包含 self 39/40 与第三方 38/40、但没有独立分节时，解析结果变成“self 为空、独立第三方 39/40”，并被判完成。它同时错用了第一条自评的分数和后文的独立署名。

无标题且只有独立评审的合法 fallback 仍通过；该缺陷仅涉及混合内容缺少约定分节的异常路径。当前仓库扫描未发现非占位任务使用这种混合格式。

## 3. 返工建议

1. 按全部独立评审标题分段，最后一段同时提供 verdict、score 和 reviewer，避免跨段组合字段。
2. 无标题 fallback 应将 reviewer 绑定到所选 VERDICT 的邻近文本；检测到 self 与独立评审混合但没有分节时，不应直接判完成。
3. 对解析分数增加 `0 <= score <= 40` 校验；越界应进入结构异常或 REVIEW，不得判完成。

## 4. 证据与 LF 哈希口径

- 边界脚本：`results/evidence/2026-12-17-doubao-status-board-boundaries.py`
- 边界原始输出：`results/evidence/2026-12-17-doubao-status-board-boundaries.txt`
- 看板计数及六份文件抽查：`results/evidence/2026-12-17-doubao-status-board-snapshot.txt`

以下 SHA-256 均按 **LF 归一化内容**计算，即先将 `\r\n` 转为 `\n`：

- 边界脚本：`3d3c7a57e334c88d52656fdd184abbff157408da36ac9cfbe9f6f207802fa9b4`
- 边界输出：`9cf93ed46975cd0a92298a254be621860374801c435bb8f580a2ba7fbd0887b3`
- 看板快照：`cbf8d8ca8c391dd7560015bd1d200545c76d170d0e2875c59a7eb78f397c93b6`

环境为云主机 Linux / Python 3.12.11。测试仅使用标准库和临时目录，无网络、无真实密钥；仓库快照计数是交付前动态状态，后续新增评审后应重新运行看板。

## 5. 上一轮评审意见返工

已补改 `results/2026-12-17-doubao-usage-container-review.result.md`，明确原边界脚本和补充脚本的 SHA-256 均采用上述 **LF 归一化口径**；重新计算后哈希值不变，历史独立评分未改动。
