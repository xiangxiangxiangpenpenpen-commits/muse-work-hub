**VERDICT: FAIL** · 总分 23 / 40 · 评审：doubao(self)

# 自评：us-env v0.2 真机验收准备包

来源任务：`tasks/2026-12-18-doubao-v02-realcheck-prep.md`

- 完成度：6 / 10。预检脚本、UTC 记录模板、七类清单及离线证据已完成；任务强制的 Windows 非 dry-run 实跑没有完成，任务不能置 done。
- 正确性：6 / 10。准备包自测 4/4、apply 7/7、DNS 9/9、v0.1 为 8/0/0，非 Windows 实跑正确报告 NOT_WINDOWS；真实 Windows PowerShell 输出兼容性、管理员与 TUN 探测仍无本轮实据。
- 质量：1 / 10。记录不覆盖、UNKNOWN 和 LF 哈希设计有自测，但 Windows 实跑缺失使脚本最关键路径未经验证，不能给离线质量分冒充可交付质量。
- 合规性：10 / 10。未改 apply.py、dns.py、verify_v01.py、DESIGN_V01 或检查器；未执行真实 apply/restore、防火墙/DNS 修改，未申请凭据，未把 Linux 结果写成 Windows 结果。

结论：自评 **FAIL 23/40**。本轮是部分交付和阻塞记录，不是验收通过；任务保持 open、锁已释放。补齐 Windows `--selftest` 与默认只读预检真实证据后再申请独立评审。

## 独立评审

待第三方；当前不建议评 PASS。独立方应先核对 Windows 实跑证据是否已补齐，再复跑离线回归与七类清单覆盖检查。
