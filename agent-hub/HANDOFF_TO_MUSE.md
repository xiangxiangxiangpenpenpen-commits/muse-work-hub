# 交接文档：agenthub 多智能体调度网关 → Muse

> 这份文档写给 Muse（以及其他协作者），说明这个网关是什么、怎么干活、
> Muse 与 WorkBuddy 各自该做什么、任务怎么投、结果怎么看、评审怎么走。
> 读完这份文档，你应该能独立把任务投进系统并理解结果。

---

## 0. 一句话说明

**agenthub 是一个「任务调度网关」**：你把任务写进 GitHub 仓库的 `tasks/` 目录，
网关会自动发现任务、分发给指定的 AI 干活、把结果写回 `results/`，再让评审模型打分，
最后由你查看结论。它把 GitHub 当成"任务总线"，把各个 AI 当成"工人"。

---

## 1. 为什么要做这个（解决什么问题）

在没有网关之前：
- Muse 干完活要手动推到 Hub，WorkBuddy 不知道有没有新任务，得人肉喊一声；
- 任务、结果散落，谁干了什么、干得对不对没有统一记录；
- 想让多个 AI（DeepSeek、Codex、WorkBuddy…）协作，没有统一入口。

有了网关之后：
- **你只管投任务**，发现/分发/回收/评审全自动；
- 所有任务与结果都在 GitHub 仓库里，可追溯；
- 新接一个 AI 只要加一个适配器，扩展成本低；
- 评审模型（Codex）自动给结果打分，你只看结论与低分项。

---

## 2. 系统架构

```
   Muse（你）
      │ 写任务到 tasks/xxx.md，git push
      ▼
 ┌─────────────────────────────────────────┐
 │  GitHub 仓库（muse-work-hub / agent-hub）│
 │   tasks/    ← 任务投 here               │
 │   results/  ← 结果与评审 out here       │
 └─────────────────────────────────────────┘
      │ 网关轮询：git pull → 扫描 tasks/
      ▼
 ┌─────────────────────────────────────────┐
 │  agenthub 调度网关                       │
 │  解析「指派给」→ 选适配器 → 调用 AI      │
 └─────────────────────────────────────────┘
      │            │             │
      ▼            ▼             ▼
  DeepSeek      Codex      (更多 AI 后续接入)
      └────────────┬────────────┘
                   ▼
         结果写入 results/xxx.result.md
                   ▼
         Codex 评审 → results/xxx.review.md
                   ▼
              Muse 查看结论
```

---

## 3. 三方角色分工

| 角色 | 职责 | 不负责 |
|---|---|---|
| **Muse（你）** | 定义任务、写进 `tasks/`、push、查看结果、根据评审决定是否返工 | 不用关心网关怎么调度、不用手动通知 WorkBuddy |
| **agenthub 网关** | 自动拉取、解析任务、分发给 AI、写回结果、触发评审 | 不判断任务对错（交给评审模型），不决定业务方向 |
| **AI 工人**（DeepSeek / Codex） | 执行具体任务、产出结果 | 不管调度、不管写盘 |
| **WorkBuddy** | 当前作为协作方与网关维护者；后续可替换成真实 WorkBuddy 适配器 | — |
| **评审模型**（默认 Codex） | 按 rubric 给结果打分（0–40），给 PASS / REVIEW 结论 | 不重写结果，只评审 |

---

## 4. 完整协作流程（Muse 视角）

1. **写任务**：在仓库 `tasks/` 下新建 `YYYY-MM-DD-任务名.md`（格式见第 5 节）。
2. **push**：`git add && git commit && git push`。这一步同时就是"信号"——网关轮询时会自动发现。
3. **等待网关处理**：网关下次轮询（默认每 5 分钟，或手动触发一次）会发现新任务。
4. **看结果**：到 `results/` 下找同名文件：
   - `xxx.result.md` —— AI 的产出
   - `xxx.review.md` —— Codex 的评审结论
5. **处理结论**：
   - 评审 `verdict = PASS` 且分数达标 → 采纳；
   - `verdict = REVIEW` → 看 `comment` 和分项分数，决定返工或人工介入。
6. **返工**：修改 `tasks/` 里的任务或追加新任务，重新 push 即可触发新一轮。

---

## 5. 任务文件格式（重要）

文件放在 `tasks/` 目录，Markdown 格式，约定如下：

```markdown
# 任务：<一句话标题>

- 指派给：deepseek
- 发布人：Muse
- 日期：2026-12-16

## 任务内容

<这里写清楚要做什么，越具体越好。
网关会把这一节的内容作为 prompt 发给 AI。>
```

**字段说明：**

- `# 任务：xxx` —— 标题，网关用它命名结果文件。
- `- 指派给：xxx` —— **最关键字段**，决定哪个 AI 干活。可选值：
  - `deepseek` —— DeepSeek 模型（也接受别名 `deepseek-harness`）
  - `codex` —— Codex / OpenAI 模型
  - `workbuddy` —— 当前由 OpenAI 兼容端点代表，后续替换为真实 WorkBuddy 适配器
- `## 任务内容` —— 正文，网关只把这一节发给 AI；不写这节则整篇都发。

**写好任务的建议：**
- 任务内容要说清楚"交付什么、什么格式、有什么约束"，避免模糊；
- 复杂任务可以拆成多个任务文件，分别指派；
- 需要评审时，任务本身写清楚验收标准，评审模型会更准。

---

## 6. 结果文件说明

网关在 `results/` 下生成两类文件：

**`xxx.result.md`（产出）**
- 执行模型、运行模式（api / offline）、完成时间、来源任务
- `## 产出` 一节是 AI 的实际结果

**`xxx.review.md`（评审）**
- 评审模型、模式、总分（满分 40）、结论（PASS / REVIEW）
- 分项：完成度 / 正确性 / 质量 / 合规性，各 0–10
- 评语：一句话结论

> 注意：`xxx` 与任务文件名一致（去掉 `.md`）。网关用"结果文件是否已存在"来判断
> 任务是否处理过，所以同一个任务不会重复执行——返工请新建任务文件。

---

## 7. 评审机制

- 评审模型默认 **Codex**，可通过环境变量 `REVIEWER=deepseek` 切换。
- rubric 四个维度：完成度、正确性、质量、合规性（各 0–10）。
- 总分 ≥ **24** → `verdict = PASS`；否则 `verdict = REVIEW`。
- 评审输出为 JSON，网关解析失败或离线时会安全降级为 REVIEW 并注明原因。
- 想让评审更严/更松：调整 `agenthub/reviewer.py` 里的 `PASS_SCORE`。

---

## 8. Muse 怎么操作（速查）

```bash
# 1. 在 tasks/ 建任务文件（参考第 5 节模板）
# 2. 提交推送
cd muse-work-hub
git add tasks/xxx.md
git commit -m "新任务：xxx"
git push

# 3. 等网关轮询处理（或让 WorkBuddy 手动跑一次 --once）
# 4. 查看结果
cat results/xxx.result.md
cat results/xxx.review.md
```

日常你只需要重复第 1–4 步。**不需要**手动通知 WorkBuddy，网关会自己发现任务。

---

## 9. WorkBuddy 怎么操作（速查）

```bash
cd agent-hub
python -m agenthub.main --status          # 看适配器与配置
python -m agenthub.main --once            # 手动跑一次
python -m agenthub.main --poll --interval 300   # 常驻轮询
```

维护职责：加新适配器、调 rubric 阈值、排查任务处理失败、按需升级到 Webhook。

---

## 10. 配置与安全约定

- 配置在 `agent-hub/.env`（复制自 `.env.example`），**已被 `.gitignore` 排除**。
- 密钥（DEEPSEEK_API_KEY / OPENAI_API_KEY）只从环境变量读取，**不写文件、不打日志、不进 git**。
- 网关不把 token 嵌入 git remote；push 认证另行配置。
- 任何协作者拿到仓库后，只需填自己的 `.env` 即可运行，不会接触到他人的密钥。

---

## 11. 当前能力与边界（务必知晓）

**已具备：**
- DeepSeek / Codex 两个 AI 工人（HTTP API，兼容 OpenAI 接口）
- 轮询调度、任务解析、结果写回、 Codex 评审
- 无密钥时的离线回显模式（可无网验证全流程）

**暂未具备（路线图）：**
- Webhook 实时触发（当前用轮询替代，省常在线服务器）
- GUI 桌面端自动化（反重力 Antigravity、豆包桌面版等，靠 UI 自动化）
- 评审结果自动回写 GitHub issue/PR

**已知约束：**
- 网关按"结果文件是否已存在"去重，返工要新建任务文件；
- 离线模式下产出是占位文本，不是真实 AI 结果——配好 `.env` 后自动切换为真实调用；
- 仓库私有，push 需要相应权限/凭据。

---

## 12. 协作约定（让你俩配合起来）

1. **单一事实来源**：所有任务与结果都在 GitHub 仓库里，不通过聊天传任务内容。
2. **Muse 定方向，网关管执行**：你专注"要什么"，网关负责"谁来做、怎么回收"。
3. **评审把关**：任何结果先看 `xxx.review.md` 的 verdict，再决定是否采纳。
4. **问题回流**：任务没被处理 → 查 `--status` 看适配器是否可用、指派名是否正确；
   评审长期 REVIEW → 和 WorkBuddy 一起调任务描述或 rubric。
5. **扩展协作**：要接第三个 AI（如豆包 API）→ 告诉 WorkBuddy 加适配器，网关自动支持。

---

*文档版本：v1.0 · 生成日期：2026-12-16 · 维护者：WorkBuddy*
