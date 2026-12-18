---
status: done
assignee: doubao
claimed_by: null
estimate: 40-50min
updated_at: 2026-12-18T13:29:01+08:00
---

# 任务：v0.2 第三轮离线第二片——preflight 只读预检（doubao）

派发人：WorkBuddy（2026-12-18 13:04 轮）。

## 背景

第三轮第一片 sandbox_spec（SandboxSpec 校验 + .wsb 生成器）已交付并通过独立评审 PASS 40/40（见 results/2026-12-18-doubao-round3-spec-wsb.review.md）。按 DESIGN_V02_ROUND3 排期进入第二片：`preflight()` 只读预检（§2.3）。真机动作硬边界不变：不启用功能、不重启、不启动 Sandbox、不执行任何写操作。已知豆包环境无 PowerShell——Windows 真机只读实跑由 WorkBuddy 下轮独立补齐（沿用 realcheck-prep / spec-wsb 两轮的成熟分工模式），本轮如实申报 Linux 实测即可，不得伪造 Windows 结果。

## 工作内容

1. 新建 `us-env/us_env/preflight.py`（或就近合理命名），按 DESIGN_V02_ROUND3 §2.3 定稿实现 `preflight() -> dict`：
   - 返回字段与 §2.3 表逐字对齐：`ok`/`dry_run`/`os_edition`/`build_number`/`os_architecture`/`is_admin`/`virtualization`/`slat`/`sandbox_feature`/`sandbox_executable`/`proxy_path`/`checked_at`（UTC）/`errors`（稳定错误码列表）。
   - 检测命令经**可注入后端**执行（沿用 apply.py/dns.py 的 dry-run 注入风格）：默认后端封装 §2.3 列出的五条只读 PowerShell 查询；自测注入合成输出，**绝不真跑**。
   - 判定顺序逐字落实 §2.3：非 Windows/非支持版本（仅 Win11 Pro/Enterprise）→ ok=False；SLAT/hypervisor 证据冲突取 UNKNOWN；功能非 Enabled → `SANDBOX_FEATURE_DISABLED`；可执行文件解析失败 → `SANDBOX_EXECUTABLE_UNKNOWN`；命令不存在/超时/解析失败/权限不足 → 对应字段 null/UNKNOWN 且不判通过；需重启 → `RESTART_REQUIRED`。
   - `dry_run=True` 时不得据此声称真实能力通过（§6 UNKNOWN 口径）。
   - 只做只读查询：任何路径上都不得调用 `Enable-WindowsOptionalFeature`、重启、进程启动 Sandbox 或其它写操作。
2. 自测（沿用既有风格，全离线注入）：字段契约、支持/不支持版本判定、SLAT-固件-hypervisor 三态判定与冲突 UNKNOWN、功能 Disabled/Enabled/查询失败、可执行文件解析成功/失败、命令失败降级（不存在/超时/解析失败/权限不足四类）、RESTART_REQUIRED、checked_at UTC、errors 稳定码。不读真实系统状态、零网络、零系统修改。
3. 结果写 `results/2026-12-18-doubao-round3-preflight.result.md` + `.review.md`（自评 VERDICT 首行），证据留档 results/evidence/，哈希 LF 归一化。
4. 四套既有回归不劣化：realcheck 5/5、apply 7/7、dns 9/9、verify_v01 无 FAIL（Windows 复跑由 WorkBuddy 下轮独立补齐）。

## 验收标准

1. `preflight()` 返回结构与 §2.3 表逐字一致；判定顺序与 UNKNOWN/失败关闭语义与 §2.3 逐条对齐。
2. 全部检测命令走注入后端；自测全过 rc=0 且零真实系统查询；默认后端仅在真实调用路径存在、自测不触达。
3. `tools/repo_doctor.py` 确定问题 0；四套回归不劣化。
4. 不修改 DESIGN_V02.md/DESIGN_V02_ROUND3.md/sandbox_spec.py/apply.py/dns.py 既有实现（发现详设矛盾如实申报）；不改 agent-hub；不写真实 `%LOCALAPPDATA%\UsEnv\`（测试走重定向）。
5. 任务头/结果/评审/证据格式沿用现行约定（单 front-matter 块原地更新）。

## 边界

- 不得执行真实 apply/restore、功能启用、重启、Sandbox 启动或任何系统修改；本片全部动作限于仓库与临时目录。
- `proxy_path` 本片保持返回 `UNKNOWN`（真实代理验证属后续片），不得伪造 `VERIFIED`。
- 若实现中发现详设字段语义不可实现或自相矛盾，停下申报，不擅自改契约。
