---
status: claimed
assignee: doubao
claimed_by: doubao
updated_at: 2026-12-16T17:30:22Z
---
# 任务：Windows 桌面接入脚本 + 手册（dispatch-windows-setup）

指派给：豆包

## 背景
design/07 §5 要求：把调度网关接到 Windows 任务计划程序，让桌面真的能"每小时唤起一次、
投递一批任务"。本任务做接入脚本与文档，不写调度核心（那是 server/client 的事）。

## 做什么
1. 新建 `scripts/dispatch-task.cmd`（ASCII 注释，避免 GBK 代码页乱码——沿用
   `start-resident.cmd` 第 33 行漏 `%` 的教训）：
   - 用绝对路径定位 python 与 `tools/dispatch.py`（不依赖 cwd，或 `cd /d` 变量必须闭合）；
   - 支持两种用法：投递（带 `--title` / `--body-file`）与查询（`status` / `health`）；
   - 日志追加写 `agent-hub/data/logs/dispatch.log`（`data/` 已被 .gitignore 忽略）；
   - 参数缺失时打印用法并退出，不做危险操作。
2. 更新 `docs/PLATFORM_GUIDE.md` 新增"桌面调度网关"一节（简洁够用即可）：
   - 轨道 A 三步：起服务 / CLI submit --direct / 任务计划程序接入；
   - HTTP 端点速查（health/task/status）、token 与回环限制；
   - 轨道 B 一句话提示（老大本机 `codebuddy /login` 后可用 `--serve`/`-p`，详见
     `docs/CLI_SCHEDULING_FINDINGS.md`），不展开、不写凭证。
3. 自检：用静态检查确认 `.cmd` 里所有 `%VAR%` 成对闭合（现有 main.py selftest 用例 35 有
   同类正则，可复用思路写一段独立小检查或手工核对并在结果里附证据）。

## 验收标准
- `.cmd` 在隔离环境能被 cmd.exe 解析（至少 `--help` / 参数缺失分支不报错），变量闭合检查通过。
- 手册段落与 design/07 / CLI_SCHEDULING_FINDINGS.md 一致，无密钥、无夸大的"立即执行"承诺。
- 只改 `scripts/dispatch-task.cmd` 与 `docs/PLATFORM_GUIDE.md` 相关段落，不碰网关核心。
- 提交显式路径 + `[skip ci]`。

## 交付
- 结果 `results/2026-12-17-doubao-dispatch-windows-setup.result.md`；
- 自评 `results/2026-12-17-doubao-dispatch-windows-setup.review.md`（首行 VERDICT 行，评审人 self）；
- 开工前 claim、交付后 release；commit 带 `[skip ci]`。
