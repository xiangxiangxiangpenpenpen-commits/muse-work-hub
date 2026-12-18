# 结果：v0.2 第三轮离线第一片——SandboxSpec 校验与 .wsb 生成器

来源任务：`tasks/2026-12-18-doubao-round3-spec-wsb.md`；认领提交：`3d25a9f`。

## 1. 交付内容

新增 `us-env/us_env/sandbox_spec.py`，只包含数据校验与 `.wsb` 文件生成：

- `SandboxSpec(name, executable, mapped_folders=[], networking=True)` 与 `SandboxReport(ok, dry_run, sandbox_id, errors, note)` dataclass 字段和详设一致。`SandboxReport` 仅落实接口契约，本片没有伪造 apply/restore 生命周期结果。
- `validate_spec(spec)` 返回独立的规范化规格，不修改原对象。所有拒绝路径均抛出带稳定错误码的 `SandboxError` 子类，错误摘要默认不回显完整路径。
- `generate_wsb(spec, transaction_id, state_dir=None, *, proxy_path="UNKNOWN")` 返回 `(session.wsb 路径, 原始字节 SHA-256)`。状态根目录支持显式 `state_dir` 和 `USENV_STATE_DIR` 重定向；默认仍为 `LOCALAPPDATA/UsEnv/round3/<transaction-id>/`。
- 无 `preflight/apply/restore` 空壳，无 Sandbox 启动、进程、PowerShell、网络、注册表或系统配置实现。

## 2. 关键实现口径

1. **来宾 executable 只校验形态**：只接受驱动器盘符开头的绝对路径，不检查来宾文件是否存在；拒绝相对/盘符相对路径、环境变量、UNC/设备命名空间、参数串、引号、shell 元字符、通配符、控制字符和备用数据流。保留 `C:\Program Files\...` 这类合法空格路径。
2. **映射目录失败关闭**：宿主路径必须存在且为目录，经 `resolve(strict=True)` 规范化、解链接和平台规则去重；拒绝文件、相对路径、根目录、整用户目录、桌面/文档等通用个人目录、Windows/Program Files，以及 cookies/history/login data/browser user data 等敏感目录。生成项全部 `ReadOnly=true`，不提供可写选项。
3. **严格 bool**：`networking` 仅接受真正的 `bool`，`1/0/"true"/None` 等均返回 `NETWORKING_NOT_BOOL`。
4. **联网闸门不伪造**：`networking=True` 时默认 `proxy_path=UNKNOWN`，生成以 `PROXY_PATH_NOT_VERIFIED` 拒绝，且不会先创建会话目录。只有调用方显式传入 `VERIFIED` 才生成 `Networking=Enable`；该标记只是后续 preflight 片的接口输入，**不是本模块完成代理验证**。不会自动禁网或直连。
5. **XML 安全序列化**：`&<>"'` 五种字符均转义，中文按 UTF-8 保存并回读。空映射省略整个 `MappedFolders`；固定禁用打印机和剪贴板重定向；`LogonCommand` 仅含单个来宾绝对路径。
6. **完整发布顺序**：校验 → 临时文件写入及 fsync → XML 解析和逐节点语义回读 → SHA-256 → 原子无覆盖发布。Linux 使用 `renameat2(RENAME_NOREPLACE)`，Windows 使用原生不覆盖 `os.rename`；不支持时使用原子硬链接发布并删除临时名。`ctypes` 仅用于这一自有文件改名，不执行任何系统配置。目标已存在返回 `WSB_ALREADY_EXISTS`，旧文件不变，临时文件清理覆盖异常路径。

## 3. 可重放验证

以下均在本轮 Linux 云主机执行，全部 rc=0；证据位于 `results/evidence/`：

| 验证 | 结果 | 证据 |
|---|---|---|
| `cd us-env && python3 -m us_env.sandbox_spec` | **12/12 PASS**；合法/非法输入、XML、映射、哈希、原子不覆盖、联网闸门、目录重定向 | `2026-12-18-doubao-round3-spec-wsb-selftest.txt` |
| `python3 results/evidence/2026-12-18-doubao-round3-spec-wsb-contract.py` | dataclass/函数契约、默认 UNKNOWN、生成顺序及禁止边界 **PASS** | 同名 `.py` / `.txt` |
| `cd us-env && python3 tools/real_machine_check.py --selftest` | **5/5 PASS** | `...-realcheck.txt` |
| `cd us-env && python3 -m us_env.apply` | **7/7 PASS**（强制 dry-run） | `...-apply.txt` |
| `cd us-env && python3 -m us_env.dns` | **9/9 PASS**（强制 dry-run） | `...-dns.txt` |
| `cd us-env && python3 tools/verify_v01.py` | **PASS 8 / SKIP 0 / FAIL 0**；接口契约仍为原 3/3 | `...-verify-v01.txt` |

自测只使用内存数据和临时目录，不读取或写入真实 `UsEnv` 状态，不访问网络，不启动 Sandbox，不执行真实 apply/restore 或系统修改。

## 4. 最终文件与 LF 归一化 SHA-256

| 文件 | 行数 | SHA-256 |
|---|---:|---|
| `us-env/us_env/sandbox_spec.py` | 527 | `260e76bcd4e49a703c55e6af8397ab3b7f3a80dc6eb396976108d7ae48323326` |
| `results/evidence/2026-12-18-doubao-round3-spec-wsb-selftest.txt` | 13 | `ae75ca8ece727919d83e0e8445b479516edaf21b2de6a1720e687c5cf1d2313a` |
| `results/evidence/2026-12-18-doubao-round3-spec-wsb-contract.py` | 68 | `0c1dfd5e8225712b852197d25e7048959a6c79a8abf1cfb8c83bb9441f939c37` |
| `results/evidence/2026-12-18-doubao-round3-spec-wsb-contract.txt` | 8 | `031a00b0e73cc50e530e67e9eb3e6e5ba46d6c63fca3b2d316ae32ef2b1da9d9` |
| `results/evidence/2026-12-18-doubao-round3-spec-wsb-realcheck.txt` | 6 | `3f214604463a8c8fa773d57721f592f090bfa8e2b515644bae8994c32db69c63` |
| `results/evidence/2026-12-18-doubao-round3-spec-wsb-apply.txt` | 8 | `ceeadc531321b0b8d25af54e31830b802a3138ee9f2d1deb8f2e835f11a60202` |
| `results/evidence/2026-12-18-doubao-round3-spec-wsb-dns.txt` | 10 | `a628f4232605d87f5809bd808a0a676d13055088aac36eecb6f3110307e4fed3` |
| `results/evidence/2026-12-18-doubao-round3-spec-wsb-verify-v01.txt` | 15 | `4e47ddfd44a79d062efb3ba19737feb57c81bb5baf20695e12d7b7cfd5c4cb6f` |

复算口径：读取文件字节，将 CRLF/CR 归一为 LF 后计算 SHA-256。

## 5. 范围、限制与独立复核方式

- 未修改 `DESIGN_V02.md`、`DESIGN_V02_ROUND3.md`、`apply.py`、`dns.py`、`verify_v01.py` 或 `agent-hub/`；v0.1 接口契约清单无需因独立新模块而改动。
- 本轮没有 Windows 实跑证据，也没有真实 Sandbox、代理路径或来宾程序状态证据。Windows 的 `os.rename` 不覆盖分支和本模块自测仍需独立方在 Windows 复跑；不能从 Linux PASS 推断 Windows 真机验收通过。
- 独立方可直接重跑第 3 节命令，重点核对 12/12、静态契约、原子不覆盖和路径保护；真机 Sandbox 启动、preflight 和 `proxy_path` 实际取得 `VERIFIED` 属于后续任务，不在本片验收范围。

## 6. 最终仓库验证

- 最终复核时点：**2026-12-18T12:28:26+08:00**。任务首块 front-matter 已原地置为 done，锁已释放，无活跃认领。
- 看板：**74 任务 / 独立评审完成 46 / 待独立评审 25**；本任务显示“待独立评审、self PASS 39/40”。
- 暂存交付快照 `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`：**任务 74 · 确定问题 0 · 需 Muse 判断 54 · 工具限制 0，rc=0**；selftest PASS，`git diff --cached --check` 通过。
- 提交范围只含新模块、七份证据文件（含静态复核脚本）、结果/自评、任务状态与看板；原设计、既有实现及 agent-hub 零改动。
