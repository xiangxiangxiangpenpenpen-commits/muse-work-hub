# 任务：给平台手册配一张一页纸速览

指派给：豆包

## 背景
平台手册 `docs/PLATFORM_GUIDE.md` 已经审过可用，但 9 章篇幅偏长，只想派一个任务的老大阅读成本偏高。配一张一页纸速览，贴在手册前面当快速入口。

## 做什么
新建 `docs/PLATFORM_QUICKREF.md`（一页纸，别超过一屏半），内容只含四块：
1. 派任务 3 步：写 `tasks/` → 提交带 `[skip ci]` → 告诉工人拉任务。
2. 看结果 2 个位置：`results/`（结果 + 评审）和 `status.html`（整体进度）。
3. 常见故障 5 条速查：Token 缺 Workflows 权限、占位结果消费、`[skip ci]` 漏写、结果文件冲突、自检失败——每条一句话说现象、一句话说处理。
4. Token 权限一行表：推普通文件要 Contents 读写，推 `.github/workflows/` 还要 Workflows 读写。

## 要求
- 全部内容必须与 `docs/PLATFORM_GUIDE.md` 和仓库实际一致，不编造路径、命令、权限名；每条故障的处理办法以手册第 6 章为准。
- 只新建这一个文件，别动手册原文、别动网关代码。提交信息带 `[skip ci]`。
- 结果写 `results/2026-12-16-doubao-platform-quickref.result.md`，自评写 `results/2026-12-16-doubao-platform-quickref.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`）。

## 验收
- 一页纸能看完；四块内容齐全；路径、命令、权限名逐一核对无误。
