# 任务结果：apply 核心 GAP-1/2 顺序与回滚修复

来源任务：`tasks/2026-12-20-doubao-apply-gap1-gap2.md`
执行：doubao（依据授权书自主规划）
时间：2026-12-20 02:33 +08:00
认领提交：`75a332b`

## 1. 已实施

### GAP-1：防泄漏先于地区设置

`us-env/us_env/apply.py` 的成功路径现严格为：

`snapshot → switch_node → set_tun → set_dns → enable_kill_switch → flush_dns_cache → live_geo → set_region → verify`

- 删除防泄漏前按 `node.timezone` 设置地区的旧主路径；真实路径只在 Kill Switch、DoH/53 阻断和严格 DNS 缓存清理完成后查询 GeoIP。
- 真实出口必须明确为 `US`，且必须取得可映射的真实 `timezone`。GeoIP 异常、非美国、时区缺失或不可映射都进入回滚，不再 `except Exception: pass`，也不回退节点名称时区凑通过。
- `WindowsBackend.set_region()` 缺少 `target_tz` 时直接拒绝；`WindowsBackend.verify()` 同样不再回退 `node.timezone`。
- dry-run 用明确标注的合成 `live_geo` fixture 走同一九步编排，不访问真实 GeoIP，不冒充真实出口。
- `apply(node) / restore() / status()` 公共签名及既有报告字段保持不变；`steps` 按任务要求更新为九步。

### GAP-2：严格撤销、回读与最终清缓存

- 自动回滚保持 `dns_core.restore()` 优先，再执行 v0.1 的 Kill Switch、地区、Clash/DNS/TUN/节点恢复；前项失败不再阻断后续安全撤销，最后始终再次尝试 `flush_dns_cache`。
- 手动 `restore()` 与自动回滚统一错误口径：独立时区、DNS 核心、v0.1 或最终清缓存任一失败均汇总报错并保留恢复点；全部成功后才 `clear_state()`。`clear_state()` 自身失败也不再静默。
- `Clear-DnsClientCache` 改为 `-ErrorAction Stop`，真实清缓存异常向上传递。
- Kill Switch 删除后重新枚举目标组；查询使用 `ErrorAction Stop`，残留或查询失败均不成功。
- 地区恢复后在同一 PowerShell 脚本回读时区、文化和 GeoID，不一致即抛错。
- Clash 运行时恢复必须可回读；节点、DNS、TUN/dns-hijack 与快照不一致时尝试恢复并再次读取，API 不可用或仍不一致均返回错误/UNKNOWN，不因文件已恢复就宣称运行时成功。
- dry-run restore 记录撤销事件并恢复完整原值，便于逐例验证顺序。

### 同步文档

- `us-env/PROJECT_DOCS.md`：九步职责、真实美国 GeoIP 门禁、严格最终清缓存及恢复点保留口径已同步。
- `us-env/REAL_MACHINE_CHECKLIST.md`：真机成功步骤、共同恢复顺序、失败注入点和清缓存/UNKNOWN 判据已同步。
- 未改 `DESIGN_V01`—`V04`、`REQUIREMENTS_V01.md`、`QUICKSTART.md`、Sandboxie 适配器或 `agent-hub/`。其中未授权文件仍有历史“七步”文字，若需作为现行说明，应另开文档对齐任务。

## 2. 离线测试证据

### 新增故障矩阵

`results/evidence/2026-12-20-doubao-apply-gap1-gap2-test.py`：**87/87 PASS，failures=0**。

覆盖：

- 九步精确顺序及每个主步骤失败；
- 第一次清缓存失败、回滚再次清理成功，以及持续清缓存失败保留恢复点；
- DNS 核心恢复失败、v0.1 恢复与清缓存双失败、`clear_state` 失败；
- 真实控制流假后端的美国成功、非美国、时区缺失/不可映射、GeoIP 异常；
- 手动 restore 清缓存/核心失败、后续撤销不跳过及重试闭环；
- Windows 假 `_ps` 的严格清缓存、拒绝节点名兜底、Kill Switch 回读、撤销独立性与 verify 无真实时区失败；
- Clash 回读允许核心新增默认字段，但快照中的原始键值必须一致。

### 既有回归

重放 `results/evidence/2026-12-18-doubao-autotz-guard-regression.py`：**7/7 组 PASS，0 FAIL**：

- 后台时区门禁 4/4；GUI 6/6；GUI v0.3 接线 9/9；
- apply 9/9；DNS 9/9；time_sync 11/11；
- `us-env/tools/verify_v01.py`：PASS 8 / SKIP 0 / FAIL 0。

另以 AST 解析检查当前 `apply.py`，`git diff --check` 通过。

### 复跑方式

在仓库根目录：

1. `python3 results/evidence/2026-12-20-doubao-apply-gap1-gap2-test.py`
2. `python3 results/evidence/2026-12-18-doubao-autotz-guard-regression.py`

## 3. 文件哈希（LF 归一化 SHA-256）

| 文件 | 行数 | SHA-256 |
|---|---:|---|
| `us-env/us_env/apply.py` | 1386 | `45d0298020578c11b7af12ca9e3ac5b6ec2f927b124547c941b57f38e01913c6` |
| `us-env/PROJECT_DOCS.md` | 136 | `64318741d09930de59ae0e43a38c104ed1a9b84aadd4af08724823d37ffcffe1` |
| `us-env/REAL_MACHINE_CHECKLIST.md` | 127 | `e0b7e01343ad7cf747c7318e1f2ab70a30fac3479b0042631bfed0e27b0bc771` |
| `results/evidence/2026-12-20-doubao-apply-gap1-gap2-test.py` | 336 | `5ad4908d9d9aa051fe11d581ff75e910b043d7012fdb8ca623816dacd6336683` |
| `results/evidence/2026-12-20-doubao-apply-gap1-gap2-test.txt` | 89 | `68d3a4adb87c00ea43b860e214ce921a4dc5ca22c0e0d6df68d2800d678bbac7` |
| `results/evidence/2026-12-20-doubao-apply-gap1-gap2-regressions.txt` | 102 | `6ab2459fe90f508ddd6dfea5c2bb50937a27cb4806cfffac292b1629e3c1fb79` |

## 4. 边界与未完成项

- 所有测试均在 Linux 以内存 DryRun、RealPathFixture、假 PowerShell/Clash 回读完成；未访问真实 GeoIP，未切换节点，未修改 DNS、防火墙、地区、浏览器或 Windows。
- 本轮证明核心控制流和故障语义，不等于 Windows 11 家庭版真机验收通过。实际 PowerShell 回读、Clash 运行时、GeoIP、DNS 与防火墙仍须按 `REAL_MACHINE_CHECKLIST.md` 在可恢复测试机验收。
- Sandboxie 真实执行器、浏览器 Canary、独立档案统一回滚和 GUI 一键入口仍属后续任务；不能据本轮结果宣布整个隔离应用已完成或住宅 IP 已确认。
