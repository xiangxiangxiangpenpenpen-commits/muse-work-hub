# agenthub — 多智能体调度网关（MVP）

一个基于 GitHub 中转的轻量调度器：把 GitHub 仓库当成任务总线，轮询 `tasks/`，
按任务里的「指派给」字段分发给不同 AI 干活，结果写回 `results/`，再由评审模型打分。

> 目标场景：Muse 把任务 push 到 `tasks/` → 本网关拉取并调度 → 结果回传 →
> Codex/强模型评审 → Muse 查看结论。

## 当前状态

- ✅ 适配器层：DeepSeek、Codex（均走 OpenAI 兼容接口）
- ✅ 轮询调度、任务解析、结果写回、模型评审
- ⏳ Webhook 信号（MVP 暂用轮询，跑顺后再接）
- ⏳ GUI 桌面端自动化（反重力、豆包桌面版等，后续按需要接）

## 架构

```
Muse → push 任务到 tasks/
          ↓
     [轮询 git pull]
          ↓
     解析「指派给」
          ↓
   ┌──────┴──────┐
DeepSeek      Codex        ← 适配器层（统一 run 接口）
   └──────┬──────┘
   结果写 results/ + 评审文件
          ↓
   Codex 评审打分 → Muse 查看
```

## 快速开始

### 1. 配置密钥（不进 git）

```bash
cp .env.example .env
# 编辑 .env，填入 DEEPSEEK_API_KEY / OPENAI_API_KEY
```

密钥只在运行时从环境变量读取，`.env` 已被 `.gitignore` 排除，**不会提交到 GitHub**。

### 2. 查看状态

```bash
python -m agenthub.main --status
```

### 3. 跑一次

```bash
python -m agenthub.main --once
```

### 4. 常驻轮询（替代 Webhook 的 MVP 方案）

```bash
python -m agenthub.main --poll --interval 300
```

## 任务文件格式

在 `tasks/` 下新建 `xxx.md`：

```markdown
# 任务：写一首古诗

- 指派给：deepseek

## 任务内容

写一首七言绝句，主题：冬夜。
```

`指派给` 支持：`deepseek`、`codex`；别名 `deepseek-harness`→deepseek，
`workbuddy`→当前由 OpenAI 兼容端点代表（后续可替换成真实 WorkBuddy 适配器）。

## 离线演示

没配密钥也能跑通全流程：适配器自动进入「离线回显」模式，产出占位结果，
用于验证调度、写盘、评审、commit 整条链路。配好密钥后自动切换为真实调用。

## 接入更多 AI

在 `agenthub/adapters.py` 里新增一个继承 `BaseAdapter` 的类，只要实现端点、
模型与密钥的环境变量名，再在 `build_registry()` 里 `register` 即可。任何兼容
OpenAI `/chat/completions` 的服务都能直接接。

## 安全

- 密钥只在 `os.environ` 中读取，不写文件、不打日志。
- 凭证不嵌入 git remote；push 需要认证时请单独配置凭据或走 GitHub 连接器。
- 开源前确认 `.env` 未被提交，仓库里无 token 明文。

## 路线图

1. Webhook 触发（需要一个常在线、公网可达的接收端）
2. GUI 桌面端适配器（反重力、豆包桌面版，靠 UI 自动化）
3. 评审 rubric 可配置化、结果自动回写仓库 issue/PR
