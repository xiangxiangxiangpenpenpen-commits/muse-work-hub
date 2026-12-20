# 家庭版本地部署记录（人工填写）

本文件只说明字段结构，不是许可证明。`home_deployment_record.sample.json` 中的 build 和版本只演示格式，不表示本机实际值；文件故意保留 `unknown` 和 `false`，**不能直接通过校验或放行**。

## 本地路径

按 `REAL_MACHINE_CHECKLIST_HOME.md` §1 在受控 Windows 11 家庭版测试机完成官方安装、版本/签名与许可核对后，将记录保存为：

- 默认：`%LOCALAPPDATA%\UsEnv\home_deployment_record.json`
- 已设置 `USENV_STATE_DIR` 时：`%USENV_STATE_DIR%\home_deployment_record.json`

GUI 和诊断只读取该文件，不自动创建目录、不生成记录、不修改许可内容。真实记录不得复制进仓库；仓库 `.gitignore` 已排除精确文件名 `home_deployment_record.json`。

## 六个必需字段

JSON 根必须是对象，字段必须恰好为以下六项，不能增加或省略：

| 字段 | 类型与校验契约 |
| --- | --- |
| `schema_version` | 整数 `1`，不能写成字符串或布尔值 |
| `windows_build` | 5–6 位数字字符串，并须与 Sandboxie 预检实际读取的 Windows build 完全一致 |
| `sandboxie_version` | 已安装版本字符串，格式为 2–4 段数字，可带 `-` 或 `+` 后缀；须与预检实际版本完全一致 |
| `license_tier` | 人工根据官方依据确认的层级；空白、`unknown`、`unverified`、`待定`、`未确认`均拒绝 |
| `license_verified` | 只有完成官方依据人工核对后才写布尔值 `true`；其他值一律拒绝 |
| `evidence_url` | 官方 HTTPS 依据：`sandboxie-plus.com`、`www.sandboxie-plus.com`、`sandboxie-plus.github.io`，或 `github.com/sandboxie-plus/sandboxie...`；不得含用户名或密码 |

GUI 复用 `sandboxie_backend._validate_record` 的既有校验，不另造规则。通过校验只表示记录可传入 `engage()`；后续预检仍会核对实际 build 和 Sandboxie 版本，不匹配会分别报 `LICENSE_BUILD_MISMATCH` 或 `LICENSE_VERSION_MISMATCH`。

## 失败关闭与隐私

- 文件缺失：诊断状态 `missing`，不传记录，预检保持 `LICENSE_UNKNOWN`。
- 文件存在但损坏、不可读或校验失败：诊断状态 `present`，不传记录并提示按清单 §1 修正。
- 文件有效：诊断状态 `valid`，GUI 仅把记录传给 `engage()`。
- 日志、结果报告和诊断摘要只包含状态与固定原因码，不包含 `license_tier`、版本、build 或 `evidence_url`。

本接线不安装 Sandboxie、不验证真实许可、不连接节点，也不代表真机矩阵已通过。GUI 的“真机验收前未交付”标注继续保持。
