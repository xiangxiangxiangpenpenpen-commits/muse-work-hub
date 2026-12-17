# flow 映射 YAML 语义保真度修复结果

来源任务：`tasks/2026-12-17-doubao-flow-mapping-fidelity.md`

## 实现

- 在 `us-env/us_env/nodes.py` 内新增私有 `_parse_flow_scalar()`，flow 标量不再用笼统的 `strip('"\'')` 去引号。
- 未引号值中空白后的 `#` 进入行内注释状态；引号内 `#` 保留，注释中的逗号不会误拆字段。
- 单引号双写 `''` 还原为一个字面单引号；双引号中的 `\"` 与 `\\` 分别还原为字面双引号和反斜杠。
- 未闭合引号、 dangling 反斜杠、闭引号后多余字符仍返回 None，由既有坏行跳过逻辑处理。
- 未改 `Node`、`ConfigSource`、`discover_configs()`、`load_nodes()` 公开接口或数据结构；block 分支未改。`apply.py`、`health.py`、`gui.py`、`tools/status_board.py` 均未修改。

## WorkBuddy 回归断言的必要校正

原 E2 断言要求 `"US\"q"` 经 `_simple_clash_proxies()` 后仍保留反斜杠，与本轮 F3 要求 `\"` 还原为字面双引号直接冲突，无法同时满足。为统一新语义，仅将 E2 的期望值从 `US\"q` 校正为 `US"q`，输入、检查项目和其它 12 项均未改；原始失败日志 `2026-12-17-workbuddy-flow-style-edge.txt` 保留作历史基线。本轮 13/13 原始输出另存于豆包交付日志。

## 验证

环境：Linux x86_64，Python 3.12.11，解释器 `/opt/python3.12/bin/python3`。完整环境、命令、原始 stdout/stderr 与 rc 均在 `results/evidence/2026-12-17-doubao-flow-mapping-fidelity.txt`。

| 验证项 | 结果 | rc |
|---|---:|---:|
| `python -m us_env.nodes`（含新增 [8]–[10]） | 10/10 PASS | 0 |
| WorkBuddy flow E/F 边界 | 13/13 PASS（E 10 + F 3） | 0 |
| 强制无 PyYAML 的真实 `load_nodes()` 集成 | 3/3 PASS | 0 |
| 豆包节点发现夹具 | 4/4 PASS | 0 |
| WorkBuddy 节点路径边界 | 4/4 PASS | 0 |
| 原看板边界 | 21/21 PASS | 0 |
| `us-env/tools/verify_v01.py` | PASS 8 / SKIP 0 / FAIL 0 | 0 |

新增自测 [8] 还直接断言注释后的 `port` 可由 `_to_int()` 转为 443，并验证引号内 `#` 不剥离；[9]、[10] 分别验证单引号双写和双引号/反斜杠转义还原。

语义边界说明：任务指定的 `{name: a # c}` 子集行为按“剥离注释、保留 `name=a`”实现；本机 PyYAML 对该完整单行文本会抛 `ParserError`，因此这里没有把该子集行为冒称为完整 YAML 解析能力。单引号双写与双引号转义的预期值已用本机 PyYAML 对照一致。

## 真机与能力边界

- 本轮证据均为 Linux 临时 `.invalid` 夹具、直接函数测试和强制无 PyYAML 的集成测试；未在 Windows 真机或用户真实大配置上复验。
- 未验证真实代理切换、TUN、DNS、美国出口或故障恢复，也未写入真实节点、订阅或凭据。
- 内置解析器仍是 Clash YAML 子集；本任务只承诺 `\"`、`\\` 两种双引号转义，其它双引号转义保持原样，复杂 YAML 仍交由 PyYAML。
- 独立复核方式：在上述环境复跑证据日志中的七组命令；Windows 另需复跑 nodes 自测、WorkBuddy 13 项和真实配置脱敏夹具。

## LF 归一化 SHA-256

- `us-env/us_env/nodes.py`：`64e1b72ee6719ddbf36a1325a62d470490566922aec5e8fc89472ba48ebd8a1f`
- `results/evidence/2026-12-17-workbuddy-flow-style-edge.py`：`66d15512a60d411125be36ec2c6d82b69eca35bfc0852a5fce11f32568df107d`
- `results/evidence/2026-12-17-doubao-flow-mapping-fidelity.txt`：`42a767737ef54333ddbbc0a95276fbda0e8a4c99f61149c5f5f74dbf5107e66c`
