# agenthub — 多智能体调度网关

一个基于 GitHub 中转的轻量调度器：把 GitHub 仓库当成任务总线，轮询 `tasks/`，
按任务里的「指派给」字段分发给不同 AI 干活，结果写回 `results/`，再由评审模型打分。

> 目标场景：Muse 把任务 push 到 `tasks/` → 本网关自动调度 → 结果回传 →
> Codex/强模型评审 → Muse 查看结论。

## 当前状态

- ✅ 适配器层：DeepSeek、豆包（火山方舟）、Codex（均走 OpenAI 兼容接口，作为后备）
- ✅ 轮询调度、任务解析、结果写回、模型评审
- ✅ **GitHub Actions 云端全自动模式**（push 即触发，无需本机开机）
- ✅ 冒烟自检（`--selftest`）、AUTO_PUSH 结果回写
- 📌 **当前执行策略（2026-12-16 用户确定）**：任务统一由 **WorkBuddy 本体认领执行**
  （指派给 `workbuddy`，网关自动跳过、由 WorkBuddy 在会话中直接干活）。
  DeepSeek/豆包 API 未配置且暂不申请；如将来要启用，配好 Secrets 即可，代码已就绪。
- ⏳ Webhook 信号（已有 Actions 事件驱动，此为锦上添花项）
- ⏳ GUI 桌面端自动化（反重力、豆包桌面版等，后续按需要接）

## 架构（两种运行模式）

**模式 A · GitHub Actions 全自动（推荐）** — Muse push 即触发，全程无人值守：

```
Muse → push 任务到 tasks/
          ↓
  GitHub Actions 自动触发（push 事件 = 白送的信号）
          ↓
  云端：自检 → 解析「指派给」→ 分发 AI → 评审
          ↓
  结果 commit + push 回 results/（[skip ci] 防死循环）
          ↓
  Muse pull 即见产出与评审
```

**模式 B · 本机轮询** — 你的电脑上常驻运行：

```
Muse → push 任务到 tasks/
          ↓
  本机 --poll 每 N 秒 pull 一次（或你手动 --once）
          ↓
  同上 → 结果写本地 → AUTO_PUSH=true 时推回 GitHub
```

## 快速开始

### 方式一：GitHub Actions 全自动（推荐，配一次永久生效）

1. 打开仓库 **Settings → Secrets and variables → Actions → New repository secret**，添加：
   - `DEEPSEEK_API_KEY`（DeepSeek 平台申请）
   - `OPENAI_API_KEY`（OpenAI 平台申请，Codex 适配器 + 默认评审模型用）
   - 可选：`DEEPSEEK_MODEL` / `OPENAI_MODEL` / 各自 `BASE_URL`
2. 完成。之后 Muse 只管 push 任务，云端自动干活、自动回写结果。
3. 手动触发/重跑：仓库 **Actions** 页 → agenthub 自动调度 → **Run workflow**。

> 注意：未配 Secrets 时任务仍会执行，但产出是"离线占位文本"（评审 REVIEW）。
> 请先配好 Secrets 再投正式任务。

### 方式二：本机运行

```bash
cd agent-hub
cp .env.example .env      # 填入 DEEPSEEK_API_KEY / OPENAI_API_KEY
python -m agenthub.main --selftest        # 冒烟自检（不联网不改仓库）
python -m agenthub.main --status          # 看适配器状态
python -m agenthub.main --once            # 跑一次
python -m agenthub.main --poll --interval 300   # 常驻轮询
```

本机模式下想自动推回 GitHub，设置环境变量 `AUTO_PUSH=true`（需要 git 凭据）。

## 任务文件格式

在 `tasks/` 下新建 `xxx.md`：

```markdown
# 任务：写一首古诗

- 指派给：deepseek

## 任务内容

写一首七言绝句，主题：冬夜。
```

`指派给` 支持：`deepseek`、`doubao`（豆包/火山方舟）、`codex`（可选）；
别名 `deepseek-harness`→deepseek、`豆包`/`ark`→doubao、`openai`→codex。
特殊值 `workbuddy`：任务由 WorkBuddy 本体在会话中认领处理（不走 API，网关跳过不占坑）。

## 离线演示

没配密钥也能跑通全流程：适配器自动进入「离线回显」模式，产出占位结果，
用于验证调度、写盘、评审、commit 整条链路。配好密钥后自动切换为真实调用。

## 环境变量一览

| 变量 | 默认 | 说明 |
|---|---|---|
| `HUB_REPO_PATH` | 自动探测 | 仓库本地路径；留空自动找（嵌套/并列布局均可） |
| `AUTO_PULL` | 本机 true / Actions false | 每轮先 git pull |
| `AUTO_COMMIT` | true | 有产出时自动 commit |
| `AUTO_PUSH` | false | commit 后自动 push（Actions 里设 true） |
| `REVIEWER` | codex | 评审用哪个适配器 |
| `DEEPSEEK_API_KEY` 等 | — | 密钥与端点，只从环境变量读 |

## 接入更多 AI

在 `agenthub/adapters.py` 里新增一个继承 `BaseAdapter` 的类，只要实现端点、
模型与密钥的环境变量名，再在 `build_registry()` 里 `register` 即可。任何兼容
OpenAI `/chat/completions` 的服务都能直接接。

## 安全

- 密钥只在 `os.environ` 中读取，不写文件、不打日志；Actions 模式走 GitHub Secrets。
- 凭证不嵌入 git remote；push 需要认证时请单独配置凭据或走 GitHub 连接器。
- 结果回写 commit 带 `[skip ci]` + workflow paths 过滤，双保险防自我触发。
- 提交前确认 `.env` 未被提交，仓库里无 token 明文。

## 路线图

1. 评审 rubric 可配置化（按任务类型切换评分标准）
2. 失败重试与任务超时保护
3. 结果自动回写 issue / 通知 Muse（repository_dispatch）
4. GUI 桌面端适配器（反重力、豆包桌面版，靠 UI 自动化）

## 常驻运行器（Resident Runner）

让网关在云电脑上一直跑着，不用每次手动触发（PROJECT_PLAN 第 5 项）。

### 手动启动

```
双击仓库根目录的 scripts\start-resident.cmd
```

脚本行为：
- 自动最小化窗口后台运行 `python -m agenthub.main --poll`；
- 日志追加写 `agent-hub\data\logs\resident.log`（`data/` 不进 git）；
- **崩溃自动重启**：网关退出码非 0（崩溃）时等 30 秒自动重启；
- **干净停机**：在最小化窗口里按 Ctrl+C，网关以退出码 0 退出，脚本随之停止，不会误重启。

单轮保护（在网关进程内，`agenthub/resident.py`）：
- 任何一轮抛异常只影响本轮：捕获、写审计日志 `runner_error`、进程继续；
- 连续失败按指数退避（基间隔 × 2^n），封顶 1800 秒节流，不会刷屏；
- 每轮结束写心跳 `agent-hub\data\heartbeat.json`（上次运行时间 / 状态 /
  连续失败次数 / 队列深度 / 下次运行延迟），`--status` 会读取展示。

### 开机自启（Windows 任务计划程序，手动配置步骤）

1. Win + R 输入 `taskschd.msc` 打开"任务计划程序"；
2. 右侧"操作"栏点"创建基本任务"，名称填 `agenthub-resident`；
3. 触发器选"计算机启动时"（或"登录时"，二选一：登录时更稳妥，有用户会话）；
4. 操作选"启动程序"，程序填：
   `C:\Users\<你>\...\muse-work-hub\scripts\start-resident.cmd`（用绝对路径）；
5. 建议勾选属性里的"不管用户是否登录都要运行"仅在用"计算机启动时"触发时需要；
   用"登录时"触发则保持默认即可；
6. 完成后可在任务列表右键"运行"验证：最小化窗口出现、
   `agent-hub\data\heartbeat.json` 开始按轮刷新即说明正常。

> 本仓库只提供步骤说明，不会替你修改系统设置。
