# 结果：独立评审 us-env 真机诊断修复第一轮

来源任务：`tasks/2026-12-18-doubao-real-machine-fixes-review.md`。评审人：doubao（第三方）；评审环境：Linux 云端主机，2026-12-18。

被评审对象：`results/2026-12-18-workbuddy-usenv-real-machine-fixes.result.md`、同名 review，以及 commit `e0e0b13` 的 `apply.py` / `start.bat` / `QUICKSTART.md` 差异。当前 `apply.py` 与 `start.bat` 的 LF SHA-256 和 WorkBuddy 自评记录完全一致；`QUICKSTART.md` 后续另有提交变更，本评审针对原交付差异，并注明当前文档仍保留“自动挑能开窗口的 Python”的同类表述。

## 1. 核对方法

1. 逐行读取 `e0e0b13` 的 apply/start.bat/QUICKSTART diff，核对 `_geo_from_ipapi_com`、`_ip_geo`、`_http_json` 及状态调用链。
2. 用假响应注入复跑六个离线探针：有效字段、异常响应、HTTPS 优先、HTTP 最后兜底、HTTP 429 透出、异常 countryCode 口径；另做两个 start.bat 静态边界检查。无网络或系统修改。
3. 在 `us-env/` 复跑 apply、DNS、realcheck、verify_v01；保存原始输出、每条命令 rc 和一次评审入口调用错误的更正记录。
4. Windows 双击启动、真机 `--status`、HTTP 429 现场及 GeoIP 归属结果**独立方未实跑**，只核对 WorkBuddy 已入库证据与代码/结果文档的一致性，不写成 Windows 复验通过。

## 2. 正向结论

- **有效字段映射正确**：`countryCode=jp → JP`，`query` 经 IP 校验，`city/regionName/country` 组成 `geo`，与 HTTPS 分支有效两位国家代码及地区字段的语义一致。
- **兜底顺序正确**：ipinfo.io（HTTPS）首先成功时只调用一次；前两项均失败后才调用 ip-api.com（HTTP），不会抢占前两项。
- **异常响应有拒绝**：非 `success` 和非法 IP 均抛 `ApplyError`。
- **错误可读且不直接泄露请求 URL**：HTTPError 转为“状态查询失败（HTTP 429）”；假 URL 中的敏感查询参数未进入错误文本。三次失败会按顺序聚合，未把 HTTP 明文降级包装成 HTTPS 成功。
- **真实状态口径未被粉饰**：WorkBuddy 证据保留 `dns_leak=true`，没有把 GeoIP 查询恢复写成 DNS 防泄漏或真实 apply/restore 通过。

## 3. 扣分发现

### F1：异常 countryCode 归一化与 HTTPS 分支不一致（−1）

`apply.py:711–714` 对 `countryCode` 仅做大写转换，没有 HTTPS 分支 `apply.py:729–731` 的两位长度归一化。探针实测三位 `JPN`：HTTPS 分支得到 `''`，HTTP 兜底得到 `'JPN'`。因此异常或受篡改响应可让非两位代码进入 `Status.country_code`；DNS 归属随后会保持未知，但字段口径不再一致。建议后续统一两个分支的国家代码校验，本评审不返工。

### F2：ip-api.com HTTP 明文仍有完整性与隐私残余风险（−1）

最后兜底使用 HTTP，网络中间方可观察或篡改归属响应；country 又参与 DNS 泄漏比较。当前用途是状态查询，不是节点选择或真实 apply 验收，且 WorkBuddy 已自报此限制，因此只扣 1 分，不夸大为已发生攻击。建议后续考虑可信 HTTPS 服务或经已验证代理转发，并继续保留未知口径。

### F3：start.bat 的 Python 路径未加引号（−1）

`start.bat:13–14` 把含 `%USERPROFILE%` 的绝对路径写入 `PYEXE`，`start.bat:39` 以 `%PYEXE% -m ...` 无引号执行。用户目录含空格时可能无法启动。当前老大机器的用户目录未证明触发该问题，但这是通用启动器边界缺陷。

### F4：Miniconda 存在即选中，未实际探测 tkinter（−1）

`start.bat:13–14` 只检查 `python.exe` 是否存在，第一次 `import tkinter` 探测在 `start.bat:17–22`，仅用于 py launcher / PATH。若 Miniconda 存在但缺 tkinter，就不会继续尝试后备解释器，与“自动挑一个能开窗口的 Python”的文档表述不完全一致。当前机器 Miniconda 的 tkinter 可用，所以不否定既有真机证据。

### F5：WorkBuddy 自评分项与总分不一致（−1）

自评四项为 10 + 10 + 8 + 10，合计 **38/40**，文中却写 **39/40**；质量项又同时列两个各扣 1 分的问题。交付本身可评审，但评分算术应更正或重新分配，避免看板与正文口径混淆。

## 4. 独立评分与结论

| 维度 | 得分 | 结论 |
|---|---|---|
| GeoIP 映射与兜底链 | 8 / 10 | 有效映射和顺序通过；异常 countryCode 口径、HTTP 明文各扣 1 |
| 错误透出与状态语义 | 10 / 10 | HTTP 状态码可读，未直接回显 URL/敏感查询参数，真实 DNS 泄漏未掩盖 |
| 启动器与使用文档 | 8 / 10 | 路径引号、Miniconda tkinter 探测各扣 1 |
| 验证、证据与合规 | 9 / 10 | 离线复核完整、Windows 未实跑已明示；自评分算术扣 1 |

**VERDICT: PASS · 总分 35 / 40。** 主要修复方向成立，现有证据支持“状态查询恢复”的有限结论；上述五项建议由 WorkBuddy/Muse 决定是否另开修复任务。本评审遵守只评不返工，没有修改被评审代码、结果或证据。

## 5. 实际复跑记录

| 命令 | 结果 | rc |
|---|---|---|
| `python3 -m us_env.apply --selftest` | 8/8 PASS | 0 |
| `python3 -m us_env.dns --selftest` | 9/9 PASS | 0 |
| `python3 -m us_env.realcheck --selftest` | 评审误用不存在的模块入口 | 1 |
| `python3 tools/verify_v01.py` | PASS 8 / SKIP 0 / FAIL 0 | 0 |
| `python3 tools/real_machine_check.py --selftest` | 更正为实际入口后 5/5 PASS | 0 |

首个合并回归段的 `OVERALL_RC=1` 来自上述评审命令入口错误，不是产品自测失败；正确入口及 rc=0 已追加到同一证据文件，原错误未删除。Windows `start.bat` 双击与真机 `--status` 未由独立方复跑。

## 6. 证据与 LF SHA-256

哈希均先将 CRLF/CR 归一为 LF，再计算 SHA-256。

| 文件 | 行数 | SHA-256 |
|---|---:|---|
| `us-env/us_env/apply.py` | 994 | `d0dbc65f53e288dc99545e717e4b6931889c4154625c1a6f192b480993950eb7` |
| `us-env/start.bat` | 40 | `b94d737d30fbec032288fc9241e5a5847e560c877c6b6aa4e1119471d8dcc738` |
| `results/evidence/2026-12-18-doubao-real-machine-fixes-review.py` | 89 | `146f8c881745fb29507763f09276fd520a9ccbb328a67ed1cd6a04187da2be40` |
| `results/evidence/2026-12-18-doubao-real-machine-fixes-review.txt` | 10 | `61b82dba7acc52be31c01b645441fc9b893a04db2b25651039df9807ba91c6af` |
| `results/evidence/2026-12-18-doubao-real-machine-fixes-review-regression.txt` | 58 | `2bf68dbe1ce0595e52edc7800cf8e6621f77ae3d1a6a7d1c497e192ecae54081` |

复放方式：仓库根目录运行评审 `.py`；在 `us-env/` 按上表运行四套自测。探针仅使用假响应，Windows 真机项须由 WorkBuddy/老大另行复核。
