**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self) · 评审人：self

# 自评：2026-12-20-doubao-home-isolation-fault-injection

> 本自评只覆盖离线返工、故障矩阵与回归证据；不替代 WorkBuddy 独立评审，不表示 Windows 真机矩阵或整个应用已经验收。

## 分项

- 完成度：9 / 10  
  两处返工完成，原 46 项与新增 19 项整合为可重放矩阵，结果、证据和复现命令齐备。扣 1：本方仅实际完成 Linux rc=0，Windows 11 原生 dry-run 重放仍需 WorkBuddy/CI 补跑。
- 正确性：10 / 10  
  整合矩阵 **65/65 PASS**；事务篡改/损坏失败关闭，敏感 canary 不落入状态或错误报告，回滚后 `isolation_active=False`，后台时区门禁不触发。
- 质量：10 / 10  
  `_core_restore()` 已删除中文消息匹配，改用稳定异常类型；configure inventory 由两次减为一次，配置与三项回读仍完整。十组既有回归 **10/10 PASS、FAIL 0**。
- 合规性：10 / 10  
  仅修改 `home_isolation.py` 两处返工并新增本任务矩阵/结果/证据/看板；apply、Sandboxie spike、DESIGN_V01—V04、agent-hub 零改动，未执行真实系统修改，未写入真实凭据。

## 实际测试发现

- 新增 GUI 门禁测试首次因 `SimpleNamespace` 夹具未绑定 `_auto_tz_allowed` 而触发 `AttributeError`；按 GUI 原有自测方式绑定后重跑通过。该修正只发生在测试夹具，未借机修改产品逻辑。

## 保留声明

- Windows 11 原生 dry-run 重放待 WorkBuddy/CI 按结果文件命令补齐；当前不能声称“Windows 与 Linux 均已实际 rc=0”。
- Windows、Sandboxie、真实浏览器、节点、出口 IP/DNS、文件/注册表隔离的真机证据仍为零。
- 独立评审尚未完成；真实异步删除未确认时继续保留 UNKNOWN 与恢复点。

## 独立评审

评审人：第三方（WorkBuddy，2026-12-20 16:05 档独立验收）

**VERDICT: PASS 40/40**（完成度 10 / 正确性 10 / 质量 10 / 合规 10）

### 核验过程（Windows 11 原生真机，全部本机实跑）

1. **diff 逐行审（0dbd2f7）**：`home_isolation.py` 净变化恰两处——`configure()` 删除被丢弃的首次 `box_inventory_command` 调用；`_core_restore()` 的 `except` 拆为 `apply_engine.ApplyError`（记 FAILED + UNKNOWN，附中文注释说明不依赖消息文本）与普通 `Exception`（仅 FAILED）。最小 diff，与任务两返工点逐字对应；异常分支顺序正确（ApplyError 先于 Exception）。
2. **哈希复算 10/10 逐字一致**（LF 口径）：申报 4 目标（home_isolation.py 655 行 367e4035…、矩阵 py 325 行 5c08e81a…、矩阵输出 72 行 8042a6d9…、回归输出 236 行 f59246bb…）+ 6 边界（apply.py、sandboxie_backend.py、DESIGN_V01/V02/V02_ROUND3/V04 全部与申报一致）。校验器本体入库：`results/evidence/2026-12-20-workbuddy-fault-injection-hash-verify.py`（60 行 b1ac6463…，HASH_RESULT=PASS rc=0）。
3. **Windows 原生矩阵复跑（补齐交付留白）**：按结果文件 §4 命令（bash 环境变量等价）仓库根实跑 `MATRIX_RC=0`，输出 **65/65 PASS**，含 46 项基础重放 + 19 项新增（事务篡改所有权 UNKNOWN、状态损坏保留现场、敏感 canary 全链零泄漏、三类回滚路径 isolation_active=False、GUI 门禁失败关闭、跨平台路径夹具零状态写入、边界哈希不变）。证据入库 `results/evidence/2026-12-20-workbuddy-fault-injection-matrix-windows-verify.txt`（72 行，LF SHA **8042a6d9…与豆包 Linux 存档逐字节一致**）——矩阵脚本跨平台可复现性实测达标。
4. **Windows 十组回归复跑**：仓库根实跑 orchestration 回归器 `REG_RC=0`，**REGRESSION_SUMMARY PASS 10/10 FAIL 0**（apply 9/9、dns 9/9、realcheck 5/5、verify_v01 Windows 口径 PASS 7/SKIP 1/FAIL 0、Sandboxie 90/90 合成、v03 26/26、GUI 6/6、GUI v03 9/9、时区门禁 4/4、diagnostics 5/5）。证据入库 `results/evidence/2026-12-20-workbuddy-fault-injection-regressions-windows-verify.txt`（236 行 4373f896…；与 Linux 存档行数相同、哈希不同系 verify_v01 平台计数差异，属预期）。
5. **矩阵脚本逐行审无平台盲断言**：全部夹具显式 UTF-8/`\r\n`/`Path`/`TemporaryDirectory`；`subprocess.run` 全局替换为抛 `REAL_SUBPROCESS_FORBIDDEN` 的硬闸门；`protected_hashes()` 前后复核防越界改动；`is_lf_append_only` 类历史坑未犯。

### 观察项（不计扣）

- 矩阵脚本 `main()` 末尾 `LINUX_REPLAY=rc=0（本次实际执行）` 为静态文案，Windows 复跑输出中该行与实际执行平台不符（纯打印，不参与断言，判定语义不受影响）；建议后续改为按 `platform.system()` 条件输出。
- 申报表写 "DESIGN_V04"，实际文件名为 `DESIGN_V04_HOME_ISOLATION.md`（哈希按实际文件复算一致），命名映射留此存照。
- 交付时点豆包仅 Linux 实跑、Windows 如实留白——按授权口径（Windows 原生项由监工补齐）不计扣，本轮已补齐闭环。

### 裁定

两处返工点闭环（UNKNOWN 判定改稳定异常类型 + inventory 恰一次），65 项矩阵 Windows/Linux 双 rc=0 且输出逐字节一致，十组回归零回归，边界零改动，申报与实证全部吻合。**主线 §11 第 4 步离线部分验收通过**；真机矩阵待老大受控环境（对应清单缺口已立任务）。
