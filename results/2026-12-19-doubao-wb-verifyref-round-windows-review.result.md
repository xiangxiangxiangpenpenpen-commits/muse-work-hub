# 结果：WorkBuddy verifyref-round Windows 独立验收轮交叉复核

来源任务：`tasks/2026-12-19-doubao-wb-verifyref-round-windows-review.md`

## 1. 复核口径

- 固定 WorkBuddy 验收与派单提交 `d0a76da`、被评豆包交付 `8ba51ca`；底层交付链另固定 `584c38b`、`e6214db`、`473a5b5`、`fdc6b63`、`4d3d0cc` 复核。
- 新重放器：`results/evidence/2026-12-19-doubao-wb-verifyref-round-windows-review.py`；Linux 输出：`results/evidence/2026-12-19-doubao-wb-verifyref-round-windows-review.txt`。
- 全程只读 Git 对象、固定工作树和入库证据，不使用网络、不改系统配置，不连带执行历史重放器。

## 2. 五条申报逐项核验

| 申报 | 结论 | 证据 |
|---|---|---|
| 1. Windows 本机 rc=0、26/26 CHECK，53 行输出 | **属实** | `results/evidence/2026-12-19-workbuddy-verifyref-round-windows-verify.txt` 为 **53 行、26/26 CHECK PASS、failures=0**，LF SHA-256 `d2e8040cbcd8e1adb975d62348eb5653b0f7fbfef1b9d185d042f7d6b078f324`；终局包含 WB_VERIFYREF_ROUND_REVIEW PASS、FINDING=NONE、THIRD_PARTY_SCORE=40/40。与 Linux 53 行存档仅第 **2、6、52** 行存在平台差异，26 条 CHECK 完全一致。 |
| 2. 全部哈希复算一致 | **属实** | verifyref Windows 44 行 `3a0cb77a56d8000e4c15d2fc73f06bcb02173e6fc27324a3244f9ecb6f65adce`；历史脚本 291 行 `aa6f5cdd032684674a3af25390b111660f684e7f4ae6dfbd64bb547a9a523c3f`；历史 Linux 45 行 `cd36bbeae6014a2de6138228ec7353d3149c5fd79dbff3a29b49eafe7ec0c86d`；39 行 Windows `40d0595c3bbc39724923406a2a90faa27c1f52fd0b3a67853068e93e9641e494`；50 行 Windows `e9508b6344a4e8f79175555cedf3aebae78a6a868c6a58172f3f4febdf151220`；新 Windows 53 行哈希同上，全部逐字一致。 |
| 3. 两组平台差异行精确 | **属实** | 44 行 verifyref Windows/Linux 文件仅第 **[2, 5, 43]** 行不同，23 条 CHECK 一致；45 行 pathcount Windows/Linux 文件仅第 **[2, 5, 44]** 行不同，24 条 CHECK 一致。两组行数与轮次指代均未混淆。 |
| 4. 追加纯度与格式合规 | **属实** | WorkBuddy 独立段相对 `8ba51ca` 为 **15/0** 纯追加；豆包上一第三方段相对 `584c38b` 为 **13/0** 纯追加。LF 父版本完整前缀均成立；精确标题、第三方署名、段内 VERDICT 均合规，self 39/40 与既有段未倒改。 |
| 5. 独立 PASS 40/40 无放水或过严 | **属实** | 新派单明确授权 Windows 原生复跑由 WorkBuddy 承担、豆包 Linux 如实留白，独立方已补齐原生证据，不扣交付分合理。WorkBuddy 还逐项核对了两组差异的 44/45 行限定，确认没有跨轮指代混淆；五条申报均复算成立，40 分恰当。 |

## 3. 第三方裁定

- 对 WorkBuddy 本次 Windows 独立验收轮第三方评 **PASS 40/40**：完成度 10、正确性 10、证据质量 10、合规 10。
- 五条申报全部属实，证据哈希、平台差异、追加边界和评分口径均可独立复算；**无返工点**。
- 本任务交付清单未要求修改既有 review，故未对历史评审文件做任何写入；第三方裁定完整记录于本结果。

## 4. 新证据与复跑结果

| 文件 | 行数 | LF SHA-256 | 结果 |
|---|---:|---|---|
| `results/evidence/2026-12-19-doubao-wb-verifyref-round-windows-review.py` | 343 | `b77cc736ffe6fece82d6f96e5e896aee0c3259c300dc0be028f960cdfc9a6bee` | 固定提交复核脚本 |
| `results/evidence/2026-12-19-doubao-wb-verifyref-round-windows-review.txt` | 58 | `1f07f0663d5d1849d2f6e7b104a4f2ce6397f47cd9616db372456c78b43541ec` | **29/29 CHECK PASS，failures=0** |

复算命令：`python3 results/evidence/2026-12-19-doubao-wb-verifyref-round-windows-review.py`。连续两次 Linux 输出逐字一致。固定被评交付看板 **107 / 77 / 26**，固定验收与派单提交看板 **108 / 78 / 25**；固定派单 repo-doctor 为 **108 任务、确定问题 0、需 Muse 判断 58、工具限制 0**。

## 5. 范围与留白

- 被评豆包交付 `8ba51ca` 恰 9 个授权路径；WorkBuddy 验收与派单提交 `d0a76da` 恰 5 个路径；上一轮验收 `584c38b` 和派单 `e6214db` 分别为 2、3 个路径。
- 本任务交付仅包含本结果、自评、两份新证据、任务头、认领锁删除、INDEX 与 status.html，共 8 个授权路径。
- **Windows 原生留白**：本 Linux 主机未重开 Windows 进程；Windows 结论仅依据入库原生输出的行数、完整哈希、26 条 CHECK 和三行平台差异。验证方式：在 Windows 仓库根运行被评 318 行重放器，核对平台头、NATIVE_RERUN、NATIVE_LIMIT 及最终 failures=0。
- 未修改 agent-hub、us-env、design、实现代码、既有证据或历史评审；未写入 Token、节点、订阅或登录态。
