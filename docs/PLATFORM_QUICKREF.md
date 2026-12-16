# 平台一页纸速览

> 详版见 `docs/PLATFORM_GUIDE.md`；这里只保留派任务、看结果和最常用排障。

## 1. 派任务与认领：4 步

1. **写任务**：在 `tasks/` 新建 `<日期>-<角色>-<主题>.md`，写清要做的事、约束与交付路径；新任务头部带：
   ```yaml
   ---
   status: open        # open | claimed | done | cancelled
   assignee: doubao
   claimed_by: ""
   updated_at: 2026-12-17T00:00:00+08:00
   ---
   ```
   兼容期正文仍保留 `指派给：doubao` 或 `workbuddy`，直到旧扫描器完成切换。
2. **显式提交**：`git add tasks/<任务文件>.md && git commit -m "新任务：说明 [skip ci]" && git push origin main`。禁用 `git add -A` / `git add .`。
3. **开工先 claim**：工人运行 `python3 tools/claim.py claim <任务名> <worker>`，重复认领会被拒；`check` 查单个、`list` 查全部。认领后把状态头改为 `claimed` 并填 `claimed_by / updated_at`，锁文件显式提交推送。
4. **交付后 release**：完成或放弃都运行 `python3 tools/claim.py release <任务名>`；完成时状态头改 `done`。改派时 Muse **先删旧 claim，再改指派字段**。WorkBuddy 由老大通知；豆包按小时轮询，也可以直接吩咐。

## 2. 看结果：2 个位置

- **`results/`**：看 `<任务名>.result.md`（交付与验证）和 `<任务名>.review.md`（评审）；0–40 分，≥24 为 PASS。
- **`status.html`**：看整体任务进度与分数；需要手动刷新时，在仓库根目录跑 `python3 tools/status_board.py`。

## 3. 常见故障：5 条速查

1. **Token 缺 Workflows 权限**  
   现象：推工作流报 `without workflow scope`，或写入 API 返回 403。  
   处理：细粒度 Token 补 **Workflows: Read and write**（classic 勾 `workflow`）后重推，本地提交不会丢。

2. **任务被占位结果消费**  
   现象：`results/<任务名>.result.md` 已存在，但内容是离线占位文本，网关因此跳过任务。  
   处理：由 Muse 决定删除或改名该结果文件再重跑；正式任务前配好 Secrets，或明确改派本体工人。

3. **`[skip ci]` 漏写**  
   现象：回写后多触发一轮 Actions，可能出现空跑或重复评审。  
   处理：不改历史，后续提交带上；若任务重复执行，先查结果去重文件是否被删过。

4. **结果文件冲突 / `fetch first`**  
   现象：推送时别人已先推新提交，GitHub 要求先拉取。  
   处理：`git pull --rebase origin main`，冲突时保留双方内容手工合并再推，**不要强推**。

5. **网关自检失败**  
   现象：`cd agent-hub && python -m agenthub.main --selftest` 中途失败，最后没有自检通过行。  
   处理：按失败序号查对应模块，再跑 `python -m agenthub.main --status` 核对配置、仓库路径与密钥状态。

## 4. Token 权限一行表

| 操作 | 细粒度 PAT 所需仓库权限 |
|---|---|
| 推普通文件 | **Contents: Read and write** |
| 推 `.github/workflows/` | **Contents: Read and write ＋ Workflows: Read and write** |
