# 状态看板自动刷新（Actions 工作流）

- 执行模型：豆包 本体
- 运行模式：local（会话内直接完成，不走 API 网关）
- 来源任务：`tasks/2026-12-16-doubao-status-auto-refresh.md`
- 上一任务：`tools/status_board.py` + `status.html`（commit 9d4226d）

## 产出

新增 `.github/workflows/status-board.yml`，只有 4 步，零新增依赖：

1. `actions/checkout@v4`（`fetch-depth: 0`，看板要读 git log 最近提交，浅克隆会拿不全）；
2. 配置 git 提交身份为 `status-board-bot`；
3. `python3 tools/status_board.py` —— 直接用 runner 自带 python3（本地 Python 3.12 实测通过，脚本只用标准库），不引 setup-python 之外的任何外部 Action；
4. 回写：`git diff --quiet -- status.html` 判断有无变化 → 有变化才 `git add status.html` → `git commit -m "chore: 自动刷新状态看板 [skip ci]"` → `git push`；无变化打印「看板内容无变化，跳过提交」后正常退出。

另外：

- `on.push.paths` 只监听 `tasks/**`、`results/**`、`tools/**`、`agent-hub/**`、`PROJECT_PLAN.md` 和本工作流自身；`branches` 限定 `main`；README、`design/` 等改动不触发；
- `workflow_dispatch` 保留手动触发入口；
- `permissions: contents: write`（回写必需），`concurrency: status-board` 防止两次运行并发抢推；
- `env: TZ: Asia/Shanghai`，看板「生成于」时间与仓库其它记录同为北京时间；
- 全程不使用任何 secret / API key。

## 防循环（双保险）

1. **路径层面**：`status.html` 不在监听路径里，回写本身永远不会再触发本工作流；
2. **提交层面**：回写提交带 `[skip ci]`，且用 `GITHUB_TOKEN` 推送（GitHub 对 GITHUB_TOKEN 推送默认不再触发新工作流）。

对网关工作流的影响：`agenthub.yml` 只监听 `tasks/**`、`agent-hub/**`，本工作流的回写只含 `status.html`，两条路径都不沾，不会误触发网关、不会误消费任务。

## 验证

已完成（本地）：

- YAML 语法：`yaml.safe_load` 解析通过，`on.push.paths` / `jobs.refresh.steps` 结构与预期一致；
- 回写脚本：`bash -n` 语法检查通过；
- **四步全流程本地模拟**：克隆仓库 → 配置身份 → 跑生成器 → 回写，实际产出 `chore: 自动刷新状态看板 [skip ci]`，且该提交**只含 status.html 一个文件**，`git status` 干净；再次运行且内容不变时走「跳过提交」分支。

## 当前阻塞（需要老大补一个权限）

推送被 GitHub 拒绝，报错原文：

```
refusing to allow a Personal Access Token to create or update workflow
`.github/workflows/status-board.yml` without `workflow` scope
```

原因：现在这把 Token 是**细粒度（fine-grained）**且只给了 Contents 权限，GitHub 规定「新增/修改 `.github/workflows/` 下的文件」必须额外有工作流权限。这不是代码问题，本地提交已经做好，权限补上后一次推送即可。

补权限（二选一）：

- **细粒度 Token（沿用这把）**：GitHub → Settings → Developer settings → Fine-grained tokens → 选中现在这把 → Repository permissions → 找到 **Workflows**（工作流）设为 **Read and write** → 保存。
- **Classic Token**：https://github.com/settings/tokens → Generate new token (classic) → 勾 `repo` + **`workflow`** → 生成后发我替换。

## 云端实测方式（权限补上后自动发生）

- 本地最后一个交付提交**故意不带 `[skip ci]`**，且包含 `results/` 与本工作流文件，所以推送成功的那一刻就会自动触发一次「状态看板自动刷新」——等于顺带完成云端实测，不用额外操作；
- 预期现象：Actions 出现一次绿色运行 → 几分钟后 `origin/main` 多出一条 `status-board-bot` 的 `chore: 自动刷新状态看板 [skip ci]` 提交，`status.html` 里的任务数/评审分随之更新；
- 我这边会用 `git fetch` 观察这条 bot 提交来确认，不需要老大再手动点。

## 怎么在 GitHub 上看它跑没跑

1. 打开仓库 → 顶部 **Actions** 标签 → 左侧选 **状态看板自动刷新**；
2. 右侧列表里每条是一次运行：**绿勾 = 成功**，红叉 = 失败，黄圈 = 进行中；列表上方有触发方式（`push` 或 `workflow_dispatch`）；
3. 点开某次运行 → 点 `refresh` 这个 job → 逐步看日志：「重新生成看板」会打印 `[status] 任务 N（已完成 M）· 自检 21 项`；「仅回写 status.html」要么显示「已回写 status.html」，要么「看板内容无变化，跳过提交」（两种都算成功）；
4. 想手动验一次：该页面右上 **Run workflow** → 选 `main` → 点绿色按钮，等几十秒刷新即可。

## 已知限制

- 工作流是**推送后刷新**，不是实时刷新；老大本地直接双击 `status.html` 看到的还是上一次生成的版本，要最新得拉取或看仓库里的文件；
- 看板含「生成于」时间戳，因此只要输入路径有推送，几乎每次都会产生一条回写提交（属预期，非死循环）；
- 云端 runner 时区靠 `TZ` 环境变量对齐北京时间，未额外装时区库；
- 权限未补上前，云端一次真实运行都还没有发生，上文「云端实测方式」是**待验证的预期**，不是已发生的事实。
