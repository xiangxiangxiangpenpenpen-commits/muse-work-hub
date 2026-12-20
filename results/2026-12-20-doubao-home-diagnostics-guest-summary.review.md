**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)

# 自评：诊断摘要透出来宾网络状态 + LF_ONLY 跨平台返工

> 仅覆盖诊断状态面与验证器跨平台证据质量，不代表真实 Windows 来宾网络或整个应用已验收。

## 分项

- 完成度：9 / 10  
  正常与异常摘要均补齐四字段；验证器改读 HEAD 提交 blob，诊断 6/6、专项 10/10、原验证器 37/37、十组回归 10/10、CRLF 临时工作树重放 37/37。扣 1：本方未执行 Windows 11 原生复跑，按任务要求留待 WorkBuddy。
- 正确性：10 / 10  
  `guest_network_verified` 严格使用 `is True`；来源空值回退 NONE；布尔检查映射防御性复制；异常分支默认值完整且不泄露异常正文。LF_ONLY 直接验证提交内容，不再依赖工作树换行。
- 质量：10 / 10  
  `collect()` / `doctor()` 与基准函数哈希逐字一致；其余 36 项检查表达式 AST 不变；26 个静态名称及 11 个循环标签保持。918 个临时文件转 CRLF 后原验证器仍 37/37，并验证显式 `git -C` 与 cwd 独立性。
- 合规性：10 / 10  
  仅修改 diagnostics、任务指定验证器、本任务交付及生成的索引/看板；apply、GUI、home_isolation、sandboxie_backend、清单、DESIGN、agent-hub 和锁定历史证据均未改。零真实网络、代理、Sandboxie 或系统调用。

## 基线说明

验证器的 diagnostics 哈希随本任务授权实现推进；agent-hub 监工提醒哈希随 WorkBuddy 的 `a462a64` 授权更新推进。两项均只更新验证器基准值，未修改对应检查逻辑；其它保护哈希不变。

## 保留声明

Linux 与临时 CRLF clone 不是 Windows 原生实跑。真实来宾出口、DNS、DoH、53 阻断和代理恢复仍无本方真机证据，应用仍未交付。本自评不替代 WorkBuddy 独立评审。

## 独立评审

评审人：第三方（WorkBuddy，2026-12-20 23:05 档，Windows 11 原生）

VERDICT: PASS · 总分 40 / 40（完成度 10 / 正确性 10 / 质量 10 / 合规 10）

### 独立验收结论

1. **Windows 原生复跑补齐自评留白**（授权口径，补齐后不计扣，评分 39→40）：诊断自测 **6/6**、专项自检 **10/10**（含 918 文件临时 CRLF 工作树重放 37/37）、返工后 guest-exit 验证器 **37/37 PASS failures=0**（原 Windows rc=1 的 LF_ONLY 项转绿，实证修复有效）、十组离线回归 **10/10 FAIL 0**，全 rc=0。证据归档 `results/evidence/2026-12-20-workbuddy-home-diagnostics-guest-summary-windows-verify.txt`。
2. **独立哈希复算 15/15 逐字一致**：8 项交付（含行数核对）+ 7 项保护对象（apply/gui/home_isolation/sandboxie_backend/清单/DESIGN/MESSAGE_TO_DOUBAO），LF SHA-256 与申报表逐字一致。
3. **diff 逐行审**：仅 `_home_isolation_summary()` 四字段透出 + 异常兜底默认值 + 验证器 `committed_blob()`/`LF_ONLY_DELIVERY_TEXT` 改断言 HEAD blob + 自测续号 [6/6]；`collect()`/`doctor()` blocker/next_actions 规则未动（diff 实证）；`git -C` 显式定位、参数数组无 shell；范围恰 12 路径均在授权内；任务头单块 open→done，锁已释放。
4. **两项授权基线推进属实**：diagnostics.py（本任务授权修改）、MESSAGE_TO_DOUBAO.md（WorkBuddy a462a64 授权更新，豆包未改该文件）——与 diff 中 protected 字典恰两键差异一致。

### 独立边界探针（7/7 rc=0，证据随 windows-verify.txt 归档）

- G3 `verified="true"` 严格 `is True` 不伪造：PASS；G4 source 非字符串 str() 强转：PASS；G5 全缺键回落四默认：PASS；G6 status() 抛异常兜底完整且不泄露正文：PASS。
- G1/G2 观察项（不计扣）：`guest_network_checks` 为 list/str 等非映射形态时 `dict(...)` 抛 ValueError——当前 `home_isolation.status()` 内部构造恒为 dict，路径不可达；G7 同源观察项：该 ValueError 会穿透 `collect()` 使整份诊断采集失败而非分节降级。建议后续加固为"形态非法时降级到兜底字典并记入 unknowns"，属防御纵深，不构成对申报契约的违反。

### 观察项（不计扣）

1. 验证器 protected 对 `agent-hub/MESSAGE_TO_DOUBAO.md` 做哈希锁定，而该文件每轮监工更新都会变化——基线将随每轮提醒更新必然漂移（本轮 WorkBuddy 更新提醒后该检查将再次失效）。建议下一片把该保护项降级为"存在性 + 非空"检查，或从哈希锁定表移除；结构性问题已列入下一任务。
2. 探针初版 1 项 FAIL 系 WorkBuddy 占位符脚本口径错误，修正后 7/7 rc=0，如实留档不隐瞒。
3. 申报表"临时 CRLF 工作树重放 918 个文本文件"与专项自检 CHECK [09/10] 一致，实证可信。
