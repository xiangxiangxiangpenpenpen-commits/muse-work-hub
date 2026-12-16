# 核查并修复 6 处 v0.2 网关遗留问题

- 执行：WorkBuddy 本体（local，不走 API 网关）
- 完成时间：2026-12-16 00:10（12-17 凌晨）
- 来源任务：`tasks/2026-12-16-workbuddy-v02-fixes-audit.md`
- 做法：按当前 main 代码逐项核查，**没有套用旧版整文件补丁**（旧补丁基于 commit 26204cb，会抹掉 N1–N7 + 常驻运行器的改动）

## 逐项结论（6 项都有结论 + 证据）

| # | 问题 | 结论 | 证据（文件 + 行号 / 自测） |
|---|---|---|---|
| 1 | `REVIEW_MIN_SCORE` 死配置 | **仍存在，已修复** | 核查时 `reviewer.py` 只有 `PASS_SCORE = 24` 常量、无任何 `os.environ` 读取；`.env.example:34` 写了 `REVIEW_MIN_SCORE=24` 但没人用。修复：`reviewer.py:39` 新增 `get_pass_score()`，`reviewer.py:113` 改用它判定 verdict，`main.py:90` 的 `--status` 显示当前通过线。自测 29 |
| 2 | 评审分数非 dict 崩溃 | **仍存在，已修复** | 核查时 `_try_parse_json` 只保证外层是 dict，嵌套 `scores` 若为 list/str，`render_review_md` 的 `scores.items()` 会抛 AttributeError。修复：`reviewer.py:54` 新增 `normalize_scores()`，`reviewer.py:109`（review 入口）与渲染入口各护一层。自测 30 |
| 3 | 坏任务文件拖垮整轮 poll | **仍存在，已修复** | 核查时 `hub.scan_tasks()` 是列表推导 `parse_task(p) for p in ...`，任一文件解码/读取异常即整轮抛出。修复：`hub.py:221-238` 改为逐文件 try/except，跳过坏文件、打印 ERROR、写审计 `task_skipped`，其余任务照常跑。自测 31 |
| 4 | 未装 python-dotenv 时 .env 静默忽略 | **仍存在，已修复** | 核查时 `main._load_dotenv()` 只有 `except ImportError: pass`。修复：`main.py:24` 新增内置解析器 `_parse_dotenv_file`（export 前缀 / 注释 / 引号 / 不覆盖已有变量），`main.py:55` 在无 dotenv 时解析并打印明确提示，不再静默。自测 32 |
| 5 | `.env.example` 与实际配置不一致 | **仍存在，已修复** | 核查代码读取项共 22 个，`.env.example` 缺 `QUEUE_ENABLED`、`HUB_WEBHOOK_SECRET`、`HUB_WEBHOOK_SECRET_PREVIOUS`。修复：`.env.example:44,48,49` 补齐三项及说明（`GITHUB_ACTIONS` 是 Actions 运行时自动注入，刻意不列入）。自测 33（22 项全量断言） |
| 6 | `requirements.txt` 注释有问题 | **仍存在，已修复** | 原文件把可选依赖写成被注释掉的需求行 `# python-dotenv>=1.0.0   # 可选：...`（双 # 且 pip 不会安装，取消注释后尾随注释仍在），与"标准库即可运行"并存造成误导。修复：重写为规范说明——内置兜底已保证零依赖运行，并给出可单独执行的 pip 命令（`requirements.txt:1-6`）。自测 34 |

## 改动文件（只动 agent-hub/）

- `agent-hub/agenthub/reviewer.py`：+`get_pass_score()`、+`normalize_scores()`、review/渲染两处接线；
- `agent-hub/agenthub/hub.py`：`scan_tasks()` 单任务解析失败隔离（不整文件覆盖）；
- `agent-hub/agenthub/main.py`：+`_parse_dotenv_file()`、改写 `_load_dotenv()`、`--status` 显示评审通过线、selftest 新增 29–34；
- `agent-hub/.env.example`：补齐 3 项配置；
- `agent-hub/requirements.txt`：注释规范化。

未改 design/、tasks/、results/ 的路径约定；未申请/填写任何 API key。

## 验证

- `--selftest` **34/34 全过**（exit 0）。新增 6 条用例，每项修复一条：
  - [29/34] 阈值接线：默认 24、设 35 时总分 30 判 REVIEW、设 20 时判 PASS、非法值回落 24（含还原现场）；
  - [30/34] scores 非 dict（list/None/str）全部规整为空 dict，数字字符串保留、bool/None 丢弃，渲染不崩；
  - [31/34] 坏任务隔离：临时仓库放一个 UTF-8 损坏文件 + 一个正常文件 → scan_tasks 只返回正常文件，run_once 不崩、状态 no_adapter；
  - [32/34] dotenv 内置解析：注释/export/双引号/单引号/非法行/已存在变量不覆盖/override=True 覆盖；
  - [33/34] 22 个 env 配置项与 .env.example 全量对齐；
  - [34/34] requirements.txt 无注释掉的需求行、说明内置兜底与可选安装方式。
- `--status` 实测：适配器/配置段正常，新增"评审通过线：24 / 40（REVIEW_MIN_SCORE，默认 24）"，成本段与健康段不受影响；
- `--once` 实测（临时仓库 + `AUTO_PULL=false AUTO_COMMIT=false`）：正常扫描、no_adapter 任务跳过、无新产出跳过 commit，无回归。

## 不确定处与验证方式

1. 第 3 项选了"跳过坏文件 + 审计 task_skipped"而非新增专用事件——便于复用 06 号已有枚举；如需单独统计解析错误，可在 audit EVENTS 里扩 `task_parse_error`。
2. 第 4 项内置解析器只覆盖常见 `.env` 语法（KEY=VALUE / export / 注释 / 引号）；复杂语法（变量插值 `${VAR}`、多行值）仍建议安装 python-dotenv——验证方式：装库后 `_load_dotenv()` 返回 `dotenv`，行为与标准实现一致。
3. 第 1 项阈值范围夹在 0–40；设置 >40 的阈值会被静默夹到 40（所有评审都不会 PASS），这是刻意保护，不是遗漏。
