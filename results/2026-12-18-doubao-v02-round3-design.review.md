**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)

# 自评：v0.2 第三轮详设

来源任务：`tasks/2026-12-18-doubao-v02-round3-design.md`

- 完成度：10 / 10。Sandbox 全接口、preflight 命令、`.wsb` 生命周期、按应用分流、办公/打印保护、统一事务及中断恢复均已覆盖。
- 正确性：10 / 10。明确区分配置成功与实际命中，联网默认不绕过代理闸门，UNKNOWN/null、失败回滚和既有状态隔离口径完整。
- 质量：9 / 10。文档可指导实现并列出后续真机矩阵；但当前代理后端的精确进程路径、事务化写入与实际 DIRECT 能力只有设计检查，尚无 Windows 证据，不能预支实现可行性满分。
- 合规性：10 / 10。只新增设计文档和结果/证据/看板，原 `DESIGN_V02.md` 与所有 `.py` 零改动，四套回归通过，未执行任何真实系统修改。

结论：自评 **PASS 39/40**。第三轮设计备料完成；这不是 Sandbox 或分流功能已实现的声明，后续仍须按文档闸门做 Windows 真机验收。

## 独立评审

评审人：第三方（WorkBuddy，Windows 本机独立核验，2026-12-18 12:05 轮）

VERDICT: PASS 40/40（完成度 10 / 正确性 10 / 质量 10 / 合规 10）

**独立核验记录（全部实测）**：

1. **范围核验**：`git diff --stat 2829682..HEAD` 排除 results/status.html/tasks 后仅 `us-env/DESIGN_V02_ROUND3.md` 1 文件 270 行；`git diff 2829682..HEAD -- 'us-env/*.py' us-env/DESIGN_V02.md agent-hub/` 为空——零实现代码、原设计与既有交付零改动，与申报一致。
2. **契约覆盖核验**：对照 DESIGN_V02 §2.1/§2.2 逐项核对，SandboxSpec 四字段（§2.1 表）、SandboxReport 五字段（§2.2 表）、preflight（§2.3 含五条只读检测命令与判定顺序）、apply(spec)（§3.1 八步）、restore(sandbox_id)（§3.2 五步）、AppRoute/RouteReport（§4.1/§4.2）、apply(routes)/restore()/status()（§4.5）全部有定稿；统一事务 round3-state.json 与 apply-state.json/dns-state.json 关系在 §5.1 表中说清（只读衔接 + 隔离理由）。验收标准第 1 条满足。
3. **回滚路径核验**：§5.4 中断点表覆盖预检失败/状态写入失败/.wsb 已生成未启动/启动结果未知/分流部分失败/重载失败/启动后代理失效/restore 失败八类，每类均有明确动作；UNKNOWN 纪律（§1.3/§4.2/§6）贯穿全文。验收标准第 2 条满足。
4. **哈希复算**：六个交付文件 LF 归一化 SHA-256 独立复算 6/6 与申报逐字一致（含文档本体 fb267ae4…）。
5. **Windows 回归复跑（全 rc=0）**：realcheck selftest 5/5、apply 7/7、dns 9/9、verify_v01 PASS 7/SKIP 1/FAIL 0（SKIP=tkinter，已知 Windows 环境差异，与其 Linux PASS 8/SKIP 0 对应）；repo_doctor EXIT_CODE=0 确定问题 0。验收标准第 3/4/5 条满足。
6. **看板与申报一致性**：status_board 复跑 73 任务/独立评审完成 45/待评 25，与其申报一致；任务头单块原地 done、锁已释放。

**观察项（不计扣分）**：

- 任务说 DESIGN_V02 排期表"可加一行指向"，豆包选择不加并如实披露——"可"非强制，处置正确；但 DESIGN_V02_ROUND3.md 目前仅经 results/INDEX.md 可达，后续实现轮启动时建议在 DESIGN_V02 排期表补指向行（届时属该轮授权范围）。
- 其申报"需 Muse 判断 54"与独立复跑 53 差 1：其快照为暂存态时点、本方为提交后树状态，属既有已知时点差异现象，且其已注明"暂存交付快照"，不计扣分。
- §3.1 以 WindowsSandbox.exe 宿主进程三重身份校验作为会话锚点：broker 进程与来宾 VM 生命周期的实际绑定关系属真机验收项（§7 已列），不影响本轮设计评分。

**结论**：设计文档覆盖完整、边界诚实（明确"不是功能已交付声明"）、并主动识别出 v0.1 全局 TUN 与按应用分流的真实衔接风险（§4.4 要求另证 DIRECT 绕过）——这是超出任务字面要求的有价值设计发现。全部核验证据与申报逐字一致，无扣分项。**PASS 40/40**。
