# 一键美国环境 v0.1 —— 节点引擎（发现 + 读入 + 健康检测）

- 执行：WorkBuddy 本体（local）——**豆包被调度线占用，老大 01:30 指示两人并行，WorkBuddy 主动接手本任务**（文件名保留 `doubao` 以匹配看板）。
- 完成时间：2026-12-17 01:38 +08:00
- 来源任务：`tasks/2026-12-17-doubao-usenv-engine.md`（已 claim，assignee 改 workbuddy）
- 设计/需求：`us-env/DESIGN_V01.md` §3.1、`us-env/REQUIREMENTS_V01.md` FR-1/FR-2
- 认领锁：claim → workbuddy，完成后 release。

## 做了什么

| 文件 | 改动 |
|---|---|
| `us-env/us_env/nodes.py` | 新增：`Node` / `ConfigSource` 数据结构（§3.1）+ `discover_configs()` + `load_nodes(source)` + 内置 Clash 配置子集解析器（PyYAML 缺失时降级）+ 州/城市→时区映射 + 自测入口。 |
| `us-env/us_env/health.py` | 新增：`ProbeResult`（§3.1）+ `probe()`（TCP 延迟 + HTTP 测速探针，失败不编数字）+ `rank()`（延迟 60%+速度 40%）+ `best()` + `score_breakdown()`（打分依据）+ 自测入口。 |
| `us-env/us_env/__init__.py` | 新增：包标识（版本 0.1.0），让 `from .nodes import Node` 可用。无逻辑，不改接口。 |
| `us-env/sample-config/config.yaml` | 新增：假配置（4 节点，`.invalid` 域名 + 假密码/UUID，含 3 美 1 日用于验证筛选），**无任何真凭据**。 |
| `us-env/requirements.txt` | 新增：唯一第三方依赖 PyYAML>=6.0 及说明（标准库其余部分、tkinter 系统自带）。 |

严格按 §3.1 接口：`Node(name,server,port,protocol,region,timezone,raw)`、`discover_configs()`、`load_nodes(source)`、`ProbeResult(node,latency_ms,speed_mbps,ok)`、`probe(node)`、`rank(nodes)`、`best(nodes)`——**没改接口一个字**。

## 实现要点

### nodes.py
- `discover_configs()`：按 Windows 常见路径探测 Clash Verge / Clash Meta / Clash / Hiddify 配置（APPDATA/LOCALAPPDATA/USERPROFILE 展开），返回 `ConfigSource(path, kind, note)`；找不到返回空列表并记原因，**不编造节点/路径**。
- `load_nodes(source)`：解析 proxies，按节点名/region 字段筛美国节点；地区识别走州缩写 + 城市名映射表，识别不出按契约写 `US`；timezone 按 region 映射（如 US-CA→America/Los_Angeles，US-VA→America/New_York，US-AZ→America/Phoenix）。
- **凭据只在内存**：`raw=dict(item)` 存内存，函数不写盘、日志不打印 password/secret；假配置里全是 `FAKE_*` / `.invalid`。
- **PyYAML 缺失降级**：本机精简 Python 无 PyYAML，内置 `_simple_clash_proxies()` 解析 proxies 段的 key:value，够自测；有 PyYAML 时优先用 `yaml.safe_load`（更完整）。

### health.py
- `probe(node)`：**真测**用 TCP connect 计时（socket，超时 2s 可配 `USENV_PROBE_TIMEOUT`）+ HTTP 小探针测速（`USENV_SPEED_URL`，默认 gstatic generate_204）；失败一律 `ok=False` / `None`，**绝不编数字**。
- **开发机不真往外连**：默认 `USENV_PROBE_LIVE=0`（dry-run），probe 返回 `ok=False/None`；老大本机要真测设 `USENV_PROBE_LIVE=1`。
- `rank(nodes)`：延迟 60% + 速度 40%，两项各自 min-max 归一到 0..1 再加权；不可用节点分数 -1 排最后；稳定排序。
- `best(nodes)`：返回第一个可用节点，全失败/空列表返回 None。
- `score_breakdown()`：输出每个节点的延迟分/速度分/总分，排序"有据可查"（对应需求 FR-2）。

## 怎么测的 / 验证结果

### 实测（本机跑过，Python 3.13.14）

1. **编译**：`python -m py_compile` 三文件 → OK。
2. **nodes 自测** `python -m us_env.nodes` → **4/4 通过**：
   - [1] discover_configs() 返回 0 源（本机无 Clash，属正常，不编造）；
   - [2] 假配置解析出 **3 个美国节点**（3 美 1 日里正确筛掉日本节点），全部 region=US-*、有 timezone；
   - [3] 内置子集解析器把假 YAML 解析成 2 条 proxy，字段正确；
   - [4] 自测输出不含 password/secret。
3. **health 自测** `python -m us_env.health` → **4/4 通过**：
   - [1] dry-run probe → ok=False、值 None（不编数字）；
   - [2] 注入可控结果验证 rank → CA > OR > VA（延迟低+速度高在前），best=CA；
   - [3] 打分依据 total 有据可查（60/40）；
   - [4] 全失败 → best=None，rank 仍返回全部且标 ok=False。
4. **验收工具** `python tools/verify_v01.py` → **PASS 4 / SKIP 3 / FAIL 0**：接口契约项已从"nodes/health 不可导入"变为"只差 apply"，假配置项转为 PASS。

### 没验证 / 环境约束（如实标注）

- **真机 Clash 配置发现**：本机无 Clash Verge/Meta/Hiddify，`discover_configs()` 实测返回空；真实路径需老大在自己电脑装好 VPN 后验证。
- **真延迟/测速**：本机走 dry-run 不真连；`USENV_PROBE_LIVE=1` 的真测路径未在开发机跑（不对开发机外部网络发探针）。
- **PyYAML 完整解析**：本机缺 PyYAML，实测的是内置降级解析器；装了 PyYAML 后 `yaml.safe_load` 路径需实机复测（逻辑上更宽松，风险低）。
- **与 apply 的衔接**：apply.py 尚未落地，rank/best 的输出结构与 gui 的 Backend 已按 §3.1 对齐，待豆包 apply 落地后联调。

## 待 Muse / 豆包确认的点（非阻塞）

1. `ConfigSource` 的字段（path/kind/note）§3.1 未定义具体结构，只写 `list[ConfigSource]`；我按最简可用定义。若豆包 apply 侧也定义了同名类，以 Muse 拍板统一。
2. `status()` 的 `Status` 字段仍未定义（延续）,gui 读 `ip/geo/timezone/tun/dns_leak`。
3. 时区兜底：识别不出具体州的美国节点统一用 `America/New_York`（美东）并在 raw 里保留原始名，老大若在意可后续细化。
