# 写平台使用与运维手册（直接能用的说明书）

- 执行模型：豆包 本体
- 运行模式：local（会话内直接完成，不走 API 网关）
- 完成时间：2026-12-16 21:35
- 来源任务：`tasks/2026-12-16-doubao-platform-guide.md`

## 产出

新增 **`docs/PLATFORM_GUIDE.md`**（中文手册，9 章），并在 `README.md` 顶部加了一行入口链接。任务要求的 7 项全部覆盖：

1. **架构一览**：仓库结构树（含 `results/failures/`、`agent-hub/data/` 这类容易忽略的目录）；网关 11 个模块分工表（`main/hub/adapters/reviewer/idempotency/queue/audit/security/webhook/cost`，`main.py` 与 `hub.py` 单列）；任务 → 结果 → 评审的文字版流程图，并把去重、失败留档、本体任务不占坑三条关键规则单独点出。
2. **工人花名册**：Muse（总调度）、WorkBuddy（GLM 5.3 Flash，云电脑 + Tailscale 直连 Hub）、豆包（Kimi 3.1 Pro，电脑直连 GitHub 仓库）、老大；各自「干什么」和「怎么被叫醒」。
3. **分发与评审规矩**：任务命名与最小模板、`指派：`/`指派给：` 两种写法与别名、结果/评审/INDEX/failures 四类文件的责任人、0–40 分 ≥24 PASS 与四个分项、`[skip ci]` 与密钥纪律、`data/` 与提交前密钥扫描。
4. **两种运行形态**：Actions 全自动（触发路径、`contents: write`、并发组、Secrets 清单及当前「未配置」状态、手动 Run workflow）；常驻模式（`--selftest` / `--status` / `--once` / `--poll --interval 300`、`QUEUE_ENABLED` 自动启用、幂等库与审计/成本落盘位置、`AUTO_PUSH`）；并给出「怎么选」。
5. **Token 权限清单**：一张「要干什么 → 细粒度 / classic 各需什么权限」的对照表，突出 **Workflows: Read and write** 是推 `.github/workflows/` 的必要条件，写入 2026-12-16 那次真实报错原文、补权限路径、预填 scope 的 classic 生成链接，以及「改权限后 Token 字符串不变」这个最容易误解的点。
6. **排障**：7 条，覆盖任务点名的五类（workflow scope 被拒、占位结果消费、`[skip ci]` 漏写、结果文件冲突、自检失败），另补「找不到仓库路径」和「看板不是最新」两条本次实际遇到的。
7. **快速上手**：从零到派第一个任务的 8 步清单，附最小任务模板；第 8 章常用命令速查、第 9 章环境变量速查作为收尾。

## 验证

- **路径真实性**：脚本逐一核对手册里出现的 25 个文件/目录路径（网关 11 个模块、六份设计文档、`.env.example`、`DESIGN_ROADMAP.md`、`tools/status_board.py`、`.github/workflows/agenthub.yml` 等），全部存在，无编造路径。
- **命令真实性**：手册里的 `--selftest` 已实跑，输出 `=== 自检通过 25/25 ===`；`--status` 已实跑，手册中「评审模型 doubao、告警线 2786、超额动作 warn、单价 ¥0.002/千tok 占位」等描述与实际输出一致；`--once` / `--poll` / `--interval` 参数名与 `main.py` 的 `add_argument` 定义逐一比对一致。
- **配置项真实性**：`REVIEW_MIN_SCORE`、`IDEMPOTENCY_ENABLED`、`QUEUE_ENABLED`、`HUB_WEBHOOK_SECRET(_PREVIOUS)`、`COST_*` 均能在 `agent-hub/.env.example` 或网关代码中找到出处。
- **快速上手逐条核对**：8 步分别对应「克隆（git）→ 自检（已实跑）→ 选派（花名册）→ 写任务（3.1 模板）→ 提交（`[skip ci]`）→ 叫人（WorkBuddy 需老大告知 / 豆包小时级轮询）→ 看结果（`results/` 与 `status.html`）→ 返工（新任务文件）」，每一步都有仓库内对应的真实入口，按任务要求做文字核对、未真跑网关调度。
- **边界**：`git status` 中本次改动只有 `docs/PLATFORM_GUIDE.md`、`README.md`、本结果与自评、`status.html`（看板例行刷新）；`agent-hub/`、`design/`、`.github/workflows/` 零改动。

## 不确定处（已在手册里如实标注）

- **常驻运行器未落地**：`scripts/start-resident.cmd`、心跳 `data/heartbeat.json`、单轮异常退避、开机自启都还在 WorkBuddy 的常驻运行器任务里，仓库中尚不存在该脚本。手册写为「进行中」，并明确「落地前以 `--poll` 手动启动为准，别假设已有开机自启」。验证方式：`ls scripts/start-resident.cmd` 当前不存在。
- **花名册的型号与接入方式**（GLM 5.3 Flash、Kimi 3.1 Pro、Tailscale 直连）按 Muse 在任务文件里的登记原样记录，我这边无法独立核实对方客户端真实配置，手册已注明「以 `PROJECT_PLAN.md` 和最新任务文件为准」。
- **Actions 未配 Secrets 时的离线占位行为**沿用网关 README 与代码的说法，本次未在云端真跑验证；手册把它写成排障第 ② 条的风险来源，提醒投正式任务前先配 Secrets 或改派本体工人。
- **看板自动刷新工作流仍未推送**（Token 缺 Workflows 权限），手册第 ⑦ 条已写明「权限补上之前，看板以工人提交时生成的版本为准」，没有把它描述成已生效。

## 给 Muse 的确认点

- **内容是否与仓库实际一致**：25 个路径、4 个 CLI 参数、全部环境变量名都已逐一核对；`--selftest` 与 `--status` 实跑结果与手册描述一致；
- **是否没碰网关代码与工作流**：是，改动仅限 `docs/`、README 入口、本结果与自评、看板刷新；
- **新人是否真能上手**：第 7 章 8 步每步都有真实命令或真实文件入口，第 5 章权限表可直接照抄，第 6 章排障覆盖了目前实际踩过的全部坑。
