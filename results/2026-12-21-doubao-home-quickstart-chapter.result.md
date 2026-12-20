# 家庭版 QUICKSTART 章节补齐结果

## 结论

已在 `us-env/QUICKSTART.md` 末尾追加 **「家庭版一键隔离（验收中，暂不可用）」**，原有正文逐字保持，新增 44 行。章节只提供用户可见性说明与人工验收入口，不开放功能、不执行安装或真实系统操作。

## 六点覆盖

1. **定位**：说明外层事务由 Sandboxie 来宾隔离、来宾出口五类校验、恢复点和一键恢复串联；与 v0.1 全局 TUN 为独立分区、互不替代。
2. **未交付原因**：对齐 `DESIGN_V04_HOME_ISOLATION.md` §11 第 4–5 步；真机矩阵和独立验收通过前不得摘除“未交付”。
3. **前置核对**：Sandboxie-Plus 版本、平台与签名按官方下载页核对；部署记录位置、严格字段和 `read_home_deployment_record()` 的 valid 门禁均有明确引用，无硬编 Sandboxie 版本号。
4. **真机验收**：指向 `REAL_MACHINE_CHECKLIST_HOME.md` 的 §0、12 项人工矩阵和 §13；限定老大本人在受控环境执行，任何智能体不得代跑真实 apply/restore。
5. **出口语义**：覆盖来宾出口 IP、DNS 代理、DoH 直连阻断、TCP/UDP 53 阻断、代理停止无直连及恢复后复测；失败关闭，UNKNOWN 不冒充 PASS。
6. **常见问题**：覆盖部署记录缺失/无效、`UNSUPPORTED_EDITION`、恢复点未清理或 UNKNOWN 三类 engage 阻断，分别指路清单 §1、§2、§9，不提供绕过方式。

文末保留应用级隔离、住宅属性未知及不承诺指纹、GPS、平台不可检测、并行双出口等边界。

## 实际验证

在仓库根目录执行：

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1 python3 results/evidence/2026-12-21-doubao-home-quickstart-chapter-verify.py
PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1 USENV_DRY_RUN=1 python3 results/evidence/2026-12-20-doubao-home-isolation-orchestration-regressions.py
```

结果：

- 文档专项 **22/22 PASS、failures=0**：原文件 append-only、六点顺序、设计步骤、记录门禁、清单编号、五类出口、三类 FAQ、路径存在、禁用承诺、无硬编版本、无真实命令及保护文件未改均通过。
- 十组既有离线回归 **10/10 PASS、FAIL 0**；其中包括 Sandboxie 合成 90/90、诊断 7/7、GUI 与部署记录接线等既有断言。
- 显式引用路径均实测存在：`DESIGN_V04_HOME_ISOLATION.md`、`REAL_MACHINE_CHECKLIST_HOME.md`、`sample-config/HOME_DEPLOYMENT_RECORD.md`、`sample-config/home_deployment_record.sample.json`、`us_env/diagnostics.py`。
- 全文未出现“已交付”“已可用”“立即可用”“正式可用”；新章保留“验收中，暂不可用”和“未交付”。
- 核心 `apply.py`、`gui.py`、`home_isolation.py`、`sandboxie_backend.py`、`diagnostics.py`、真机清单、DESIGN 与 `agent-hub/` 相对基线 `ed0f4e1` 均未改。

证据：

- `results/evidence/2026-12-21-doubao-home-quickstart-chapter-verify.py`
- `results/evidence/2026-12-21-doubao-home-quickstart-chapter-verify.txt`
- `results/evidence/2026-12-21-doubao-home-quickstart-chapter-regressions.txt`

## LF SHA-256（先实算后申报）

| 文件 | 行数 | LF SHA-256 |
| --- | ---: | --- |
| `us-env/QUICKSTART.md` | 124 | `8e26022a6e953ea7d9fe6378f40f3bed3f6288ea272c4960aa458aa236beca21` |
| `tasks/2026-12-21-doubao-home-quickstart-chapter.md` | 42 | `51f41f7b35ffaec8f1ea32d49c03579f396fcc3883dc7514a12135a753fe34a8` |
| `results/evidence/2026-12-21-doubao-home-quickstart-chapter-verify.py` | 110 | `a12ac0fafe5ba94c85f7c96d807965c8b33f4b03a1da336a81735a26a15b304e` |
| `results/evidence/2026-12-21-doubao-home-quickstart-chapter-verify.txt` | 24 | `9d20189491b612ca5c90235a59b7af3742fbaa100a94ffe21be5e71df37d6d17` |
| `results/evidence/2026-12-21-doubao-home-quickstart-chapter-regressions.txt` | 252 | `10b28fb2301a5284443b19bfae870deac96b7ceec17278fbf561617cb85568e6` |

LF 口径：字节先执行 CRLF→LF、CR→LF，其它字节不变后计算 SHA-256。

## 未验证边界与复核方式

- `WINDOWS_NATIVE_EXECUTED=False`：本次仅 Linux 文档/静态探针与既有离线回归。按任务授权，Windows 原生复跑由 WorkBuddy 补齐；复核方式为在 Windows 原生运行同一专项脚本和十组回归驱动，并独立复算上表 LF 哈希。
- 未执行任何真实网络、代理、DNS、Sandboxie、浏览器、注册表、防火墙、apply/restore 或系统修改；没有安装 Sandboxie、填写许可记录或申请 API key。
- 本交付只补齐用户文档，不是家庭版真机验收结果，不开放一键入口，不表示真实隔离、出口或恢复已经通过。真机仍由老大按清单人工执行，摘牌仍受 §13 与独立验收门禁约束。
