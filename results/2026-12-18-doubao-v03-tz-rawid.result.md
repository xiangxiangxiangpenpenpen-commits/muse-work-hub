# 结果：v0.3 真机复跑收尾——TZ 原始 ID 透出与口径注释恢复

来源任务：`tasks/2026-12-18-doubao-v03-tz-rawid.md`；认领提交 `8f013fb`。

## 1. 交付内容

- `main.py::_select_node` 恢复“真实 apply 必须真测；导入 health 前打开 LIVE，避免 dry-run 的 None 被当成最优”的关键口径注释。`USENV_PROBE_LIVE=1` 与节点选择行为不变。
- `time_sync.py` 新增内部 `_with_raw_timezone()` 注释组装辅助函数：`status()` 和 `restore()` 在非美区映射返回 `UNKNOWN` 时，于 note 追加 `；Windows 时区原始 ID=<raw id>`；命中六种美国 IANA 映射时 note 保持原口径。
- 未新增或修改 `TimeReport` 字段，未修改 `ProfileReport`；`timezone` 仍按原契约返回 IANA 或 `UNKNOWN`，raw id 只存在于 note。
- `browser_profile.py::_cleanup_new_profile` 的中英混排笔误改为“可证明为本模块新建的空档案”，仅注释修正。
- `time_sync` 自测续为 11 项，覆盖非美区 status/restore 成功报告的 raw id 透出，以及美国映射 status/restore 不追加 raw id；`--selftest-v03` 汇总相应更新为 26 项。

## 2. 验证口径与结果

本轮全部在 Linux 云主机执行，使用 dry-run、内存后端、合成输入或临时目录；未执行真实 apply/restore、Windows 命令、浏览器启动、NTP 同步或系统修改。以下命令均 rc=0：

| 验证 | 结果 | 证据 |
|---|---|---|
| `cd us-env && python3 -m us_env.main --selftest-v03` | diagnostics **5/5**、browser_profile **10/10**、time_sync **11/11**，合计 **26/26 PASS** | `...-selftest.txt` |
| `python3 results/evidence/2026-12-18-doubao-v03-feature-upgrade-contract.py` | 静态契约与 CLI 冒烟 **10/10 PASS** | `...-contract.txt` |
| `cd us-env && python3 tools/real_machine_check.py --selftest` | **5/5 PASS** | `...-realcheck.txt` |
| `cd us-env && USENV_DRY_RUN=1 python3 -m us_env.apply` | **8/8 PASS** | `...-apply.txt` |
| `cd us-env && USENV_DRY_RUN=1 python3 -m us_env.dns` | **9/9 PASS** | `...-dns.txt` |
| `cd us-env && python3 tools/verify_v01.py` | **PASS 8 / SKIP 0 / FAIL 0** | `...-verify-v01.txt` |

证据文件均位于 `results/evidence/`，文件名前缀为 `2026-12-18-doubao-v03-tz-rawid-`。

## 3. 最终文件与 LF 归一化 SHA-256

| 文件 | 行数 | SHA-256 |
|---|---:|---|
| `us-env/us_env/main.py` | 166 | `1b82a056de8ea84a877ba696b315103ebcb3e72795f3a8db91e89a31dfcf104b` |
| `us-env/us_env/time_sync.py` | 559 | `59117f873fdaca4aadd2d953e027811500c56a8496085716261a12490d8f62e2` |
| `us-env/us_env/browser_profile.py` | 562 | `7511a3dcb0cf70018a45cb765d5a036ccb4c6fa48b0b08a1c28235f39376a209` |
| `results/evidence/2026-12-18-doubao-v03-tz-rawid-selftest.txt` | 30 | `10d00c2862f44fd55927e104527f99cd5a4a683c99db3e4a47f85a23e22f90d0` |
| `results/evidence/2026-12-18-doubao-v03-tz-rawid-contract.txt` | 11 | `3dde4840d6e3ed5925843ff5695e2ced7156589c4585843e691df74cf419a406` |
| `results/evidence/2026-12-18-doubao-v03-tz-rawid-realcheck.txt` | 6 | `3f214604463a8c8fa773d57721f592f090bfa8e2b515644bae8994c32db69c63` |
| `results/evidence/2026-12-18-doubao-v03-tz-rawid-apply.txt` | 9 | `d421d24cb58fff4ec75a961366c90df12fa24cbc4ddd5bf40ec6330a91e79dfb` |
| `results/evidence/2026-12-18-doubao-v03-tz-rawid-dns.txt` | 10 | `a628f4232605d87f5809bd808a0a676d13055088aac36eecb6f3110307e4fed3` |
| `results/evidence/2026-12-18-doubao-v03-tz-rawid-verify-v01.txt` | 15 | `4e47ddfd44a79d062efb3ba19737feb57c81bb5baf20695e12d7b7cfd5c4cb6f` |
| `results/evidence/2026-12-18-doubao-v03-tz-rawid-repo-doctor.txt` | 70 | `074122e23af57c39b8b62c80b4d256cb0c460b674106724c2c208fe69fd7abfc` |

## 4. 范围与限制

- 未改 `TimeReport` / `ProfileReport` 字段契约，未改 GUI、apply、dns、sandbox_spec、preflight 或 agent-hub。
- 本轮仅完成评审指定的注释、非美区 note 透出与离线断言；没有据此宣称 Windows 真机时区、NTP 或完整应用已验收。
- Windows 真机复跑由 WorkBuddy 下轮独立执行；验证时可运行 `python -m us_env.main --time-status`，非美区应在 note 看到原始 ID，美区映射报告口径应保持不变。

## 5. 最终仓库验证

- 最终复核时点：**2026-12-18T14:37:56+08:00**。任务首块 front-matter 已置 done，锁已释放。
- 看板：**81 任务 / 独立评审完成 49 / 待独立评审 26**；本任务为待独立评审、self PASS 40/40。
- 完整暂存交付快照 `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`：**任务 81 · 确定问题 0 · 需 Muse 判断 58 · 工具限制 0，rc=0**；`REPO_DOCTOR_SELFTEST=PASS`，`git diff --cached --check` 通过。
- 仓库体检原始输出留存于 `results/evidence/2026-12-18-doubao-v03-tz-rawid-repo-doctor.txt`。
