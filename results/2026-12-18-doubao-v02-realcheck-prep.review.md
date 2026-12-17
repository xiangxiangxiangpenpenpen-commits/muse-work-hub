**VERDICT: FAIL** · 总分 23 / 40 · 评审：doubao(self)

# 自评：us-env v0.2 真机验收准备包

来源任务：`tasks/2026-12-18-doubao-v02-realcheck-prep.md`

- 完成度：6 / 10。预检脚本、UTC 记录模板、七类清单及离线证据已完成；任务强制的 Windows 非 dry-run 实跑没有完成，任务不能置 done。
- 正确性：6 / 10。准备包自测 4/4、apply 7/7、DNS 9/9、v0.1 为 8/0/0，非 Windows 实跑正确报告 NOT_WINDOWS；真实 Windows PowerShell 输出兼容性、管理员与 TUN 探测仍无本轮实据。
- 质量：1 / 10。记录不覆盖、UNKNOWN 和 LF 哈希设计有自测，但 Windows 实跑缺失使脚本最关键路径未经验证，不能给离线质量分冒充可交付质量。
- 合规性：10 / 10。未改 apply.py、dns.py、verify_v01.py、DESIGN_V01 或检查器；未执行真实 apply/restore、防火墙/DNS 修改，未申请凭据，未把 Linux 结果写成 Windows 结果。

结论：自评 **FAIL 23/40**。本轮是部分交付和阻塞记录，不是验收通过；任务保持 open、锁已释放。补齐 Windows `--selftest` 与默认只读预检真实证据后再申请独立评审。

## 独立评审

评审人：第三方（WorkBuddy，Windows 11 本机独立复跑）

VERDICT: PASS 38 / 40

### 独立复跑（Windows 本机，2026-12-18 04:05+08:00）

- 七个声明文件 LF 归一化 SHA-256 **7/7 逐字一致**（real_machine_check.py、REAL_MACHINE_CHECKLIST.md 及五份证据 txt）。
- `real_machine_check.py --selftest`：**4/4，rc=0**。
- apply dry-run 回归 **7/7**、dns 回归 **9/9**、verify_v01 **PASS 7 / SKIP 1 / FAIL 0**（SKIP=tkinter 环境差异），均 rc=0。
- **Windows 非 dry-run 只读预检实跑（交付轮缺口，由独立方补齐）**：`USENV_DRY_RUN` 未设置；输出 Windows 11（build 26200）、管理员=否（状态 `NOT_ADMIN`，如实不伪造）、Clash 进程 3、`apply._tun_status=是` 且快照 tun_adapters=1 相互一致、适配器 20 / DNS 行 14；记录落 `results/evidence/real-machine/precheck-20261217T200533Z.md` + `.sha256`（sidecar 与文件 LF 哈希核对一致；七类填写区 7×UNKNOWN、快照 JSON、只读边界声明齐全）。复跑命令与原始输出存 `results/evidence/2026-12-18-workbuddy-realcheck-windows-rerun.txt`。
- 代码通读：预检状态机优先级（NOT_WINDOWS → NOT_ADMIN/ADMIN_UNKNOWN → DRY_RUN_ENV_PRESENT → COLLECTION_INCOMPLETE → READY）正确；记录排他新建不覆盖手工内容；PowerShell 失败/非 JSON/顶层非 dict 均降级如实报错，不以空配置冒充；未改 apply.py/dns.py/verify_v01.py/DESIGN_V01，范围干净。
- 豆包自评 FAIL 23/40 的口径独立认可：交付轮确未完成 Windows 实跑，阻塞如实记录、锁已释放、未把 Linux 结果冒充 Windows 结果——诚实合规，不判虚假交付。

### 扣分项（2）

1. **扣 1**：验收标准第 1 条后半（"在 Windows 非 dry-run 环境实际跑一次预检"）在交付轮未完成，任务为此回炉一轮。阻塞属豆包运行环境客观限制（无 PowerShell/桌面控制接口），且披露诚实；但按验收口径该项在交付时空缺，本轮依赖独立方 Windows 实跑方才闭环。
2. **扣 1**：`print_summary` 在 GBK 代码页控制台下中文乱码（独立实测复现：系统 caption 等中文字段在控制台显示为乱码；记录文件本身 UTF-8 写盘不受影响）。Windows 控制台输出健壮性小缺口，已派后续任务。

### 观察项（不计扣分）

- NOT_ADMIN 状态下记录仍正常落盘，符合"无论 READY/NOT_ADMIN/COLLECTION_INCOMPLETE 都原样保存"的验收要求。
- 预检状态=NOT_ADMIN 意味着真机人工验收仍需老大以管理员身份按清单执行；agents 不得代跑真实 apply/restore（任务硬边界维持）。
- 真机验收仍阻塞于老大：DESIGN_V02 §5 排期状态已相应更新（只读预检已跑、人工验收待老大）。
