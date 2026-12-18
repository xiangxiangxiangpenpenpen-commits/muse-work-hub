# v0.1 真实联调结果（GUI Backend 接真实引擎）

## 做了什么

按任务要求，让 GUI 的 `Backend` 接**真实引擎**端到端跑一遍：节点发现 → 健康排序 → `apply --dry-run` → `restore` → `status`，逐环节核对返回结构与界面读取是否一致，并校验 Status 字段契约。

**联调方法（不改引擎文件、不改系统）**：本机无 Clash 配置、`health` 非 LIVE 模式 `best()` 返回 None，故在**内存里临时注入**假配置源（`sample-config/config.yaml`）和假探针（ok=True/latency=20ms/speed=88Mbps），模拟"用户本机有可用美国节点"，其余全部走**真实** `nodes.py`/`health.py`/`apply.py`/`gui.py` 代码。`USENV_DRY_RUN=1` 确保 apply/restore 只演练、不碰时区/TUN/DNS/防火墙。注入仅存在于联调进程，未写入任何文件。

## 逐环节实测输出摘要

| 步骤 | 结果 | 判定 |
|---|---|---|
| 0. Backend 模式探测 | `real`（真实引擎接口齐全，已接入） | ✓ |
| 1. 节点发现 + 健康排序 | 3 行（US-洛杉矶-01 / US-弗吉尼亚-02 / US-West-Coast-03），每行含 name/region/latency/speed/best/ok；恰好 1 个 best | ✓ |
| 2. 最优节点 | `US-洛杉矶-01`，`America/Los_Angeles` | ✓ |
| 3. apply --dry-run | 真实 `ApplyReport`：ip=`DRY-RUN（未查询）`、geo=`DRY-RUN US（未查询）`、timezone=`America/Los_Angeles`、tun=True、dns_leak=False、ok=True、dry_run=True | ✓ 结构一致，未编造真实 IP |
| 4. restore | 真实 `RestoreReport`：ok=True、dry_run=True、note="dry-run：已验证原值恢复，未修改系统" | ✓ |
| 5. status | 真实 `Status` 经 Backend 转 dict，5 必需字段全命中，缺失 `[]` | ✓ |
| 契约校验 | `ip/geo/timezone/tun/dns_leak` 全部可读（duck typing），5/5 | ✓ |
| `us-env/tools/verify_v01.py` | PASS 6 / SKIP 1 / FAIL 0（SKIP=tkinter 精简版未装） | ✓ 如实 |

联调完整输出见本机 `/tmp/usenv-integration-after.txt`；结果文件不记录真实出口 IP／凭据。

## 联调发现的问题与小修（只改 gui.py，已写清楚）

1. **status 的 note 冒充真实探测（已修）**：修复前，dry-run 下引擎明明返回 `note="dry-run：未进行公网 IP/DNS 查询"`、ip 为占位值，Backend 却硬编码 `note="真实探测"`，用户会误以为状态面板是真实查询。修复：`status()` 改为透传引擎 note，并据 `dry_run` 标注"演练：未查询公网 IP/DNS"。修复后实测 note 如实显示 dry-run 说明。
2. **字段缺失静默掩盖（已修）**：修复前 Status 缺字段时用 `_attr(..., "?")` 静默填占位，界面显示假状态、不报错。修复：新增 `_STATUS_FIELDS` 契约常量 + `_MISSING` 哨兵，`status()` 先校验 5 个必需字段，缺失即抛 `RuntimeError` 报出来（符合任务"有缺失就报出来、不改接口"）。**负向测试已验证**：注入缺 `timezone` 的 Status，`status()` 正确抛出"Status 缺少界面必需字段：timezone"（不是摆设）。
3. 未改任何引擎文件（nodes/health/apply/main 一行未动），未改 §3.1 接口，只在 gui.py 的 Backend 读取层加契约守卫。

## 未验证 / 需老大真机确认

- Tkinter 窗口未在本机真实渲染（Python 3.13 精简版无 tkinter）；需老大带 tkinter 的 Windows 上跑 `python -m us_env.main --gui` 冒烟。
- 真实 Clash 配置发现、真实延迟测速、真实系统改动（时区/TUN/DNS/防火墙）——本机无配置/无管理员场景，只在 dry-run + 注入假数据下验证了代码路径与字段结构；真机端到端按 QUICKSTART 验收。
- 上面两点是环境/真机限制，非本次联调缺陷；字段契约与 Backend 读取一致性已在真实代码路径上验证通过。
