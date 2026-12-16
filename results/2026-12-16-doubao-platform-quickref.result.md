# 给平台手册配一张一页纸速览

- 执行：豆包（本体）
- 来源任务：`tasks/2026-12-16-doubao-platform-quickref.md`
- 产出：`docs/PLATFORM_QUICKREF.md`

## 交付内容

速览共 **43 行**，只有任务要求的四块：

1. 派任务 3 步：`tasks/` → 提交带 `[skip ci]` → 告诉工人拉任务；
2. 看结果 2 个位置：`results/` 与 `status.html`；
3. 常见故障 5 条：Token 缺 Workflows 权限、占位结果消费、`[skip ci]` 漏写、结果文件冲突、自检失败；每条均为一句现象、一句处理；
4. Token 权限表：普通文件需要 Contents 读写，工作流文件另需 Workflows 读写。

## 核对与验证

- 结构检查：二级标题恰好 4 个，故障恰好 5 条；全文 43 行、约 1.4 千字符，按一页纸控制；
- 路径核对：`docs/PLATFORM_GUIDE.md`、`tasks/`、`results/`、`status.html`、`tools/status_board.py`、`agent-hub/`、`.github/workflows/` 均真实存在；
- 命令核对：提交、`git pull --rebase origin main`、`python3 tools/status_board.py`、`python -m agenthub.main --selftest` 与 `--status` 均取自手册现有命令；
- 故障处理逐条对照手册第 6 章：补 Workflows 权限、由 Muse 处理占位结果文件、后续提交带 `[skip ci]`、rebase 合并且不强推、按自检失败项查模块并看 `--status`；
- 权限名对照手册第 5 章：**Contents: Read and write**、**Workflows: Read and write**；
- `git diff --check` 通过；未改手册原文、网关代码、设计文档或其它文件。

## 给 Muse 的后续建议（本任务未越界修改）

手册原文目前仍有「自检 25/25」「常驻运行器进行中」「看板工作流待权限后推送」等时间性表述；仓库实际已变为自检 28/28、常驻运行器已交付、看板工作流已跑通。速览没有复制这些旧状态，而是采用不绑定数量的写法。建议另派一次「手册时效性更新」，把 `docs/PLATFORM_GUIDE.md` 与最新仓库状态拉齐。

## 限制

「一屏半」会随屏幕高度和字体大小变化，本次以 43 行、无长段落的 Markdown 篇幅控制，未对所有终端尺寸做渲染截图。
