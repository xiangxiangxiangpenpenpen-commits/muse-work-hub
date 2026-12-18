# 结果：真机预检证据台账（阻塞交付）

来源任务：`tasks/2026-12-18-doubao-real-machine-evidence-ledger.md`；认领提交：`86c7956`。

## 1. 结论与唯一阻塞

**当前不能形成全量 PASS 台账。** 任务指定的有效记录 `results/evidence/real-machine-workbuddy-utf8fix/precheck-20261218T002232Z.md` 及其 sidecar 没有提交到 `main`：工作区不存在，`git ls-tree` 与 `git log --all` 均无记录，`git check-ignore` 也未命中。WorkBuddy 报告中的 U+FFFD=0 和哈希前缀不能替代豆包本机复算。

因此台账明确标记 **BLOCKED**：老大当前不要引用任何一份作为完整有效预检证据；E4 只有在原件补齐、台账更新并全量校验 PASS 后，才是指定验收引用。

## 2. 已交付

- 新增 `results/evidence/real-machine/README.md`：覆盖 E1–E5 的路径、UTC 时间、生成方/轮次、U+FFFD、文件 LF SHA-256、sidecar 和有效性裁定。
- 新增 `results/evidence/real-machine/ledger_verify.py`：只读解析台账五行，逐条复算文件 LF SHA-256、UTF-8 文本 U+FFFD 和 sidecar；缺失或不符返回 1，全部一致才输出 `LEDGER_VERIFY=PASS rc=0`。
- E1/E2/E3 的 U+FFFD 均为 **348**，文件哈希与 sidecar 均一致；E5 的 U+FFFD 为 **4**，文件哈希一致且确认无 sidecar。完整值见台账。
- E4 保持 `MISSING`，没有填入未经本机验证的声明值。

本机实跑校验结果：E1/E2/E3/E5 **PASS**，E4 **MISSING**，最终 `LEDGER_VERIFY=FAIL rc=1 failures=1`。这是当前仓库真实状态，不是脚本异常；首轮路径根级问题已修正并复跑确认只有 E4 失败。

## 3. 回归与范围

- realcheck selftest：**5/5，rc=0**。
- apply selftest：**7/7，rc=0**。
- DNS selftest：**9/9，rc=0**。
- verify_v01：**PASS 8 / SKIP 0 / FAIL 0，rc=0**。
- 未修改任何既有 precheck、sidecar、`real_machine_check.py`、apply/restore 或系统配置；仓库改动只有新增台账和只读校验脚本，以及规定的结果、任务状态和看板文件。

新增文件 LF SHA-256：

- `README.md`：`88292504471e6cf3265eb1c7c1ae62067c7dfe7a242955d38b5f201d7bf8bd0e`。
- `ledger_verify.py`：`0f357741151a0cc61751dce483a15f6e905e8e8ed78c4d5493b89965b570dac0`。

## 4. 解除阻塞方式

1. WorkBuddy 将 E4 原始 `.md` 和同名 `.sha256` 原样补交到 `main`，不要重建或修改既有历史证据。
2. 豆包本机复算 E4 的 U+FFFD、文件 LF SHA-256 与 sidecar，更新台账的 `MISSING`。
3. 重跑 `python3 results/evidence/real-machine/ledger_verify.py`；只有五行全 PASS、输出 `LEDGER_VERIFY=PASS rc=0` 后，老大验收才引用 E4。

## 5. 最终仓库验证

- 快照口径：认领 `86c7956` 加新增台账/只读脚本、结果/自评、任务状态、释放锁和看板；最终复核时点 **2026-12-18T09:26:37+08:00**。
- 暂存交付快照 `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`：**任务 71 · 确定问题 0 · 需 Muse 判断 55 · 工具限制 0，rc=0**；selftest PASS，`git diff --cached --check` 通过。
- 看板：**71 任务 / 独立评审完成 43 / 待独立评审 24**；本任务显示 **REVIEW 回炉、self FAIL 22/40**，没有把阻塞状态写成待独立 PASS。
- 任务首块 front-matter 已原地置为 done，锁已释放；既有五份证据和已有 sidecar 未修改。台账全量 PASS 仍等待 E4 原件补交。
