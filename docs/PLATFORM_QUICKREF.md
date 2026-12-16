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

- **`results/`**：看 `<任务名>.result.md`（交付与验证）和 `<任务名>.review.md`（首行自评 + 末尾“独立评审”段）；Muse / 第三方独立评审 PASS 且 ≥24 才计完成，纯自评只计待独立评审。
- **`status.html` / `results/INDEX.md`**：看完成判定、自评与独立评审两列；在仓库根目录跑 `python3 tools/status_board.py` 同时刷新。看板快照超过 24 小时会提示过期。

## 3. 常见故障：6 条速查

1. **Token 缺 Workflows 权限**  
   现象：推工作流报 `without workflow scope`，或写入 API 返回 403。  
   处理：细粒度 Token 补 **Workflows: Read and write**（classic 勾 `workflow`）后重推，本地提交不会丢。

2. **任务被离线占位消费**
   现象：canonical `results/<任务名>.result.md` 是 none/fallback 占位，旧网关因文件存在而跳过。
   处理：标记 `placeholder_invalid: true`，看板与 INDEX 会显示“占位作废、未完成”。旧网关尚未识别取消状态和显式结果路径前，**保留作废墓碑、不要直接删除**，否则会被重新消费；真实交付另按任务指定路径保留。

3. **`[skip ci]` 漏写**  
   现象：回写后多触发一轮 Actions，可能出现空跑或重复评审。  
   处理：不改历史，后续提交带上；若任务重复执行，先查结果去重文件是否被删过。

4. **结果文件冲突 / `fetch first`**  
   现象：推送时别人已先推新提交，GitHub 要求先拉取。  
   处理：`git pull --rebase origin main`，冲突时保留双方内容手工合并再推，**不要强推**。

5. **网关自检失败**  
   现象：`cd agent-hub && python -m agenthub.main --selftest` 中途失败，最后没有自检通过行。  
   处理：按失败序号查对应模块，再跑 `python -m agenthub.main --status` 核对配置、仓库路径与密钥状态。

6. **要验证真实 CLI，不只看模块自检**
   运行 `python3 tools/e2e_drill.py`：临时 clone 真实跑两轮 CLI，验证离线占位、评审、commit、去重与坏任务隔离；不联网、不 push、自动清理并校验真实仓库前后一致。与 `--selftest` 互补。

## 4. Token 权限一行表

| 操作 | 细粒度 PAT 所需仓库权限 |
|---|---|
| 推普通文件 | **Contents: Read and write** |
| 推 `.github/workflows/` | **Contents: Read and write ＋ Workflows: Read and write** |
