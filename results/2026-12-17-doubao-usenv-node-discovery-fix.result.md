# 结果：v0.1 Clash Verge Rev 节点发现修复

来源任务：tasks/2026-12-17-doubao-usenv-node-discovery-fix.md
执行环境：云主机 Linux，Python 3.12.11；未接触用户 Windows 真机。

## 1. 实际改动

- `us-env/us_env/nodes.py`
  - 新增 `%APPDATA%\io.github.clash-verge-rev.clash-verge-rev\profiles\*.yaml`；
  - 新增 `%APPDATA%\io.github.clash-verge-rev.clash-verge-rev\clash-verge.yaml` 候选源；
  - 旧三条 clash-verge 路径原样保留；
  - 修正 clash-meta 的 `\ clash.meta` 多余空格；
  - `_expand()` 仅在非 Windows 上把反斜杠转换为 POSIX 分隔符，便于 Linux 用真实目录夹具直接执行 `discover_configs()`；Windows 分支保持原路径不变。
- `us-env/us_env/gui.py`
  - 仅修改 `on_apply()` 一处：确认后若节点列表为空，日志明确写入“没有可用节点：未发现美国节点，请确认 Clash Verge 已安装且订阅里有美国节点”，并直接返回，不启动 apply、不进入 busy 状态。

未修改 `DESIGN_V01.md`、`apply.py`、`health.py` 或既有接口。

## 2. 夹具与回归验证

新增 `results/evidence/2026-12-17-doubao-usenv-node-discovery-fix.py`，全部使用临时目录和 `.invalid` 假节点：

1. **[1/4] 真实 Roaming 布局**：创建 `io.github.clash-verge-rev.clash-verge-rev/profiles/test.yaml`，混合一个圣何塞美国假节点与一个日本假节点；同时创建真实命名的 `clash-verge.yaml` 和 clash-meta 夹具。`APPDATA` 指向夹具后，`discover_configs()` 找到 3 个预期源；profile 的 `load_nodes` 只返回 **1 个美国节点，region=US-CA，非美国节点 0**。
2. **[2/4] 路径兼容**：旧 clash-verge 3 条、新真实路径 2 条均存在，clash-meta 错误空格为 0。
3. **[3/4] 主配置与样例回归**：没有 `proxies:` 的 `clash-verge.yaml` 返回空列表且不报错；`sample-config/config.yaml` 仍解析出 **3 个美国节点**。
4. **[4/4] 0 节点 GUI 回调**：用无 Tk 的回调替身模拟空节点列表，确认只写明确日志，`APPLY_STARTED=False`，不改动系统。

完整实跑：

- 本任务夹具：**4/4 PASS，rc=0**；
- `python3 -m us_env.nodes`：**4/4 PASS，rc=0**；
- `python3 tools/verify_v01.py`：**PASS 8 / SKIP 0 / FAIL 0，rc=0**。

原始输出：`results/evidence/2026-12-17-doubao-usenv-node-discovery-fix.txt`。

任务状态头改为 done、释放锁后复跑看板：**52 任务 / 独立评审完成 25 / 待独立评审 24，rc=0**；本任务正确列为“待独立评审”，当前无活跃认领。

## 3. 真机待验边界

本轮完成的是 **Linux 临时目录夹具、模块自测和无 Tk 回调替身验证**，不是用户 Windows 真机验收。仍待 Muse / 真机验收方确认：

- 用户机器实际 `%APPDATA%\io.github.clash-verge-rev.clash-verge-rev\` 下能发现订阅与主配置；
- 真实界面“重新检测”能列出订阅中的美国节点；
- 0 节点时“一键美国”日志提示符合预期；
- 有节点后的真实切换、TUN/DNS、出口与恢复不在本任务实测范围内，未宣称通过。

## 4. LF 归一化 SHA-256

以下哈希均先将 CRLF 转为 LF，再计算 SHA-256：

- `us-env/us_env/nodes.py`：`58e13eed3041a68ef8dfd83cfcbaaf87498a32aa048aee0e648cb7eb8c1d3268`
- `us-env/us_env/gui.py`：`0f2e8b0e324cc6bcadf7ab37c5b7e80ae5bc252ded76d8dcdc1d7cffaa90fbe6`
- `results/evidence/2026-12-17-doubao-usenv-node-discovery-fix.py`：`bdbb01809f9ec52b796efee3b8c398b28338d3db175f4dd037a827d2a61a9533`
- `results/evidence/2026-12-17-doubao-usenv-node-discovery-fix.txt`：`5cd9cb63b441388f4117eb28fc842a11d4a690d5f242b818266d1cd4e8d3f073`

仓库未写入任何真实节点、订阅或凭据。
