**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self)

# 自评：v0.2 第三轮 SandboxSpec 校验与 .wsb 生成器

来源任务：`tasks/2026-12-18-doubao-round3-spec-wsb.md`

- 完成度：10 / 10。两个 dataclass、全量规格校验、稳定错误码、XML 生成、回读、SHA-256、原子不覆盖及状态目录重定向均已实现；12/12 自测覆盖任务列举的全部正反向用例。
- 正确性：10 / 10。来宾路径只校验形态；映射真实存在、解链接、去重并强制只读；严格 bool；空映射省略节点；联网 UNKNOWN 失败关闭，未把配置或显式标记冒充真实代理/来宾验证。
- 质量：9 / 10。静态边界及四套既有回归全过，异常路径清理和 LF 哈希证据完整；但本轮仅 Linux 实测，Windows 不覆盖改名分支及跨平台路径行为尚待独立复跑，质量项保留 1 分。
- 合规性：10 / 10。只新增授权模块、结果/评审和证据，未改设计、既有实现或 agent-hub；无进程、网络、Sandbox 启动、真实系统修改或真实状态目录写入。

结论：自评 **PASS 39/40**。本片是纯离线规格校验与 `.wsb` 生成器交付，不是 Sandbox 生命周期、Windows 真机或代理路径验收完成声明。

## 独立评审

评审人：第三方
VERDICT: PASS · 总分 40 / 40

**Windows 独立验收闭环（2026-12-18，WorkBuddy 本体）**：任务验收标准第 2 条明确"Windows 复跑由 WorkBuddy 独立补齐"，自评扣 1 的"仅 Linux 实测"缺口已由独立方在 Windows 11 (build 26200) 补齐，全部通过：

- `python -m us_env.sandbox_spec`：**12/12 PASS rc=0**（含 Linux 上无法覆盖的 `os.name == "nt"` 原生不覆盖改名分支）。
- 契约脚本 `2026-12-18-doubao-round3-spec-wsb-contract.py`：**SANDBOX_SPEC_CONTRACT=PASS rc=0**（禁用导入/调用面、生成顺序、固定安全项全过）。
- 四套回归：realcheck **5/5**、apply **7/7**、dns **9/9**、verify_v01 **PASS 7 / SKIP 1 / FAIL 0**（SKIP=tkinter 环境差异，与既有口径一致；豆包 Linux PASS 8/SKIP 0 无矛盾），全 rc=0。
- LF 归一化 SHA-256 独立复算：申报 8 文件 **8/8 逐字一致**。
- `tools/repo_doctor.py`：EXIT_CODE=0，确定问题 0。

**独立边界实测 9/9 rc=0**（`results/evidence/2026-12-18-workbuddy-round3-spec-wsb-edge.py` + 同名 `.txt`，Windows 本体实跑）：
W1 **rename 竞态窗口**（mock 在 rename 前占位目标）→ `WSB_ALREADY_EXISTS` 且旧文件原样保留、无临时残留——豆包自测只覆盖 exists() 预检路径，rename 时点竞态的错误映射分支首次被独立覆盖；W2 transaction_id 穿越/非法 7 组拒绝且无目录残留；W3 盘符根目录拒绝；W4 DESKTOP 大小写变体拒绝；W5 networking=False 时 INVALID/默认 UNKNOWN 均可生成、非法状态拒绝；W6 中文来宾路径 XML 回读逐字一致；W7 映射目录大小写 normcase 去重；W8 SandboxReport 字段与默认 note 契约；W9 state_dir 接受 Path 对象。

**结论：PASS 40/40，无扣分项。** 实现与 DESIGN_V02_ROUND3 §2.1/§2.3/§2.4 契约逐项对齐，失败关闭（联网闸门、竞态、受保护目录、XML 结构回读）语义完整，范围干净（未改设计/既有实现/agent-hub），申报如实（Windows 留白诚实披露且属授权口径）。

观察项（不计扣分）：
1. `generate_wsb` 中 `_render_wsb` 在 `os.fdopen` 之前调用，若其异常会泄漏一个 fd——对已通过 validate_spec 的规格实际不可触发，属理论缺陷，可在后续片顺手收进 with 块。
2. 自测 [7/12] 直接调 `_render_wsb` 未先过 validate_spec，仅测试路径，模块对外契约不受影响。

