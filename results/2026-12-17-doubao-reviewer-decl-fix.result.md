# 结果：修复 reviewer_declarations() 两处署名误报

来源任务：tasks/2026-12-17-doubao-reviewer-decl-fix.md
执行环境：云主机 Linux，Python 3.12.11。

## 1. 修复内容

1. `reviewer_declarations()` 改为逐行扫描，跳过所有以 `#` 开头的 Markdown 标题行；`# 评审：实现 DAG 编排（02）` 不再产生“第三方”署名，标题中的显式 `评审人：` 同样不计入。
2. Muse 判定改为 ASCII 字母、数字、下划线词边界：`MuseX` 不再判为 Muse；`Muse`、`muse`、`Muse（独立评审）` 保持兼容。`reviewer_kind()` 中相同的 `startswith("muse")` 也同步修正，避免诊断标志与最终 reviewer 不一致。
3. 真正的无分节 self + 第三方混排仍设置 `mixed_unsectioned=True` 并不能判完成，独立-only fallback 未放松。

## 2. 测试结果

新增 `results/evidence/2026-12-17-doubao-reviewer-decl-regressions.py`，编号续接上一任务：

- **[4/6]** 标题行不计入 declarations、纯自评 `mixed=False`，并核验 WorkBuddy 扫描的 **15 份真实文件全部恢复 False**，当前全库真实评审 `ALL_REAL_MIXED=0`。
- **[5/6]** `MuseX` 不判 Muse，同时验证三种合法 Muse 形式不回归。
- **[6/6]** self 在前和第三方在前两种真实混排仍被拦截，独立-only fallback 仍可完成。

全套实跑均 rc=0：

- 原独立边界：**21/21 PASS**；
- 上一任务专项 **[1/3]–[3/3]**：**3/3 PASS**；
- WorkBuddy 独立边界：**8/8 PASS**；
- 本轮续号专项 **[4/6]–[6/6]**：**3/3 PASS**。

完整原始输出：`results/evidence/2026-12-17-doubao-reviewer-decl-tests.txt`。

## 3. 真实看板

修复后、写入本结果前复跑 `python3 tools/status_board.py`：**52 任务 / 独立评审完成 25 / 待独立评审 22，rc=0**。任务书基线为 50，但远端同时新增本返工与节点发现两项任务，因此当前实际总数为 52；完成与待评审计数符合任务书基线。

写入本任务结果与自评后最终复跑为 **52 / 25 / 23，rc=0**，本任务正确列为“待独立评审”，节点发现任务仍为“已派发”。快照：`results/evidence/2026-12-17-doubao-reviewer-decl-real.txt`。

## 4. LF 归一化 SHA-256

以下哈希均先将 CRLF 转为 LF，再计算 SHA-256：

- `tools/status_board.py`：`7e0e700a9a64d5324264bf23d2284ee030ad5c3cb964c3f51b4778bdb3c61761`
- `results/evidence/2026-12-17-doubao-reviewer-decl-regressions.py`：`9b9d8b4c8d869c68561ac13b004ead6b1cc4847d4dfb53ff0ba9e3f4a2de7017`
- `results/evidence/2026-12-17-doubao-reviewer-decl-tests.txt`：`8a8194c6261ad1a73b1cd0aa2b9c5e67a8a4b539fa96794935eb38d277b0ae76`
- `results/evidence/2026-12-17-doubao-reviewer-decl-real.txt`：`9b07fd1e67471c037c2243d8193eff340e374b1dbf4f78e63742681abe945826`

## 5. 范围与未验证项

代码范围仅 `tools/status_board.py`，其余为本任务结果、证据和看板产物；未改 agent-hub、design 或历史评分，未使用真实密钥。本轮仅 Linux 实测，未宣称 Windows 真机验证；可按结果中的四个脚本路径直接复验。
