# 结果：内置子集解析器支持 flow-style + 21 项边界脚本归档复核

来源任务：tasks/2026-12-17-doubao-fallback-flow-style.md

## 1. 实际修改

### flow-style 节点解析

- `us-env/us_env/nodes.py` 新增私有 `_parse_flow_mapping()`，支持 `- {name: ..., server: ..., type: ..., port: ..., region: ...}` 单行节点。
- 逗号只在引号外分隔键值对；双引号反斜杠转义、YAML 单引号双写均有扫描处理，引号内逗号保留在原字段值中。
- 缺右花括号、键值缺冒号、引号未闭合等坏行返回 `None` 并由 `_simple_clash_proxies()` 跳过；空字典不再进入 proxies，后续合法行仍可继续解析。
- 不改 `Node`、`ConfigSource`、`discover_configs()`、`load_nodes()` 等公开接口和数据结构；block 风格逻辑保留。
- `python -m us_env.nodes` 自测从 4 项续为 7 项：[5] block + flow 混合及五字段，[6] 双/单引号内逗号，[7] 三条坏行跳过及后续好行恢复。

### 原 21 项边界脚本

- 本轮通过 `git ls-files`、`git cat-file` 和文件历史核实：`results/evidence/2026-12-17-doubao-status-board-boundaries.py` **已经随 `c4824f5` 入库，当前 `origin/main` 可直接读取**，因此没有重写原测试本体或伪造第二次归档。
- 在 Linux / Python 3.12.11 实跑该原文件，21/21 PASS、rc=0；完整环境、命令和输出已追加到 `results/evidence/2026-12-17-doubao-status-board-fix-original-21.txt`，原历史输出保持不变。

## 2. 真实验证

统一环境：Linux x86_64 云主机，Python 3.12.11。所有节点均为临时 `.invalid` 假节点。

| 验证 | 结果 | rc |
|---|---|---:|
| 新增 flow-style 专项 | **3/3 PASS**；强制 `import yaml` 抛 ImportError 后，真实 `load_nodes()` 读出 block + flow 共 2 个美国节点，日本节点和坏行均剔除 | 0 |
| `python -m us_env.nodes` | **7/7 PASS** | 0 |
| 豆包节点发现既有夹具 | **4/4 PASS** | 0 |
| WorkBuddy 节点边界 | **4/4 PASS** | 0 |
| 原 21 项 status_board 边界 | **21/21 PASS** | 0 |
| `python tools/verify_v01.py` | **PASS 8 / SKIP 0 / FAIL 0** | 0 |

原始输出：

- `results/evidence/2026-12-17-doubao-fallback-flow-style.txt`：flow 专项、7 项自测、两套既有夹具及 v0.1 验收的五组命令与 rc。
- `results/evidence/2026-12-17-doubao-status-board-fix-original-21.txt`：原 21 项历史输出及本轮 Linux 复跑输出。
- 新增专项脚本：`results/evidence/2026-12-17-doubao-fallback-flow-style.py`，可独立复跑强制无 PyYAML 的 `load_nodes()` 集成路径。

## 3. 范围与真机边界

- 未修改 `apply.py`、`health.py`、`gui.py`、`tools/status_board.py` 或 `design/`，未写真实订阅、节点或凭据。
- 本轮证明的是 **Linux 临时夹具和强制无 PyYAML 分支**，不是用户 458KB 真机配置的完整验收，也未做真实代理切换、TUN/DNS 或美国出口测试。
- 待 Muse / WorkBuddy 在 Windows 无 PyYAML 环境复跑：`python results/evidence/2026-12-17-doubao-fallback-flow-style.py`，并在 `us-env/` 运行 `python -m us_env.nodes`。如用真实配置补充验证，只记录节点数量、美国筛选与 region，不打印或入库 raw、订阅和凭据。

## 4. LF 归一化 SHA-256

口径：先将 CRLF / CR 归一为 LF，再计算 SHA-256。

- `us-env/us_env/nodes.py`：`2918454606048dfbe4f037d47bafc54241b5b1d1d004309c194f009d2f6bacc3`
- `results/evidence/2026-12-17-doubao-fallback-flow-style.py`：`7cabb87beb10f7db7ddd5685e55967cd69116ec9b1d524566dc07a3f453f953c`
- `results/evidence/2026-12-17-doubao-fallback-flow-style.txt`：`8ec67aefb974783c463efb437bbf460d2b8641e519b4a1587520bf66cbaacc2d`
- `results/evidence/2026-12-17-doubao-status-board-boundaries.py`：`3d3c7a57e334c88d52656fdd184abbff157408da36ac9cfbe9f6f207802fa9b4`
- `results/evidence/2026-12-17-doubao-status-board-fix-original-21.txt`：`84e661cbbbcbd21b3d2e9fd6d6292b581991660617a615a40983dcc0e9e0def2`

结论：任务指定解析修复、续号自测、原 21 项脚本可复跑证据与全部回归均完成；等待 Muse / 第三方独立评审及 Windows 真机复核。
