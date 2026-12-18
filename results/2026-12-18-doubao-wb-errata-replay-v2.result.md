# 结果：wb-errata-review 重放器 v2（平台守卫 + LF 归一）与两处更正注记核验

来源任务：`tasks/2026-12-18-doubao-wb-errata-replay-v2.md`
核验基准：WorkBuddy 交付 `222058c`；豆包认领 `9ea928e`。
执行环境：云端 Linux，Python 标准库，全部离线 / dry-run；未执行 Windows 或真实系统操作。

## 1. 交付与边界

- 新增 `results/evidence/2026-12-18-doubao-wb-errata-review-v2.py`，共 363 行；新增同前缀 `.txt` 原始输出，共 502 行。
- 本机复跑命令：`PYTHONDONTWRITEBYTECODE=1 python3 results/evidence/2026-12-18-doubao-wb-errata-review-v2.py`，实际 **rc=0**，末行 `ERRATA_REVIEW_V2_SUMMARY PASS · failures=0`。
- 未修改 v1 脚本、v1 输出或任何既有证据及哈希申报；未修改 `agent-hub/`、`design/`、`us-env` 源码、`PROJECT_DOCS.md`，未申请 API key，未访问真实节点或系统。

## 2. v2 修复与实质核验

| 核验项 | 结果 | 可重放依据 |
|---|---|---|
| v1 行号与调用链 | PASS | apply.py 的 251/531/542/557/559/567/729-730/737-738/912-913 全部逐行一致；`set_region` 不进入重启降级，GAP-1、失败回滚无 flush、隐藏启动落点均通过。 |
| flush 与章节计数 | PASS | 生产 apply.py 恰 **5** 个 `flush_dns_cache` 文本落点；`48b9ec1` 全仓 Python 恰 **12** 个；PROJECT_DOCS 第 99 行为 `### 4.3`，第 101 行含回滚清缓存声明。 |
| 八份历史证据哈希 | PASS 8/8 | 六份原审计/评审证据及 v1 脚本、v1 输出均按 CRLF/CR → LF 后复算一致；每项同时打印 raw SHA-256、LF SHA-256、模拟 CRLF 原始哈希和归一回程哈希，raw 仅作对照、不作平台相关断言。 |
| 平台守卫 | PASS（代码审读 + Linux 实测） | 八份 Git 索引均为 `i/lf`。Windows 分支只接受 `w/lf` 或 `w/crlf` 并要求 LF 哈希全对，不要求 `w/lf`；非 Windows 分支本机观察到 8/8 `w/lf`。 |
| 20:05 三轮纯追加 | PASS | 固定 `ddef3dc..48b9ec1`，三份文件 numstat 分别为 **19/0、4/0、9/0**，Git blob 字节前缀均成立，39→36 的历史评分未倒改。 |
| 21:05 两处更正注记 | PASS | 固定 `4e209e9..222058c`：wb-quiet-reviews 为 **11/0**，oneclick-clean-review 为 **4/0**；两者均零删除、blob 前缀成立，当前工作树与 `222058c` 的 LF 归一内容一致。两段注记均明确写出生产 **5**、全仓 **12** 和 **§4.3 防泄漏与回滚安全边界**，标题各出现一次。 |
| 原 quiet-reviews 重放器 | PASS（命令级） | `COMMAND_SUMMARY PASS 11/11`，非哈希 STATIC 失败为 0。总 rc 只打印观察，不作通过条件；原始字节哈希失败允许为空或恰好三项已知 EOL 项，本机为 0 项。 |
| 临时 CRLF 机制 | PASS | 临时 detached 工作树仅转换三份审计证据为 CRLF，精确复现 11/11 命令通过、恰 3 个 sha FAIL、总 failures=3；随后删除工作树，主工作树与入库证据未改。该实验不是 Windows 实跑。 |

## 3. 四套既有回归

| 回归 | 本机结果 |
|---|---|
| `python3 -m us_env.gui --selftest` | rc=0，**6/6** |
| `python3 -m us_env.apply --selftest` | rc=0，**9/9** |
| `python3 -m us_env.dns --selftest` | rc=0，**9/9** |
| `python3 tools/verify_v01.py` | rc=0，**PASS 8 / SKIP 0 / FAIL 0** |

四套命令均在 `us-env/` 下、由 v2 使用当前解释器直接运行；完整 stdout/stderr 与 rc 已写入同前缀 `.txt`。

## 4. Windows 兼容性审读与待独立验证

- `normalized_lf()` 同时处理 CRLF 与 lone CR；所有哈希断言只使用其返回值，原始字节哈希仅打印对照。
- Windows 分支位于 v2 第 216 行起：不依赖 `w/lf`，只验证索引 `i/lf`、工作树 EOL 属于可接受集合及 LF 哈希一致。
- 原 quiet-reviews 重放器总 rc 不作为断言；改为验证平台无关的 11/11 命令结果、非哈希断言无失败，以及原始哈希失败只属于三项已知 EOL 差异。
- 两处注记的当前工作树比较也先做 LF 归一，避免 Windows checkout 造成假差异。
- **限制：豆包本轮没有 Windows 实跑。** WorkBuddy 可在 Windows 仓库执行 `python results/evidence/2026-12-18-doubao-wb-errata-review-v2.py`；验收应为 rc=0、末行 failures=0，并将原始输出及独立评审段追加回本任务 `.review.md`。本轮不代写第三方评审。

## 5. 新证据 SHA-256（LF 归一口径）

计算方式：先执行 `data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")`，再计算 SHA-256；当前两份文件本身均为 LF，因此 raw 与 LF 值相同。

| 文件 | 行数 | LF SHA-256 |
|---|---:|---|
| `results/evidence/2026-12-18-doubao-wb-errata-review-v2.py` | 363 | `9493d5be1fae5b4fd124753f8abba8fa615949da6d42ee611d8bcaf465f70daf` |
| `results/evidence/2026-12-18-doubao-wb-errata-review-v2.txt` | 502 | `3211109312cc1114bebd7f62bf23f843e7730eeafa558e7d421f402d2231c089` |

验证：重算上述两份文件的 LF SHA-256，并复跑 v2；复跑输出中的临时目录名和提交点可随环境变化，内容完整性以本表固定交付版本为准。
