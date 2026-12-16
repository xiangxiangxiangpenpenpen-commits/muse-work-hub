# 一键美国环境 v0.1 —— 界面 + 用户说明

- 执行：WorkBuddy 本体（local）
- 完成时间：2026-12-17 01:25 +08:00
- 来源任务：`tasks/2026-12-17-workbuddy-usenv-gui.md`
- 设计依据：`us-env/DESIGN_V01.md` §3.1（模块接口契约）
- 认领锁：`tasks/2026-12-17-workbuddy-usenv-gui.claim.json`（workbuddy，TTL 2h）

## 做了什么

| 文件 | 改动 |
|---|---|
| `us-env/us_env/gui.py` | 新增：Tkinter 界面 + Backend 适配层 + 无显示器自检。仅标准库，无新依赖。 |
| `us-env/README.md` | 新增：中文大白话用户说明（是什么/怎么用/会改什么/怎么恢复/找不到节点怎么办）。 |

只动了这两个文件，**没有碰引擎文件**（nodes.py / health.py / apply.py / main.py 均由豆包负责，尚未落地）。

### 界面（gui.py）

一个窗口，含任务要求的全部元素：

- **节点列表**：Treeview，列为 名字 / 地区 / 延迟(ms) / 速度(Mbps) / 标记；最优那条标 `★ 最优`（绿色）。
- **大按钮"一键美国"** + **"恢复"** + **"重新检测"**。
- **状态面板**：出口 IP / 归属地 / 时区 / TUN / DNS 泄漏。
- **日志区**：带时间戳、只读、自动滚到底。

交互约定已落实：

- 涉及系统改动的按钮（一键美国/恢复）**操作前弹窗确认**，明确提示需要管理员权限、会改时区/TUN/DNS/防火墙；
- **失败不假装成功**：异常在日志区写明 + 弹窗 showerror，按钮流程因异常中断时状态不误报；
- 耗时操作走工作线程，UI 更新经 `queue` + `after` 回主线程，不卡界面、无跨线程直接改控件。

### 接口对齐（关键）

按 §3.1 用 **Backend 适配层**统一调引擎，界面不私自改接口、不直接碰引擎内部：

- `nodes.discover_configs()` / `nodes.load_nodes(source)`
- `health.rank(nodes)` / `health.best(nodes)`
- `apply.apply(node)` / `apply.restore()` / `apply.status()`

引擎未落地时用 **DEMO 假数据**跑通全部按钮流程；引擎落地且接口函数齐全（启动时反射检查 callable）后**自动切真数据，界面代码不改**。读字段用 duck typing（同时兼容 dataclass 属性和 dict 键），不假设具体类型。

**假数据全部是明显假值**：节点用 `*.invalid` 域名、名字带 `[演示]`、IP 显示 `DEMO（未检测）`，绝不伪装成真实节点/IP/凭据；仓库里没有任何真实节点、secret、订阅链接。

### 三种模式

- `auto`（默认）：探测引擎，可用则 real，不可用则 demo；
- `demo`：强制演示，不调引擎、不改系统；
- `dry-run`（`USENV_GUI_MODE=dry-run`）：即使引擎在也只做只读探测，apply/restore 明确返回"未执行"。

## 怎么测的 / 验证结果

### 实测（本机跑过）

1. **语法编译**：`python -m py_compile us_env/gui.py` → OK（Python 3.13.14）。
2. **模块导入**：`from us_env import gui` → OK；缺 tkinter 时降级为占位基类，模块仍可导入。
3. **后端流程自检** `python us_env/gui.py --selftest` → **6/6 通过**：
   - [1] 节点检测：3 行演示节点，恰好标出 1 个最优；
   - [2] 一键美国（演示）：明确返回"未修改系统"；
   - [3] 恢复（演示）：明确返回"无需恢复"；
   - [4] 状态面板：显示 DEMO 占位，非编造真值；
   - [5] 演练模式：明确返回"未执行"；
   - [6] 失败安全：DEMO/dry-run 均不触碰系统。
4. **忽略规则**：`git check-ignore` 确认 `us-env/us_env/__pycache__/*.pyc` 已被忽略，未入库。

### 没验证 / 环境约束（如实标注）

- **Tk 窗口未做真实渲染冒烟测试**：本机 Python 3.13 为精简版，**未内置 tkinter**（`import tkinter` 报 `ModuleNotFoundError`）。界面代码符合"只用标准库 Tkinter、不引新依赖"的要求，但本机无法实例化窗口、无法实点按钮。已在代码里做优雅降级（缺 tkinter 时启动时给出明确提示，selftest 照常可跑）。**建议老大在自己带 tkinter 的机器上第一次启动时做一次界面冒烟。**
- **真实引擎对接未验证**：nodes/health/apply 尚未落地，real 模式的调用路径无法端到端验证；接口是按 §3.1 契约写好并做了 callable 反射检查，引擎落地后需联调一次。
- **真改系统那几步未执行**：按设计 §5 与任务"不强行改开发机系统"要求，时区/TUN/DNS/防火墙的真实改动一律没在开发机上跑；全部为 dry-run/DEMO 演练。

## 待 Muse / 豆包确认的点（非阻塞）

1. `apply.status()` 返回类型 §3.1 未明确定义字段（只写"当前 IP/归属地/时区/TUN/DNS"）；gui 用 duck typing 读 `ip/geo/timezone/tun/dns_leak`，与 `ApplyReport` 字段对齐。若豆包的 `Status` 用别的字段名，需在此对齐——**这是接口契约问题，请 Muse 拍板，我不私自改接口**。
2. `main.py` 统一入口（豆包写）接 gui 时，用 `App(Backend())` 即可；`--gui` 参数如何转发到本模块由 main.py 决定。
3. README 中"手动指认配置文件"入口标注为"后续版本"，因 §3.1 的 `discover_configs()` 目前无参数入口；如 v0.1 要支持，需 Muse 确认是否扩展接口。
