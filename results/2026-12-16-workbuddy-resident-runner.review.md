**VERDICT: PASS** · 总分 35/40 · 评审：workbuddy(self-review)

# 评审：实现常驻运行器（网关一直跑着）

- 评审模型：workbuddy（自评；本任务由 WorkBuddy 本体完成，无独立评审 API 可用）
- 模式：self-review
- 总分：35 / 40
- 结论：**PASS**

## 分项

- 完成度：10 / 10（任务 4 项要求（异常不死/退避节流/健康信号/启动脚本+自启文档）逐项落地，交付清单齐全）
- 正确性：9 / 10（KeyboardInterrupt 走 BaseException 不被 except Exception 吞掉，干净停机语义正确；心跳原子写防半行；崩溃重启以退出码 0/非 0 区分，不会把干净停机误重启）
- 质量：9 / 10（ResidentRunner 与 Hub 解耦、pre_run 注入队列消费不引入循环依赖；selftest 28/28 含 3 个新用例 + 真实链路冒烟）
- 合规性：7 / 10（只改 agent-hub/ 实现 + 启动脚本 + agent-hub/README 文档，design/ 未动；开机自启只写步骤未改系统；脚本层固定 30s 退避与进程内退避的关系属自主取舍，已标注）

## 评语

分层干净：进程内"单轮异常隔离 + 指数退避封顶"管逻辑故障，脚本层"rc 非 0 才重启"管进程级崩溃，两层互不越界；心跳 tmp+replace 原子写与 data/ 不进 git 的仓库惯例一致。任务计划程序步骤只给方法不动系统，符合任务边界。
扣分点：①脚本层固定 30s 退避未做成可配置（云电脑场景够用，已标注验证方式）；②每轮写一次心跳在极端短间隔下有写放大隐患（当前 300s 无问题，已标注）；③--status 的实时队列深度依赖 QUEUE_ENABLED 环境变量，未配置时只读心跳快照，存在分钟级延迟。

## 备注

- 自评性质说明：评审 API 未配置，无法交叉评审。建议 Muse 重点抽查启动脚本（scripts/start-resident.cmd）在云电脑上的实际双击体验，以及任务计划程序步骤是否与系统版本吻合。
- 验证命令：`cd agent-hub && python -m agenthub.main --selftest`（28/28）、`python -m agenthub.main --status`（健康段）。
