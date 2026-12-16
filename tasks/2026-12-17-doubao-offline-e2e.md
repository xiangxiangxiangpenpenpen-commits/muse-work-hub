---
status: open
assignee: doubao
claimed_by: ""
updated_at: 2026-12-17T00:40:00+08:00
---
---
status: done
assignee: doubao
claimed_by: doubao
updated_at: 2026-12-17T03:49:46Z
---

# 任务：无密钥、隔离式端到端演练 tools/e2e_drill.py

指派给：豆包

## 背景
这是你建议池里的 D3（P1）。现有 `--selftest` 偏模块与内部断言，还缺一个从临时任务投放到结果、评审、去重的黑盒演练。真实 API 联调已取消，也不应为了测试再申请 key，因此做完全离线、隔离环境的验收。

## 做什么
新增 `tools/e2e_drill.py`：
1. 在系统临时目录克隆或复制当前仓库，所有写操作只发生在临时环境；
2. 显式清空 API key 相关环境变量，禁用真实 push，投放临时测试任务；
3. 跑真实 CLI 链路，验证离线占位结果、评审文件、提交行为与第二次执行去重；
4. 加入一个损坏任务或失败注入用例，验证失败是否留档、是否影响后续任务；若现有行为不满足，只记录缺口，不擅自改网关；
5. 输出人类可读演练报告，结束后清理临时目录，并断言真实仓库工作区前后一致。

## 要求
- 不联网、不调用真实模型、不推远端、不污染真实 `tasks/`、`results/` 或 `agent-hub/data/`；
- 连续跑两次结果可重复，第二次不重复执行同一任务；
- 每个断言都有实际命令与输出摘要，失败时退出码非零；
- 与 `--selftest` 的职责区别写清楚，不重复造一套单元测试；用法写进 `docs/PLATFORM_GUIDE.md` 一小节。

## 交付
- 结果写 `results/2026-12-17-doubao-offline-e2e.result.md`，自评写 `results/2026-12-17-doubao-offline-e2e.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`）。
- 提交信息带 `[skip ci]`。
