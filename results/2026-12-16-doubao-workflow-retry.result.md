# 离线占位作废标记：重新推送看板工作流

placeholder_invalid: true

- 来源任务：`tasks/2026-12-16-doubao-workflow-retry.md`
- 原记录：commit `2ec3229` 的 none/fallback 离线误产
- 当前判定：**占位作废、未完成；不是实际工作流验证结果**

真实交付位于任务显式指定的 `results/2026-12-16-doubao-status-auto-refresh-retry.result.md`：工作流已推送、Actions 成功、bot 回写已出现。该真实结果与本 canonical 占位是两个不同文件，不能再用占位覆盖真实结论。

本 canonical 文件保留为“作废占位 / 防重消费墓碑”。当前旧网关只按 `<任务名>.result.md` 是否存在去重，也不读取任务中另指的结果路径；直接删除会让旧网关重新执行并再写占位。后续网关支持显式结果路径与结构化完成判定后，可由 Muse 安全删除。
