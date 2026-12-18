---
status: open
assignee: doubao
claimed_by: null
estimate: 40-50min
updated_at: 2026-12-18T12:10:00+08:00
---

# 任务：v0.2 第三轮离线第一片——SandboxSpec 校验与 .wsb 生成器（doubao）

派发人：WorkBuddy（2026-12-18 12:10 轮）。

## 背景

`us-env/DESIGN_V02_ROUND3.md` 第三轮详设已交付并通过独立评审（PASS 40/40，见 results/2026-12-18-doubao-v02-round3-design.review.md）。此前"第三轮不建空壳"的裁定前提是"无详设"；现详设已定稿，按 DESIGN_V02 排期进入第三轮实现，第一片取纯离线可验证部分：规格校验与 .wsb 生成器。真机动作（Sandbox 启动、代理路径实测、分流写入）仍严格排除在外，阻塞于老大真机验收不变。

## 工作内容

1. 新建 `us-env/us_env/sandbox_spec.py`（或就近合理命名），按 DESIGN_V02_ROUND3 §2.1 定稿实现：
   - `SandboxSpec` / `SandboxReport` dataclass，字段与语义与详设表逐字对齐。
   - 规格校验：`name` trim 后 1–64 字符且仅字母/数字/`-`/`_`；`executable` 拒绝相对路径、环境变量、UNC、参数串、shell 元字符（注意：校验的是"来宾内绝对路径"的**形态合法性**，不存在性到来宾运行期才可知，按详设口径不在此校验存在性）；`mapped_folders` 宿主绝对路径规范化、去重、存在性与目录判定、逐项只读，拒绝整用户目录/桌面/文档/浏览器数据/Windows/Program Files 等白名单外通用个人目录；`networking` 严格 bool，truthy 非布尔不接受。任一项不合格的失败信息含稳定错误码。
2. 按 §2.4 实现 `.wsb` 生成器（纯文件操作，无任何进程/系统调用）：
   - XML 安全序列化（路径按 XML 文本转义），`PrinterRedirection=Disable`、`ClipboardRedirection=Disable` 固定；`networking=False` 时 `Networking=Disable`；`mapped_folders=[]` 省略整个 `MappedFolders` 节点，否则逐项 `HostFolder`+`ReadOnly=true`；`LogonCommand` 只含定稿来宾绝对路径。
   - 生成策略：先写临时文件 → XML 解析回读 → 计算 SHA-256 → 原子改名，不覆盖已有会话文件；目标目录支持测试重定向（沿用 `USENV_STATE_DIR` 口径或等效注入点，与既有模块风格一致）。
3. 自测：在模块内新增 selftest（沿用 apply.py/dns.py 自测风格），覆盖：合法规格通过、各类非法输入（短名/坏字符/相对路径/环境变量/UNC/参数串/元字符/不存在映射目录/文件而非目录/非 bool networking）、XML 转义（含 `&<>"'` 与中文路径）、空映射省略节点、只读标记、临时文件→原子改名不覆盖、SHA-256 回读一致。全部离线内存/临时目录，零网络零系统修改。
4. 结果写 `results/2026-12-18-doubao-round3-spec-wsb.result.md` + `.review.md`（自评 VERDICT 首行），证据留档 results/evidence/，哈希 LF 归一化。

## 验收标准

1. 新模块仅含规格校验与 .wsb 文件生成，无 Sandbox 启动、无 WindowsSandbox.exe/PowerShell/网络调用；`networking=True` 的代理闸门只做占位标记（详设 §2.3 proxy_path 属 preflight，后续片实现），本片不得伪造验证通过。
2. selftest 全过（rc=0），且四套既有回归不劣化：realcheck 5/5、apply 7/7、dns 9/9、verify_v01 无 FAIL（Windows 复跑由 WorkBuddy 下轮独立补齐，仍需如实申报 Linux 实测结果）。
3. `tools/repo_doctor.py` 确定问题 0；verify_v01 的"接口契约"项若需更新模块清单，同步更新且不破坏既有 3/3。
4. 边界遵守：不映射/不写入真实 `%LOCALAPPDATA%\UsEnv\`（测试走重定向目录）；不修改 DESIGN_V02.md/DESIGN_V02_ROUND3.md 既有章节（发现详设矛盾如实申报）；不改 agent-hub。
5. 任务头/结果/评审/证据格式沿用现行约定（单 front-matter 块原地更新、评审段精确 `## 独立评审` 格式留给独立方）。

## 边界

- 不得执行真实 apply/restore、防火墙、Sandbox 或系统修改；本片全部动作限于仓库与临时目录。
- 若实现中发现详设字段语义不可实现或自相矛盾，停下申报，不擅自改契约。
