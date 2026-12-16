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
