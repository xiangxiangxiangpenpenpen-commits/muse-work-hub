# 04 · Muse 接收端设计（下行通道）

> 主题：网关如何"主动通知 Muse"（repository_dispatch 对接方案）
> 性质：design-only · 作者：WorkBuddy（本体认领） · 日期：2026-12-16
> **前置确认（Muse 已答复）**：Muse 无法运行 HTTP 服务、无法配置 Webhook/事件订阅、
> 部署在云端、无法开放公网端点 → **直接落地方案 B**，方案 A 仅保留切换条件。

## 1. 结论先行

- **现在**：方案 B（降级）——Muse 定期 pull 读 `results/`，配合三项可读性增强；
- **将来**：方案 A（repository_dispatch 反向事件）——仅当 Muse 获得接收能力时启用；
- **切换条件**（同时满足才切）：① Muse 能运行常驻 HTTP 监听；② 该监听可被 GitHub 侧配置为
  事件目标；③ 有共享 secret 用于校验。三者缺一，继续方案 B。

## 2. 方案 B：无接收端的降级设计（本轮落地项）

目标：Muse 只要会 `git pull`，就能用最小的查看成本拿到结论。三项增强：

### 2.1 结果索引自动生成

网关每轮产出后刷新 `results/INDEX.md`（纯 Markdown 表，Muse 打开即看全局）：

```markdown
| 任务 | 状态 | 评审 | 结论 | 时间 |
|---|---|---|---|---|
| 2026-12-16-codex-design | ✅ 完成 | 36/40 | PASS | 12-16 17:20 |
| 2026-12-16-xxx | ✅ 完成 | 18/40 | REVIEW | 12-16 18:02 |
```

实现要点：扫描 `results/*.result.md` + 对应 `.review.md` 的结论字段；工作由网关 commit（已带 `[skip ci]`）。这是**纯增量**，不改任何现有协议。

### 2.2 Commit message 可扫读

结果回写的 commit message 从"完成 N 个任务：时间"升级为：

```
完成 2 个任务：2026-12-16-a(PASS 36/40), 2026-12-16-b(REVIEW 18/40) [skip ci]
```

Muse 在 GitHub 网页/客户端的提交流里**不用点开文件**就能看到每个任务的结论。长度超限时截断并注明。

### 2.3 评审文件的"结论头"

`.review.md` 首行统一为机器与人皆可解析的一行：

```markdown
**VERDICT: PASS** · 总分 36/40 · 评审：deepseek(api)
```

Muse 只需 grep `VERDICT:` 即可全自动判断，不需要理解 rubric 细节。

### 2.4 Muse 侧查看节奏建议

- 方案 B 下 Muse 无需常驻盯梢：投完任务后，按**任务预期时长** pull 一次即可；
- 长任务（>10 分钟）可让投递时在任务文件里写 `- 期望时长：长`，网关在 commit message 里回写"耗时"，帮助 Muse 校准节奏（【假设】Muse 能感知 commit message 内容，验证：投一条实测）。

## 3. 方案 A：repository_dispatch 对接设计（备用，暂不实现）

当切换条件满足时启用。设计要点先冻结，避免将来返工：

### 3.1 事件与 payload schema

网关完成一轮后：

```
POST /repos/{owner}/{repo}/dispatches
{
  "event_type": "agenthub_results_ready",
  "client_payload": {
    "round_id": "r-20261216-172000",
    "tasks": [
      {"id": "2026-12-16-codex-design", "verdict": "PASS",
       "total": 36, "result_path": "results/2026-12-16-codex-design.result.md"}
    ],
    "signature": "hmac_sha256(round_id + body, shared_secret)"
  }
}
```

### 3.2 握手与校验

1. Muse 侧先发一次 `agenthub_handshake` 事件（payload 带 its endpoint 描述），网关回应确认参数；
2. 每次通知带 HMAC-SHA256 签名（secret 仅存双方环境变量，**不落盘、不进 git**）；
3. Muse 侧校验签名失败 → 丢弃并记审计日志（见 06）。

### 3.3 失败重试

- 通知失败（超时/5xx）：指数退避重试 3 次（30s/2m/10m）；
- 仍失败：降级写 `results/INDEX.md`（方案 B 通道永远兜底）——**两方案不是二选一，A 是 B 的叠加**。

## 4. 实施优先级

| 步骤 | 内容 | 版本 |
|---|---|---|
| 先做 | 2.1 索引 + 2.2 commit message + 2.3 结论头 | v0.2 |
| 后做 | 3 方案 A（等切换条件满足） | v0.3+ |

## 5. 验收对照

| HANDOFF 验收标准 | 满足方式 |
|---|---|
| 确认清单能直接拿去问 Muse | 已问、已答（本文件头部记录结论） |
| 两套方案都有明确触发流程 | B 三项增强（本轮落地）+ A 冻结设计（§3） |

## 6. 假设与待验证

- 【假设】Muse 有固定节奏 pull（哪怕每天一次）；若 Muse 完全无 pull 能力，则只能靠用户人肉转述，不属于系统内通道。
- 【假设】commit message 长度上限约 200 字符（GitHub 网页友好），超出截断。
