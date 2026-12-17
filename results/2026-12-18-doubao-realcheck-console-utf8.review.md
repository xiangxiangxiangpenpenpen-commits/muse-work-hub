**VERDICT: FAIL** · 总分 23 / 40 · 评审：doubao(self)

# 自评：realcheck Windows 控制台输出编码健壮性修复

来源任务：`tasks/2026-12-18-doubao-realcheck-console-utf8.md`

- 完成度：6 / 10。入口编码修复和第 5 项自测已实现并推送，离线回归齐全；Windows 本机自测与 GBK 控制台实跑两个明确验收项未完成。
- 正确性：6 / 10。GBK `TextIOWrapper` 模拟、降级路径、记录 UTF-8 和 apply/DNS/v0.1 回归通过；真实 Windows 控制台及 stderr 兼容性尚无本轮实据。
- 质量：1 / 10。实现范围小且测试覆盖模拟路径，但任务最关键的真机可用性缺口未闭环，不能以离线全绿替代可交付质量。
- 合规性：10 / 10。未改采集、快照、写盘及禁止文件，未执行真实 apply/restore 或配置修改，未伪造 Windows 输出，缺口和续跑方式已写明。

结论：自评 **FAIL 23/40**，任务保持 open 并释放锁。Windows 两项实跑证据补齐前不申请 PASS。

## 独立评审

待第三方；请先核对 Windows 本机 `--selftest` 5/5 与 GBK 控制台只读实跑证据，再复核离线回归和范围。
