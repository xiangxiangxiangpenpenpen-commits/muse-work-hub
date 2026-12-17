# 平台使用与运维手册（muse-work-hub）

> 写给老大和新人：拿到这本就能派任务、看结果、处理常见故障。
> 更新：2026-12-17 · 适用分支 `main` · 内容以仓库实际文件为准，没实现的功能会明确标注「未实现 / 进行中」。

---

## 0. 一分钟看懂

把 GitHub 仓库当成「任务总线」：

**老大说话 → Muse 分工派任务（写进 `tasks/`）→ 工人干活（WorkBuddy / 豆包）→ 结果写回 `results/` → Muse 评审打分 → 不满意就再派一轮。**

你日常只用三个动作：**看 `tasks/`（派了什么）、看 `results/`（干得怎么样）、看 `status.html`（整体进度）。**

---

## 1. 架构一览

### 1.1 仓库结构

```
muse-work-hub/
├── tasks/                     # 任务发源地：Muse 每派一个任务就加一个 .md
├── results/                   # 工人的交付：结果 + 自评/评审
│   ├── INDEX.md               # 网关自动刷新的结果索引（勿手改）
│   └── failures/              # 失败留档 <任务>.failed.md（出现失败才会有此目录）
├── agent-hub/                 # 网关代码（调度器本体）
│   ├── agenthub/              # 各模块 .py
│   ├── .env.example           # 环境变量模板，复制成 .env 再填（.env 不进 git）
│   ├── requirements.txt
│   ├── DESIGN_ROADMAP.md      # 接口与路线图约定
│   └── data/                  # 运行时产物（幂等库、队列、审计日志、成本记录），被 .gitignore 排除
├── design/                    # 六份设计文档（01 队列 / 02 DAG / 03 幂等 / 04 接收端 / 05 成本 / 06 安全）
├── docs/                      # 本手册所在目录
├── tools/status_board.py      # 状态看板生成器（标准库，只读仓库）
├── status.html                # 看板产物，手机/电脑浏览器直接打开
├── .github/workflows/
│   ├── agenthub.yml           # 网关云端全自动
│   └── status-board.yml       # 看板自动刷新（已上线：Actions 绿勾，bot 自动回写）
└── PROJECT_PLAN.md            # 分工、现状、下一步
```

### 1.2 网关模块分工（`agent-hub/agenthub/`，共 12 个 `.py` 文件）

| 文件 | 干什么 |
|---|---|
| `__init__.py` | 包定义与版本号（`__version__`）；不含调度逻辑 |
| `main.py` | 命令行入口：`--once` / `--poll` / `--status` / `--selftest`，常驻轮询循环、队列消费 |
| `resident.py` | 常驻运行器：单轮异常隔离、指数退避、健康状态与 `heartbeat.json` 心跳读写 |
| `hub.py` | 调度核心：找仓库、解析任务、去重、调用适配器、写结果、失败留档、自动 commit/push |
| `adapters.py` | AI 适配器：deepseek / doubao(Ark) / codex，OpenAI 兼容接口，未配 key 自动离线降级 |
| `reviewer.py` | 评审：解析模型返回的 JSON 分数、生成评审 md、VERDICT 结论头、PASS 阈值 |
| `idempotency.py` | 幂等：SQLite 投递记录、原子领取、超时回收、TTL 清理（常驻模式用） |
| `queue.py` | 文件队列：JSONL 追加日志、ack/重试/死信、崩溃续跑（仅常驻模式） |
| `audit.py` | 审计日志：`agent-hub/data/audit.log.jsonl`，敏感字段不落盘 |
| `security.py` | 密钥扫描（`github_pat_` / `ghp_` / `sk-` / `AKIA`），提交前拦截 |
| `webhook.py` | Webhook 信号：签名校验、双 secret 轮换、防重放（锦上添花项） |
| `cost.py` | 成本看板：用量计数、按月汇总、阈值告警，单价走配置 |

> 当前状态：v0.2 遗留的 6 项问题已核查修复，网关自检为 **36/36**；`results/INDEX.md` 已改为自评 / 独立评审双列，运行 `tools/status_board.py` 与看板一起刷新；旧网关写入器的兼容边界见 3.2。

### 1.3 任务 → 结果 → 评审 的流转

```
Muse 写 tasks/<日期>-<角色>-<主题>.md 并 push
        │
        ├─ 云端：push 命中 tasks/** 或 agent-hub/** → Actions 自动跑网关
        └─ 本地：工人（WorkBuddy / 豆包）按约定 git pull，claim 认领自己的任务
        │
        ▼
解析「指派(给)：xxx」→ 决定谁干
        │
        ▼
干活 → 写 results/<任务名>.result.md
     → 写 results/<任务名>.review.md（首行 VERDICT + 总分）
     → release 释放认领 → 显式路径 commit（带 [skip ci]）→ push
        │
        ▼
Muse pull → 独立评审 → 通过就派下一个任务，不通过就派返工任务
```

**去重规则**：只要 `results/<任务名>.result.md` 已存在，网关就跳过这个任务（不会重跑）。
**失败规则**：执行失败不写结果文件，只往 `results/failures/<任务名>.failed.md` 追加留档，所以下一轮还会重试。
**本体任务**：指派 `workbuddy` 的任务由 WorkBuddy 在会话里自己干，网关跳过不占坑；豆包同理，走本地直连仓库。

---

## 2. 工人花名册

| 谁 | 登记形态 | 干什么 | 怎么被叫醒 |
|---|---|---|---|
| **Muse（总调度）** | 云端 | 分工、派任务、独立评审（0–40 分）、汇总、管仓库、修网关 | 老大叫它；它自己轮询拉结果 |
| **豆包（主力）** | Kimi 3.1 Pro，电脑直连 GitHub 仓库 | 重活：网关核心代码、复杂实现、看板、文档手册、备用评审 | 定时轮询仓库（每小时）+ 老大直接吩咐 |
| **WorkBuddy（轻活）** | GLM 5.3 Flash，云电脑 + Tailscale 直连 Hub | 轻活 / 例行小任务、自评；要积分，省着用 | 老大告诉它一声「拉任务」 |
| **老大** | 人 | 拍板、给 key、检查成果 | — |

> 花名册的型号与接入方式按 Muse 在任务里的登记原样记录；如有变动，以 `PROJECT_PLAN.md` 和最新任务文件为准。

---

## 3. 分发与评审规矩

### 3.1 任务怎么写（`tasks/`）

文件名建议 `<日期>-<角色>-<主题>.md`，例如 `tasks/2026-12-16-doubao-platform-guide.md`。新任务由 Muse 发出时就带 front-matter 状态头，最小模板：

```markdown
---
status: open        # open | claimed | done | cancelled
assignee: doubao
claimed_by: ""
updated_at: 2026-12-17T00:00:00+08:00
---
# 任务：写一首古诗

指派给：doubao

## 要做的事

写一首七言绝句，主题：冬夜。

## 交付

- 结果写 results/2026-12-16-doubao-gushi.result.md
- 自评写 results/2026-12-16-doubao-gushi.review.md
```

- 状态头字段只写 `status / assignee / claimed_by / updated_at`；派活、改派、认领、完成的状态变化只改这个头，不在正文另写一套状态。扫描器的新口径只读头。
- 更新任务状态必须**原地修改唯一 front-matter 块**，禁止追加第二个 `---` 块；解析层只认首块并对额外样块告警（真实事故：`c4ace1f` 的 offline-e2e 任务头曾因双块把 done 失真为 open）。
- **兼容期注意**：旧网关与旧看板仍可能解析正文 `指派：` / `指派给：`；在扫描器另行改造前，新任务保留正文指派行，不能只留 front-matter。`cancelled` 任务还要在正文开头明确写“取消通知”，避免旧消费者误执行。
- 适配器别名：`豆包` / `ark` → doubao，`deepseek-harness` → deepseek，`openai` → codex；
- 任务里写清**约束**（不许碰哪些目录）和**交付路径**，工人才不会越界。

**开工前先认领，完成或放弃都释放：**

```bash
python3 tools/claim.py claim <任务名> <worker>   # 默认 TTL 2 小时
python3 tools/claim.py check <任务名>            # 查单个；list 查全部活跃锁
python3 tools/claim.py release <任务名>
```

- 认领会原子创建 `tasks/<任务名>.claim.json`；已有未过期锁时拒绝重复认领，过期锁可被接管。锁文件要显式提交并推送，其他工人才能看见。
- 工人认领后把状态头改为 `status: claimed`、填写 `claimed_by` 和 `updated_at`；交付时改为 `done` 并 release。放弃时也 release，状态头交 Muse 决定改回 `open` 或改派。
- 改派顺序固定为：**Muse 先 release / 删除旧 claim，再改状态头的 `assignee` 与 `claimed_by`**；不要先改人后删锁。
- 长任务要及时提交可复核的进展；锁过期后别人可以接管。若已被接管，以最新 claim 为准，不覆盖对方成果。

### 3.2 结果与评审（`results/`）

| 文件 | 谁写 | 说明 |
|---|---|---|
| `<任务名>.result.md` | 工人 | 做了什么、怎么验证、已知限制、给 Muse 的确认点；正文不能为空 |
| `<任务名>.review.md` | 工人自评 + Muse / 第三方独立评审 | 首行保留工人自评，独立评分追加到“独立评审”段，两栏不互相覆盖 |
| `INDEX.md` | `tools/status_board.py` 刷新 | 显示完成判定、自评、独立评审两列；不要手改 |
| `failures/<任务名>.failed.md` | 网关 | 执行失败追加留档；解析失败另写 `<stem>.<sha8>.failed.md`，sha8 取原文件内容 SHA-256 前 8 位，同内容已存在即跳过且幂等；均不参与结果去重 |

评审打分：0–40 分，**≥24 才能 PASS**，分项为完成度 / 正确性 / 质量 / 合规性（各 10 分）。阈值由 `REVIEW_MIN_SCORE` 控制，默认 24；看板发现总分低于 24 即使文本写 PASS 也强制按 REVIEW 处理。

**证据哈希口径（2026-12-17 起）：** 结果/证据文件如声明 SHA-256，一律按 **LF 归一化内容**（`\r\n`→`\n`）计算并在文中注明口径。仓库索引为 LF 而 Windows 工作树 checkout 为 CRLF（`git ls-files --eol` 可实证），直接对本地文件求哈希会与声明值不符，产生假差异（2026-12-17 usage-container-review 轮实际发生，核验多绕一步）。

**测试断言禁止依赖平台隐式换行翻译（2026-12-18 起）：** 自测断言不得对含 `\n` 的文本做逐字节/逐字匹配，除非构造时显式固定 `newline` 参数——`io.TextIOWrapper` 默认 `newline=None` 会在 Windows 把写入的 `\n` 翻译为 `\r\n`，同类断言 Linux 过、Windows 必败（2026-12-18 realcheck-console-utf8 独立验收实际发生，selftest 第 5 项 Windows rc=1）。断言前归一或显式 `newline="\n"` 构造，二者选一并注明根因。

**工人自评格式（首行）：**

```markdown
**VERDICT: PASS** · 总分 35 / 40 · 评审：doubao(self) · 评审人：self

# 自评：任务名称

正文：分项、证据、扣分点与已知限制。
```

**Muse / 第三方独立评审追加格式（同一个 review 文件末尾）：**

```markdown
## 独立评审

**VERDICT: PASS** · 总分 37 / 40 · 评审人：Muse

- 评审时间：2026-12-17T00:30:00+08:00
- 评语：独立核对了哪些证据、是否采纳、需要返工什么。
```

第三方评审把 `评审人：Muse` 改为 `评审人：第三方`，并另写一行评审模型 / 机构。**格式硬性口径**：段标题必须精确为 `## 独立评审`（不带后缀），评审人签名必须是 `self` / `Muse` / `第三方` 三选一——`tools/status_board.py` 的 `reviewer_kind()` 只认这三个枚举，写 `评审人：WorkBuddy` 这类其它署名会整段不被识别（真实事故：2026-12-17 三份 WorkBuddy 独立评审因格式不合规被看板判为"待独立评审"）。需要重新独立评审时，在同一“独立评审”段末尾追加最新完整 VERDICT 行与评语；看板取该段最后一个 VERDICT，工人首行自评分保持不动。

**完成判定不再等同于“结果文件存在”：**

1. 结果正文非空、评审中有 VERDICT 行、结果 / 评审与任务名匹配；
2. Muse 或第三方署名的独立评审为 PASS 且总分 ≥24，才计“已完成”；
3. 纯自评、未署名评审、`none / fallback` 一律计“待独立评审”；低于 24 或独立评审不通过计“REVIEW 回炉”；
4. 带 `placeholder_invalid: true` 的离线占位计“占位作废、未完成”，不占完成数，也不作为真实返工评分；
5. `status.html` 顶部显示生成时间和距今时长，打开超过 24 小时的快照会提示运行 `python tools/status_board.py` 刷新。

**兼容边界**：本轮不改网关核心。旧网关里的 INDEX 生成器仍可能按旧单列口径重写文件；若发生，运行 `python3 tools/status_board.py` 可同时恢复双列 INDEX 与看板。让旧网关原生写入新口径、识别 `cancelled` 和显式结果路径，需要另派网关任务。旧网关只按 canonical 结果文件去重，因此已作废的 canonical 占位暂保留为墓碑，不能直接删除。

**实测要求（P1-5）**：涉及启动脚本 / CLI / 开机自启的任务，交付**必须附一次真实环境冒烟记录**（日志片段即可，写进 `.result.md`）；"代码与文档已交付"不等于"已实测可用"。评审时"是否实测"计入正确性项——未实测的不得给该项满分。反面案例：常驻运行器审过 37/40 却从没双击跑过，一跑就发现 `cd /d "%HUB_DIR"` 漏了尾部 `%`，而 `--selftest` 当时只测 Python 模块、没覆盖 `.cmd`，34/34 全过也没抓到；现已补上脚本静态检查（selftest 36/36）。

### 3.3 提交规矩

- **提交信息一律带 `[skip ci]`**，避免自己的回写又触发 Actions 空跑或自我循环；
- **一律显式路径暂存，禁用 `git add -A` / `git add .`**。例如：`git add tasks/xxx.md results/xxx.result.md results/xxx.review.md`；认领锁、工具或文档改动也要逐项列路径，避免误收其他工人的临时文件；
- 密钥只走环境变量 / GitHub Secrets，**任何 token、key 都不进文件、不进提交**；
- `agent-hub/data/`（幂等库、队列、审计、成本记录）已被 `.gitignore` 排除，不要强制 `git add -f`；
- 提交前网关会扫 `github_pat_` / `ghp_` / `sk-` / `AKIA` 特征串，命中会拒绝提交。

### 3.4 仓库一致性体检（只读）

```bash
python3 tools/repo_doctor.py              # 检查真实仓库，只输出报告，不改文件
python3 tools/repo_doctor.py --selftest   # 在系统临时目录跑正反例，结束后清理
```

检查任务标题 / 指派、结果与评审命名、VERDICT / 分数 / 评审人、双评审 INDEX 一致性、README / 手册 / 结果文件的仓库相对链接，以及 Git 跟踪文件的高置信度密钥模式。密钥项只显示**规则名、文件、行号**，不会显示匹配内容。Markdown 坏链接属于确定问题；反引号中的示例、运行时或已清理路径只列为“需 Muse 判断”，避免把历史证据误报成代码错误。

报告分三类：**确定问题**（结构或一致性错误）、**需 Muse 判断**（待回写、待独立评审、旧命名、占位墓碑等）、**工具限制**（无法读取或无法扫描）。退出码：`0` = 无确定问题；`1` = 有确定问题或自测失败；`2` = 工具执行异常。适合以后接 CI，但当前默认只读、不联网、不自动修复，也不在仓库生成报告文件。

**复跑计数硬性口径**：结果文件引用体检复跑的任务数、确定问题数或需 Muse 判断数时，必须附对应逐项清单，或注明快照 commit 与执行时点，禁止只报数字。

### 3.5 无密钥、隔离式端到端演练（与 `--selftest` 分工）

```bash
python3 tools/e2e_drill.py
```

- `--selftest`：验证模块、内部函数与临时对象行为，适合快速回归；**不等于真实 CLI 链路验收**。
- dispatch 三套自测证据：在真实仓库运行 `dispatch.py --selftest`、`dispatch_server.py --selftest` 或 `dispatch_e2e.py` 后，逐项 OK 与总分摘要会连同时间戳、git HEAD 前 8 位追加到 `results/evidence/<日期>-<名称>.txt`，不覆盖历史；`--repo` 指向他处或无 origin 的临时隔离副本不写证据文件。
- `e2e_drill.py`：从当前 HEAD 本地 clone 到系统临时目录，移除临时远端、清空 key 相关环境，真实执行两轮 `python -m agenthub.main --once`，覆盖任务扫描、离线结果、fallback 评审、自动 commit、`[skip ci]`、跳过 push、第二轮去重、坏任务隔离与审计。
- 隔离约束：只允许 file 协议；`AUTO_PUSH=false`、`AUTO_PULL=false`；临时 `.env` 不存在；不联网、不调用真实模型、不 push。报告只写 stdout，临时目录自动清理。
- 真实仓库保护：演练前后比较全工作树逐文件 SHA-256 与 HEAD；任何变化都会 FAIL。
- 报告口径：`PASS` 为实测通过；`GAP` 为已发现但本工具无权修复的网关行为缺口；`FAIL` 或工具异常退出 1，全部断言通过退出 0。已知 GAP 是“不可解析任务有 `task_skipped` 审计，但没有 `results/failures/*.failed.md`”，是否补齐由 Muse 决定。

---

## 4. 两种运行形态

### 形态 A：GitHub Actions 全自动（云端，无需开机）

- 触发：`push` 且改动命中 `tasks/**` 或 `agent-hub/**`；也支持手动 `workflow_dispatch`；
- 流程：检出 → 装依赖 → `--selftest` → `--once` → 结果自动 commit + push（`AUTO_PUSH=true`）；
- 权限：`contents: write`（用 `GITHUB_TOKEN` 回写），并发组 `agenthub`；
- Secrets（仓库 **Settings → Secrets and variables → Actions**）：

| 名称 | 用途 | 现在状态 |
|---|---|---|
| `DEEPSEEK_API_KEY` | DeepSeek 适配器 | 未配置（暂不申请） |
| `ARK_API_KEY` | 豆包 / 火山方舟适配器 | 未配置（N5 真实 API 联调已取消，豆包改为本地直连仓库） |
| `OPENAI_API_KEY` | Codex 适配器 | 未配置 |
| `DEEPSEEK_BASE_URL` / `DEEPSEEK_MODEL` / `ARK_BASE_URL` / `ARK_MODEL` / `OPENAI_BASE_URL` / `OPENAI_MODEL` | 端点与型号覆盖 | 可选 |

> **未配 Secrets 也能跑**，但产出是离线占位文本，不是真 AI 干活。投正式任务前先确认这一点，免得占位结果被当成完成品（见排障第 2 条）。

手动跑 / 重跑：仓库 **Actions → agenthub 自动调度 → Run workflow**。

### 形态 B：常驻模式（云电脑一直跑）

```bash
cd agent-hub
cp .env.example .env          # 需要 API 时才填 key；不填就是离线降级
python -m agenthub.main --selftest          # 先自检，当前 36/36
python -m agenthub.main --status            # 看适配器、配置、成本、队列状态
python -m agenthub.main --once              # 跑一轮试试
python -m agenthub.main --poll --interval 300   # 常驻，每 300 秒一轮（默认就是 300）
```

- `--poll` 会自动启用文件队列（`QUEUE_ENABLED=true`，可显式设 `false` 关掉）；每轮先消费队列再跑 `_run`；
- 幂等库：`agent-hub/data/idempotency.db`（WAL 模式，不进 git）；
- 想自动推回 GitHub：`AUTO_PUSH=true`（本机要配好 git 凭据）；
- 运行痕迹都在 `agent-hub/data/`：审计 `audit.log.jsonl`、成本 `cost.jsonl`；
- **常驻运行器已交付**（WorkBuddy 实现，Muse 在项目计划与后续任务中登记 **37/40 PASS**）：支持单轮异常不死、指数退避、心跳 `data/heartbeat.json`；Windows 下双击 `scripts/start-resident.cmd`（或在 cmd 执行 `scripts\start-resident.cmd`）即可最小化启动，崩溃退出码非 0 时 30 秒后重启，Ctrl+C 干净退出则不重启，日志写 `agent-hub/data/logs/resident.log`；
- 开机自启步骤见 `agent-hub/README.md` 的 Resident Runner 一节。**代码与文档交付不等于 Windows 云电脑实测已完成**，实际启动、Ctrl+C 与开机自启菜单核对由后续专项任务验收。

### 桌面调度网关（轨道 A：投递后排队）

1. **起本地 HTTP 服务**（默认 `127.0.0.1:8765`，只负责投递与查询）：
   ```bash
   python tools/dispatch_server.py
   ```
2. **不用服务也能投递**：以下 `--direct` 与 HTTP 共用同一套落盘、幂等和显式提交逻辑：
   ```bash
   python tools/dispatch.py submit --direct --assignee doubao --title "实现 XX" --body-file task.md
   ```
3. **接 Windows 任务计划程序**：新建每小时触发的操作，程序填仓库内 `scripts\dispatch-task.cmd`，参数用 `status` 或 `health`；要投递则直接执行：
   ```bat
   scripts\dispatch-task.cmd submit "任务标题" "C:\绝对路径\body.md"
   scripts\dispatch-task.cmd status
   scripts\dispatch-task.cmd health
   ```
   脚本从 `%~dp0` 推导仓库绝对路径、解析本机 Python 绝对路径，日志追加到 `agent-hub/data/logs/dispatch.log`。缺参数或文件会打印用法/错误并退出，不做危险操作。`.cmd` 只支持 HTTP 投递；无后台服务时改用上面的 CLI `--direct`。

HTTP 速查：`GET /health` 查服务；`POST /task` 投递 JSON；`GET /status` 查 open 任务、活跃锁和最近结果。`DISPATCH_PORT` 可改端口；`DISPATCH_TOKEN` 存在时 POST 必须带 `Authorization: Bearer <token>`，只读端点免鉴权。服务只允许回环绑定与访问，不监听公网。

**不要误解为立即执行**：轨道 A 是“投递即排队”，工人下一轮拉取后才认领；`python tools/dispatch_e2e.py` 可在临时目录验证全链路。轨道 B 是老大本机 `codebuddy /login` 后可用 `--serve` / `-p` 的即时升级路径，详见 `docs/CLI_SCHEDULING_FINDINGS.md`，本手册不展开也不保存凭证。

**怎么选**：临时验证用 `--once`；要长期无人值守且电脑常开用形态 B；不想管电脑就用形态 A（需配 Secrets）。

---

## 5. Token 权限清单（重点，刚踩过坑）

| 要干什么 | 细粒度 PAT（Fine-grained）需要 | classic PAT 需要 |
|---|---|---|
| 克隆 / 拉取私有库 | Contents：**Read**（只读即可） | `repo` |
| 推任务、推结果、推文档 | Contents：**Read and write** | `repo` |
| **推 `.github/workflows/` 下的文件** | Contents：Read and write **＋ Workflows：Read and write** | `repo` **＋ `workflow`** |

要点：

- **2026-12-16 真实事故**：只有 Contents 读写，推状态看板自动刷新工作流时被拒：
  `refusing to allow a Personal Access Token to create or update workflow '.github/workflows/status-board.yml' without workflow scope`；
  绕过 git 直接调写入 API 也一样：`403 Resource not accessible by personal access token`。**这不是网络或代码问题，只能补权限。**
- 细粒度 PAT 建议 **Repository access → Only select repositories → 只勾 `muse-work-hub`**，别给全部仓库；
- 给现有细粒度 Token 补权限：Settings → Developer settings → **Fine-grained tokens** → 点开这把 → **Repository permissions → Workflows → Read and write** → 保存。**改权限后 Token 字符串不变**，不用重新分发；
- 也可以直接生成 classic：打开
  `https://github.com/settings/tokens/new?scopes=repo,workflow&description=muse-hub-workflow`（已预填两个 scope），拉到底点 **Generate token**，复制 `ghp_` 开头那串（只显示一次）；
- Token 等于账号钥匙：别贴群里、别写进仓库；泄露或不用时到 Token 页面 **Revoke / Delete**；注意过期时间，过期后所有用它的地方都会失效。

---

## 6. 排障

**① 推送被拒：`without workflow scope` / API 403**
原因：Token 缺工作流权限。处理：按第 5 节补 **Workflows: Read and write**（或 classic 勾 `workflow`）。补完直接重推即可，本地提交不会丢。

**② 任务被「离线占位」消费掉了**
现象：canonical 结果文件是 none/fallback 占位，旧网关仅因文件存在就跳过。
处理：标记单独一行 `placeholder_invalid: true`，看板与 INDEX 会显示“占位作废、未完成”。旧网关尚未识别取消状态和显式结果路径前，**保留作废墓碑，不要直接删除或改名**，否则会被重新消费；真实交付仍按任务指定路径保留。待网关支持新判定后，再由 Muse 安全清理墓碑。

**③ `[skip ci]` 漏写**
后果：这次回写可能多触发一轮 Actions（空跑或重复评审）。
处理：不用改历史，后续提交记得带上；如果发现任务被重复执行，先查是不是去重文件被删过。

**④ 结果文件冲突 / 推送被拒 `fetch first`**
原因：别人（WorkBuddy、Muse、bot）先推了新提交。
处理：`git pull --rebase origin main` → 有冲突就手工合并结果文件（两份内容都保留，别直接覆盖对方）→ 再推。**不要强推 `--force`。**

**⑤ 网关自检失败**
```bash
cd agent-hub && python -m agenthub.main --selftest
```
输出形如 `[35/36] 启动脚本 %VAR% 闭合 OK`，**最后一行是 `=== 自检通过 36/36 ===` 才算全过**。卡在第几项，就去查对应模块（任务解析→`hub.py`，队列→`queue.py`，成本→`cost.py`，安全→`security.py`/`audit.py`）；再跑 `--status` 核对配置、仓库路径、密钥状态。

**⑥ 网关找不到仓库 / 状态不对**
设 `HUB_REPO_PATH=<仓库本地绝对路径>`，或确认 `agent-hub` 就在 `muse-work-hub` 里面（自动探测依赖这个布局）。

**⑦ 看板不是最新**
手动刷新：`python3 tools/status_board.py`（仓库根目录），然后显式提交 `status.html` 与 `results/INDEX.md`。
自动刷新**已跑通**：`.github/workflows/status-board.yml` 已上线，Actions 实际运行绿勾，`status-board-bot` 会自动提交 `chore: 自动刷新状态看板 [skip ci]` 且只回写 `status.html`。发现内容滞后时仍可先手动生成，并到 Actions 页面核对最近一次运行状态。

---

## 7. 快速上手：从零到派第一个任务

1. **克隆**：`git clone <仓库地址> muse-work-hub && cd muse-work-hub`（私有库需配好 Token）。
2. **自检**：`cd agent-hub && python -m agenthub.main --selftest`，看到 `=== 自检通过 36/36 ===`；再 `python -m agenthub.main --status` 看适配器与配置。
3. **想清楚派给谁**：重活、复杂代码和文档手册找主力豆包；轻活 / 例行小任务找 WorkBuddy（省积分）；要真实 API 调用才需要配 Secrets。
4. **写任务**：回仓库根目录，按 3.1 的模板新建 `tasks/2026-12-16-doubao-demo.md`（演示路径，仅作示例，非真实存在的任务文件），写清指派、要做的事、约束、交付路径。
5. **提交**：`git add tasks/2026-12-16-doubao-demo.md && git commit -m "新任务：豆包做演示 [skip ci]" && git push origin main`。
6. **叫人**：WorkBuddy 要老大言语一声；豆包会按小时轮询自动认领，也可以直接吩咐。
7. **看结果**：`git pull` 后看 `results/2026-12-16-doubao-demo.result.md` 和同名 `.review.md`（演示路径，仅作示例，非真实存在的结果文件），或直接开 `status.html` 看状态行与分数。
8. **不满意就返工**：把扣分点写进一个新任务（命名如 `...-fix-xxx.md`）派回给同一工人；满意就派下一个任务。

---

## 8. 常用命令速查

| 目的 | 命令（注意所在目录） |
|---|---|
| 拉最新任务 | 仓库根目录：`git pull --rebase origin main` |
| 网关自检 | `agent-hub/`：`python -m agenthub.main --selftest` |
| 看网关状态 | `agent-hub/`：`python -m agenthub.main --status` |
| 跑一轮调度 | `agent-hub/`：`python -m agenthub.main --once` |
| 常驻轮询 | `agent-hub/`：`python -m agenthub.main --poll --interval 300` |
| 刷新看板 | 仓库根目录：`python3 tools/status_board.py` |
| 提交交付 | 仓库根目录：`git add tasks/xxx.md results/xxx.result.md results/xxx.review.md && git commit -m "说明 [skip ci]" && git push origin main`（按实际改动显式列路径，禁用 `-A`） |

---

## 9. 环境变量速查（完整模板见 `agent-hub/.env.example`）

| 变量 | 默认 | 说明 |
|---|---|---|
| `HUB_REPO_PATH` | 自动探测 | 仓库本地路径 |
| `AUTO_PULL` | 本机 true / Actions false | 每轮先 `git pull` |
| `AUTO_COMMIT` | true | 有产出自动 commit |
| `AUTO_PUSH` | false（Actions 里 true） | commit 后自动 push |
| `REVIEWER` | doubao | 用哪个适配器评审 |
| `REVIEW_MIN_SCORE` | 24 | PASS 分数线 |
| `IDEMPOTENCY_ENABLED` | true | 幂等 SQLite（仅常驻有意义） |
| `QUEUE_ENABLED` | `--poll` 时自动 true | 文件队列开关 |
| `COST_MONTHLY_LIMIT` | 2786 | 月度调用次数告警线 |
| `COST_LIMIT_ACTION` | warn | 超额只告警；`block` 则阻断新 API 调用 |
| `COST_PRICE_PER_1K` / `COST_PRICE_<适配器>_PER_1K` | 0.002（占位估算） | 单价，元/千 token，待真实账单校准 |
| `DEEPSEEK_API_KEY` / `ARK_API_KEY` / `OPENAI_API_KEY` | 空 | 密钥，只从环境变量读 |
| `HUB_WEBHOOK_SECRET` / `HUB_WEBHOOK_SECRET_PREVIOUS` | 空 | Webhook 签名与旧 secret 轮换 |
