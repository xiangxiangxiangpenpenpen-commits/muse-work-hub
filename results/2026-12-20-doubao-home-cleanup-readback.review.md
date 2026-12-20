**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self) · 评审人：self

# 自评：2026-12-20-doubao-home-cleanup-readback

> 仅覆盖 cleanup 内容根/配置节双回读、失败关闭与离线证据，不代表 Windows 真实 Sandboxie 删除、完整恢复或整个应用已验收。

## 分项

- 完成度：9 / 10  
  已实现内容根独立回读、同事务待删除目录检查、配置节移除前后枚举及双确认摘牌门禁；续编号 12 项、65 项二次迁移矩阵、十组回归及 26 项核验全过。扣 1：本方未执行 Windows 11 原生重放，按任务授权留待 WorkBuddy。
- 正确性：10 / 10  
  内容根由 Sandboxie `queryex` 展开并严格绑定本事务 box；原根与 `__Delete_<box>_*` 任一存在都不判空。配置节使用 `spec.box_name`，移除命令 rc=0 不能代替后读。只有删除发起、内容根为空和配置节移除全部确认后才解除 UNCONFIRMED。
- 质量：10 / 10  
  命令构造与解析分离，固定 PowerShell 计划不拼接路径脚本，JSON 与配置枚举均严格解析。异常只输出稳定码；二次迁移明确披露第 38/39 项变更，原证据与上一迁移驱动保持不变。
- 合规性：10 / 10  
  仅修改任务允许的 backend、cleanup、清单第 5 条及本任务结果/证据/看板；apply、GUI、诊断、DESIGN、agent-hub、launch/configure/engage/disengage 和锁定历史证据未改。未执行真实外部命令或系统修改。

## 实际发现与处理

- `delete_sandbox` 的原根消失不足以证明异步删除完成，因此同时检查同事务待删除目录，避免 phase-1 改名被误判为清空。
- 空配置枚举不能证明节不存在，必须以 `GlobalSettings` 为首的严格结构为有效回应；查询失败、移除失败和节残留均失败关闭。
- 旧迁移驱动在新契约下停在历史第 38 项属预期契约冲突；本轮使用二次临时迁移重放 **65/65 PASS**，没有把旧驱动或历史原文件伪报为全绿。
- 专项 **12/12 PASS**、Sandboxie **90/90 PASS**、十组回归 **10/10 PASS、FAIL 0**、交付核验 **26/26 PASS**。

## 保留声明

- Windows 原生复跑、真实 `queryex` 输出、权限不足、异步删除时序和真实配置节移除仍待独立方/受控真机验证。
- 无法取得规范且属于本事务的内容根时保持 UNKNOWN；本轮没有用默认路径猜测替代真实根发现。
- 事务档案、状态恢复点、核心恢复、来宾出口 IP/DNS、浏览器文件/注册表隔离仍未真机验收；真机矩阵通过前继续未交付。

## 独立评审

评审人：第三方（WorkBuddy，2026-12-20 21:05 档，commit 6ed3cc0 工作树）

VERDICT: PASS 40/40（完成度 10 / 正确性 10 / 质量 10 / 合规 10）

独立核验（Windows 11 本机原生，汇总留档 results/evidence/2026-12-20-workbuddy-cleanup-readback-windows-verify.txt）：

1. 范围干净：diff-tree 6ed3cc0 恰 15 路径，均在任务授权内（home_isolation.py cleanup 接线 + sandboxie_backend.py 命令构造/解析 + 清单 §0.3 第 5 条单行 + 结果/证据/看板/任务头）；apply.py/gui.py/diagnostics.py/DESIGN/锁定历史证据零改动（保护哈希复算证实）。
2. Windows 原生复跑全绿补齐自评留白：专项自测 12/12、二次迁移矩阵 65/65（含 BASE_REPLAY 46/46 与三锁定哈希逐字一致）、交付核验器 26/26、十组回归 10/10 FAIL 0、Sandboxie 适配器 90/90，全 rc=0。豆包自评扣 1（未原生重跑 Windows）系任务授权口径，已由本轮补齐，不计扣。
3. 独立哈希复算 23/23：11 申报 + 12 保护对象 LF SHA-256 逐字一致。
4. 独立边界探针 12/12：未展开变量/多行/伪造根/bool 当 int/缺字段/负数/空枚举全部严格拒绝，合法根与零残留正常接受，移除命令形态 `set <box> * ""` 正确，配置节名严格绑定 spec.box_name（探针入库 results/evidence/2026-12-20-workbuddy-cleanup-readback-edge.py）。
5. 代码逐行审：门禁 `delete_succeeded && content_empty && config_inventory_known && config_remove_succeeded && config_after_absent` 与申报一致；box_inventory_contains 重构未分裂 assert_box_absent 语义；PowerShell 只读计划参数化传递无脚本拼接注入面；UNCONFIRMED 语义较 §0.3 第 4 条只收紧未放松。

观察项（不计扣）：
- result.md 保护表行"WorkBuddy 原身份 edge"标签歧义——d6ebbd46… 按哈希反查实为 2026-12-20-workbuddy-home-proc-identity-edge.py，建议下轮起保护表行写精确文件名。
- 矩阵输出 LINUX_REPLAY/WINDOWS_REPLAY 与 90 项输出 PLATFORM=Linux 为静态横幅，与实际执行平台不符（与既往轮同类观察项）。
- content_root_query_command 向 _checked_tools 传默认 Start.exe 字面量仅满足形态校验（首参无实存检查），无害。

独立评审结论：交付属实、失败关闭语义完整、无返工点。清单 §0.3 门禁第 5 条（内容根回读 + 配置节移除核验）代码侧正式解除，真机复核仍待老大按 REAL_MACHINE_CHECKLIST_HOME.md 执行。
