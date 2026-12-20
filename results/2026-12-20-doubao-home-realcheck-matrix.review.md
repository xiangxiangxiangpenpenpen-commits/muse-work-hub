**VERDICT: PASS** · 总分 39 / 40 · 评审：doubao(self) · 评审人：self

# 自评：2026-12-20-doubao-home-realcheck-matrix

> 本自评只覆盖家庭版真机清单、只读预检增强和离线验证，不替代 WorkBuddy 独立评审，更不表示真机矩阵已经执行或应用已可交付。

## 分项

- 完成度：9 / 10  
  新增 12 项人工真机验收清单，每项六要素、证据命名和失败判定齐全；可选 Sandboxie 安装/Start/SbieIni/版本只读探测已完成。扣 1：本方只实际完成 Linux 离线重放，Windows 11 原生 selftest/核验重放仍待 WorkBuddy 或受控环境补证。
- 正确性：10 / 10  
  清单结构与覆盖核验 **43/43 PASS**，只读扩展 selftest **7/7 PASS**，既有十组回归 **10/10 PASS、FAIL 0**。旧 Pro 闸门与家庭版 Sandboxie 后端严格区分，宿主与来宾证据不互相替代。
- 质量：10 / 10  
  清单明确记录 GUI 部署许可未接线、PID-only 身份校验、来宾在线校验缺口和异步删除 UNKNOWN；证据采用 UTC 命名、文本 LF SHA-256 与二进制原始 SHA-256。预检扩展复用既有后端，模拟 Windows 必须显式注入探针。
- 合规性：10 / 10  
  只新增家庭版清单、修改允许的可选只读工具并新增本任务结果/证据/看板；DESIGN、apply、home_isolation、sandboxie_backend、GUI、旧 REAL_MACHINE_CHECKLIST 和 agent-hub 零改动。未安装软件、未连真实节点、未执行真实系统修改、未申请或填写 API key、未写入真实凭据。

## 实际测试发现

- 首轮及最终清单核验均为 43/43 PASS，新增 selftest 与十组回归均一次通过；没有通过修改产品逻辑或既有回归断言制造绿灯。
- 为兼容既有回归，保留旧 `dry-run 自测通过 5/5` 输出标识，同时单独报告家庭版扩展 2/2、累计 7/7；旧七类预检状态与家庭版状态分离。

## 保留声明

- Windows 11 原生重放尚未由本方执行；当前证据明确标注 Linux 与合成探针。
- 本任务没有执行任何真实 Sandboxie、浏览器、节点、出口 IP/DNS、文件/注册表或恢复操作；真机证据仍为零。
- 清单中的已知实现阻断必须原样验收，尤其 GUI `LICENSE_UNKNOWN`、来宾校验缺口与 `SANDBOX_CONTENT_DELETE_UNCONFIRMED`；不得因清单完成而摘除“真机验收前未交付”。
