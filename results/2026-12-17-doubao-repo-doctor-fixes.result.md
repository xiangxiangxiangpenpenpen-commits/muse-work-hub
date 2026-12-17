# 仓库体检 7 项整改与 38 项处置意见

来源任务：`tasks/2026-12-17-doubao-repo-doctor-fixes.md`

## 口径与依据

- 在首跑提交 `cbb8c05` 的临时工作树重放 `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`，得到原始 **任务 28 / 确定问题 7 / 需 Muse 判断 38 / 工具限制 0**，避免用后续仓库状态猜测清单。
- 首跑原文实际逐项列出 **22 个自评待独立项 + 11 个反引号路径 + 5 个其它项 = 38**；任务书中的“21 / 其余 7”与原文清单数量不一致，本结果以可重放的 38 条原文为准。
- 后续处置表只给意见，未修改这 38 项涉及的历史文件；实际改动仅限下述 7 个确定问题所需文件，以及本任务正常交付、状态和看板文件。

## 7 个确定问题实际整改

| 项 | 文件 | 原文依据与实际改动 |
|---|---|---|
| 1 | `results/2026-12-16-doubao-status-auto-refresh-retry.review.md` | 新建补记自评 **PASS 39/40 · doubao(self)**。任务真实结果位于此别名文件；内容明确记录工作流已推送、Actions completed/success、bot 回写且仅改 status.html。扣 1 分因本次未重新调用 GitHub API 复验历史运行。canonical `2026-12-16-doubao-workflow-retry.result.md` 与 `.review.md` 是作废墓碑，未覆盖。 |
| 2–3 | `results/2026-12-15-gushi.review.md` | 首行补 **PASS · 35/40 · 评审人：Muse**；35 分来自原分项 9+9+8+9 和原“总分 35 / 40”，PASS 与 Muse 均来自原文。 |
| 4 | `results/2026-12-16-workbuddy-resident-smoke.review.md` | 首行保留原 **PASS 38/40**，仅补 `评审：workbuddy(self)`；标题明确为自评。 |
| 5 | `results/2026-12-17-workbuddy-loop-checker.review.md` | 首行保留原 **PASS 37/40**，仅补 `评审：workbuddy(self)`；标题与两轮说明均明确为自评。 |
| 6 | `results/2026-12-17-workbuddy-proposals-tracker.review.md` | 首行保留原 **PASS 38/40**，仅补 `评审：workbuddy(self)`；标题明确为自评。 |
| 7 | `results/2026-12-17-workbuddy-smoke-checks.review.md` | 首行保留原 **PASS 38/40**，仅补 `评审：workbuddy(self)`；标题明确为自评。 |

没有把上述 WorkBuddy 自评改成第三方评审，也没有给真实工作流补记独立验收；新增工作流自评仍等待 Muse / 第三方独立评审。

## 首跑 38 项逐条处置表（本表仅建议，未按表修改）

### A. 其它 5 项

| # | 项目 | 处置 | 理由 | 具体改动（待 Muse 拍板） |
|---:|---|---|---|---|
| 1 | `results/2026-12-15-gushi.md` 旧命名回退 | 保留原样 | 对应 `2026-12-15-workbuddy-gushi`，现有回退可正确关联，历史产出真实 | 不改名、不复制；仅在将来统一命名时同步任务显式路径与所有引用 |
| 2 | `tasks/2026-12-16-doubao-index-refresh.md` 等待评审 | 标注 | 结果已存在，缺的是可信评审而非补格式 | 由 Muse / 第三方读结果后补独立评审；无证据则维持待评审 |
| 3 | `tasks/2026-12-17-doubao-offline-e2e.md` 首跑时无结果 | 标注 | 这是首跑时的执行状态，不应倒填历史 | 首跑后若已交付则保留真实结果；否则实际执行后再写，不生成占位 PASS |
| 4 | `results/2026-12-16-doubao-workflow-retry.result.md` 作废墓碑 | 保留原样 | 旧网关按 canonical 路径防重，删除会触发重消费 | 暂不改；待旧网关支持显式结果路径与结构化完成判定后再安全删除 |
| 5 | `results/2026-12-16-doubao-workflow-retry.review.md` 作废墓碑 | 保留原样 | 明确说明 REVIEW/0 不参与质量统计，并与真实别名交付区分 | 暂不改；与结果墓碑同一迁移窗口处理，不能覆盖成独立 PASS |

### B. 只有自评或缺可机读独立评审的 22 项

统一原则：**建议后续补独立评审**。Muse / 第三方须阅读对应结果和证据后追加规范“独立评审”段；首跑后已经补齐的保留真实新评审，不重复打分。没有证据的维持“待独立评审”，不批量写 PASS、不改原自评分。

| # | 评审文件 | 处置 | 理由 | 具体改动（待 Muse 拍板） |
|---:|---|---|---|---|
| 6 | `results/2026-12-16-codex-design.review.md` | 标注 | 自评不能替代独立验收 | 补独立评审；无证据则维持现状 |
| 7 | `results/2026-12-16-doubao-guide-freshness.review.md` | 标注 | 同上 | 核对指南时效证据后补独立评审，否则不改 |
| 8 | `results/2026-12-16-doubao-platform-guide.review.md` | 标注 | 同上 | 核对文档与实际平台行为后补独立评审，否则不改 |
| 9 | `results/2026-12-16-doubao-platform-quickref.review.md` | 标注 | 同上 | 核对速查命令与路径后补独立评审，否则不改 |
| 10 | `results/2026-12-16-doubao-status-auto-refresh.review.md` | 标注 | 同上 | 核对真实 Actions / bot 证据后补独立评审，否则不改 |
| 11 | `results/2026-12-16-doubao-status-board.review.md` | 标注 | 同上 | 首跑后若已有独立段则保留；否则核看板证据再补 |
| 12 | `results/2026-12-16-workbuddy-cost-dashboard.review.md` | 标注 | 同上 | 首跑后若已有独立段则保留；否则核成本数据证据再补 |
| 13 | `results/2026-12-16-workbuddy-dag.review.md` | 标注 | 同上 | 复跑 DAG 用例后补独立评审，否则不改 |
| 14 | `results/2026-12-16-workbuddy-failure-handling.review.md` | 标注 | 同上 | 核失败归档与恢复证据后补独立评审，否则不改 |
| 15 | `results/2026-12-16-workbuddy-file-queue.review.md` | 标注 | 同上 | 核队列与防重证据后补独立评审，否则不改 |
| 16 | `results/2026-12-16-workbuddy-fix-design-docs.review.md` | 标注 | 同上 | 核文档差异后补独立评审，否则不改 |
| 17 | `results/2026-12-16-workbuddy-idempotency.review.md` | 标注 | 同上 | 复跑幂等边界后补独立评审，否则不改 |
| 18 | `results/2026-12-16-workbuddy-resident-runner.review.md` | 标注 | 同上 | 核心跳、退出和运行证据后补独立评审，否则不改 |
| 19 | `results/2026-12-16-workbuddy-resident-smoke.review.md` | 标注 | 本轮只补 self 署名，仍非独立完成 | 核 Windows 实测及 GUI 未测边界后补独立评审，否则维持待评审 |
| 20 | `results/2026-12-16-workbuddy-security-audit.review.md` | 标注 | 自评不能替代独立验收 | 核安全扫描范围与限制后补独立评审，否则不改 |
| 21 | `results/2026-12-16-workbuddy-v02-enhance.review.md` | 标注 | 同上 | 核 v0.2 功能回归后补独立评审，否则不改 |
| 22 | `results/2026-12-16-workbuddy-v02-fixes-audit.review.md` | 标注 | 同上 | 核修复审计证据后补独立评审，否则不改 |
| 23 | `results/2026-12-17-doubao-repo-doctor.review.md` | 标注 | 同上 | 独立复跑首跑、selftest 与只读性后补评审，否则不改 |
| 24 | `results/2026-12-17-doubao-review-gate.review.md` | 标注 | 同上 | 核评审闸门边界后补独立评审，否则不改 |
| 25 | `results/2026-12-17-workbuddy-loop-checker.review.md` | 标注 | 本轮只补 self 署名，两轮自评仍非独立验收 | 核两轮巡检与返工记录后补独立评审，否则维持待评审 |
| 26 | `results/2026-12-17-workbuddy-proposals-tracker.review.md` | 标注 | 本轮只补 self 署名，仍非独立完成 | 核九条映射和 .gitignore 证据后补独立评审，否则维持待评审 |
| 27 | `results/2026-12-17-workbuddy-smoke-checks.review.md` | 标注 | 本轮只补 self 署名，仍非独立完成 | 复跑自检与量纲检查后补独立评审，否则维持待评审 |

### C. 反引号路径 11 项

| # | 位置与路径 | 处置 | 理由 | 具体改动（待 Muse 拍板） |
|---:|---|---|---|---|
| 28 | `docs/PLATFORM_GUIDE.md`：tasks/2026-12-16-doubao-demo.md | 标注 | 文档示例名，不是缺失的真实派工 | 可在示例段注明“演示路径”，不创建空任务 |
| 29 | `docs/PLATFORM_GUIDE.md`：results/2026-12-16-doubao-demo.result.md | 标注 | 与上项配套的演示结果路径 | 与示例任务统一标注，不创建空结果 |
| 30 | `results/2026-12-16-doubao-next-step-suggestions.md`：tasks/2026-12-16-doubao-repo-doctor.md | 保留原样 | 历史“下一步建议”中的拟议任务名，真实建议记录不应删除 | 可选注“建议名，非首跑时已存在任务”；不回填旧任务 |
| 31 | 同文件：tasks/2026-12-16-doubao-review-visibility.md | 保留原样 | 拟议任务名，保留提出时的历史语境 | 可选注建议状态；不伪造派工或交付 |
| 32 | 同文件：tasks/2026-12-16-doubao-offline-e2e-drill.md | 保留原样 | 拟议演练任务名，不等于已执行演练 | 若后来以别名执行则补真实关联，否则只标注建议状态 |
| 33 | 同文件：`tools/e2e_drill.py` | 标注 | 建议中的未来工具路径，不应为清零报告创建空脚本 | 若采纳建议则另派真实实现任务；历史建议原文保留 |
| 34 | 同文件：tasks/2026-12-16-doubao-resident-acceptance.md | 保留原样 | 拟议验收任务名，不是已派发事实 | 可选注建议状态；不倒填任务或验收结论 |
| 35 | `results/2026-12-16-workbuddy-failure-handling.result.md`：results/failures/flaky.failed.md | 保留原样 | 失败归档示例 / 运行时产物，当前不存在不代表记录失实 | 不提交伪造失败文件；必要时注明为示例 |
| 36 | `results/2026-12-16-workbuddy-resident-runner.result.md`：agent-hub/data/heartbeat.json | 保留原样 | 心跳是运行时数据，按轮更新或清理均正常 | 不写入固定心跳冒充实测；继续由运行时生成并忽略入库 |
| 37 | `results/2026-12-16-workbuddy-resident-smoke.result.md`：scripts/_probe2.cmd | 保留原样 | 已清理探针，结果文件是在记录真实清理过程 | 不恢复探针；保留清理记录 |
| 38 | `results/2026-12-17-workbuddy-proposals-tracker.result.md`：tasks/2026-12-17-workbuddy-proposals-tracker.claim.json | 保留原样 | 认领锁在释放后删除是正常闭环 | 不重建过期锁；保留锁已释放的历史证据 |

## 最终复跑

- 最终命令：`PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`。
- 当前输出：**任务 56 · 确定问题 1 · 需 Muse 判断 46 · 工具限制 0**，退出码 1。唯一确定项是首跑后新增的其他角色直接交办结果 `ORPHAN_RESULT`；首跑 7 项残留为 **0/7**，看板状态与分数错配均为 0。
- 处置表中的不存在路径已改用普通文本复述，避免本结果自身再制造 10 条重复 `INLINE_REFERENCE_MISSING`；原历史记录未改。
- 自测命令：`PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py --selftest`；输出 `REPO_DOCTOR_SELFTEST=PASS`，退出码 0。
- 最终看板：**56 任务 / 独立评审完成 29 / 待独立评审 24**；本任务为 self PASS 38/40、待独立评审，无活跃认领。

因此，不能宣称“当前全仓确定问题已归零”；可以确认的是首跑授权的 7 项全部修复，剩余 1 项为首跑后新增且超出本任务授权范围，需 Muse 决定给直接交办结果补归属还是调整孤儿规则。

### 六份整改评审的 LF 归一化 SHA-256

- `results/2026-12-16-doubao-status-auto-refresh-retry.review.md`：`ee49c1503ea412f4709892d373ae720d6cfffec0daecd456d89a8d7475d27d75`
- `results/2026-12-15-gushi.review.md`：`50a8fa26302931517e2e9b87ada17df30ec031d22d95caaf5f7974496cf429ac`
- `results/2026-12-16-workbuddy-resident-smoke.review.md`：`bd9ddc141efa64eab183bd002b717b1cbbee1c47b63ad030d77a30a350d4aea4`
- `results/2026-12-17-workbuddy-loop-checker.review.md`：`7d6f7d30b8e322ff7b7d32019f20b31cf167dbb86755b0725ce593b4190efc43`
- `results/2026-12-17-workbuddy-proposals-tracker.review.md`：`1e04c3bfb541b1944f040e444e6cc774537d8063e4802be0df663c18570939ac`
- `results/2026-12-17-workbuddy-smoke-checks.review.md`：`b21e2750059f7a37b17f564b8c4fe7c5aa9b4a2caaed6a45b8f141618cc1909f`

## 边界与新增项

- 首跑后仓库已有大量新任务和评审，当前“需 Muse 判断”数量不会仍是 38；38 是本处置表覆盖的首跑快照，不冒充当前待判断总数。
- 当前首跑后新增 `results/2026-12-17-workbuddy-usenv-requirements.result.md` 被体检器列为 `ORPHAN_RESULT`。原文明确写“本轮不是 tasks/ 里的派发任务，是老大直接交办”，本任务只准改首跑 7 项且不得代改其他角色成果，因此未通过新建假任务、篡改结果或修改检查器来清零。
- 新补的工作流别名自评会新增一个“待独立评审”项，这是诚实保留评审闸门的预期结果，不用自评冒充独立完成。
