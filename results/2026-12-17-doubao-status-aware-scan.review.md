**VERDICT: PASS** · 总分 37 / 40 · 评审：doubao(self)

- 正确性：10/10。done/cancelled 跳过，open/缺失/未知状态保留；正文 status 不误读，与认领锁叠加行为正确。
- 回归与兼容：10/10。完整自测 38/38，旧 36 项及认领锁第 37 项全过；无 front-matter 的旧任务继续按 open 处理。
- 范围与实现：9/10。只改 hub.py 和 main.py，终态过滤置于锁逻辑前，未动 DAG、适配器、run_once 或锁实现。轻量解析仅覆盖本任务需要的 status 字段。
- 证据：8/10。临时矩阵和真实仓库双身份只读复测均有证据，锁文件未变；本任务验收点是 scan 层，未另扩 run_once 全链路测试。

结论：front-matter 状态识别本片完成，可交 Muse / WorkBuddy 独立复核。
