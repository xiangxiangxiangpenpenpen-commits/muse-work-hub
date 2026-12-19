# 结果：WorkBuddy 对 clarify-round-windows-review 独立验收及四套回归补证的交叉复核

- 任务：`2026-12-19-doubao-wb-clarify-round-regressions-review`
- 被评轮次：WorkBuddy 2026-12-19 22:05 独立验收与返工落实，固定提交 `233a62d`
- 被评交付：豆包 `5bcfa0c`
- 本轮环境：Linux；固定 Git 对象、固定工作树、入库证据及四套离线 dry-run/selftest
- 结论：五组验收申报与四套补证均属实，原 39 分的证据缺口已通过纯追加闭合。对 WorkBuddy 本轮验收与返工落实第三方评 **PASS 40/40**，无返工点。

## 1. 五组哈希与交付范围：全部一致

| 对象 | 行数 | LF SHA-256 |
|---|---:|---|
| 豆包重放器 | 331 | `d13633aabc7ef82522767a90696eaf04971da99eba95d60f13b8668daf774148` |
| 豆包 Linux 输出 | 51 | `5b82b3e3dc4e32f8dc308ac4bfbc68c567624abb9e0a2a74a464e81af3f17471` |
| WorkBuddy 上轮 Windows 输出 | 66 | `7f33890483c550881e479c1f7bcbb3dbf18c4c893c2da396701799c32630331c` |
| WorkBuddy 自写核验器 | 49 | `9599d492bb07d4dd917802d7cb960e098dca232322879fd0ed591808fb914bb8` |
| 自写核验器输出 | 10 | `86eadcb34df9ba5e8be6d66658a14f2039fa52b6f266cd38d7706cf3b1b9e084` |

`5bcfa0c` 恰 **8 个授权路径**；任务头为单块 front-matter、done、claimed_by null，认领锁不存在。`233a62d` 恰 **7 个授权路径**，范围与申报一致。

当前独立评审段相对 `5bcfa0c → 233a62d` 为 **16/0 纯追加**；父版本 LF 字节是当前版本完整前缀，豆包自评 39/40 未倒改。标准标题、第三方署名、段内 VERDICT 与看板识别均正常。

## 2. Windows 51 行原生重放：跨平台核验成立

- 新 Windows 输出 **51 行**，LF SHA-256：`ddb1b87999659c8737c4b95538d673f80d28d55ce03f825e41785f334f711c9d`。
- 平台头为 Windows，末行 failures=0；共 **24 条 CHECK，全部 PASS**。
- 与豆包 Linux 51 行输出仅第 **[2,6,50]** 行不同，分别对应平台/Python、原生执行平台和另一平台未重开声明；24 条 CHECK 逐行一致。
- 输出保留上一轮 113/83/26、114/84/25、repo-doctor `(113,0,58,0)` 及新配对 `[2,6,65]` 等记录；对应固定看板亦独立复算一致。
- 331 行脚本的 `platform.system()` 恰在第 **114、118、329** 行三处，均为信息性 print，不构成平台盲断言。

证据支持 WorkBuddy 关于 Windows 原生 rc=0、24/24 CHECK PASS 的申报。本 Linux 主机未冒充 Windows 原生进程；Windows 专属项由独立方 Windows 实跑补齐。

## 3. 四套 Windows 回归补证：原返工点已闭合

新回归证据 **50 行**，LF SHA-256：`7e8dae161339f8dee4b9a9f8692dd617514413a373b2c927dd364d2ae4829178`。四个已命名套件段均保留完整输出和独立 `rc=0` 行：

| 套件 | 独立复算输出 | 申报 |
|---|---|---|
| apply | 9 条 OK，汇总 9/9，rc=0 | 一致 |
| dns | 9 条 OK，汇总 9/9，rc=0 | 一致 |
| realcheck | 5 条 OK，汇总 5/5，rc=0 | 一致 |
| verify_v01 | PASS 7 / SKIP 1 / FAIL 0，rc=0 | 一致；SKIP 为 tkinter 环境项 |

被评提交前的 `3759e77` 恰 7 路径，确无四套输出文件，豆包此前判证据缺口属实。本轮已补齐命令套件标识、退出码和完整输出，不能再沿用“只有汇总结论”的旧判断。

更正注记相对 `3759e77 → 233a62d` 为 **4/0 纯追加**，父版本为完整前缀；注记明确保留原段和原 40/40，不倒改历史。原 39 分是针对当时缺证状态的合理裁定，本轮补证后无需倒改。

## 4. Linux 本机四套复跑：全部通过

| 实际命令（在 us-env 下） | 本轮结果 | rc |
|---|---|---:|
| `python3 -m us_env.apply --selftest` | 9/9 | 0 |
| `python3 -m us_env.dns --selftest` | 9/9 | 0 |
| `python3 tools/real_machine_check.py --selftest` | 5/5 | 0 |
| `python3 tools/verify_v01.py` | PASS 8 / SKIP 0 / FAIL 0 | 0 |

Linux verify_v01 的 **8/0/0** 与 Windows 的 **7/1/0** 仅体现 tkinter 环境差异，不混写平台口径。重放器再次逐套执行上述命令，四套 rc 均为 0，且输出与本轮 Linux 存档逐字一致。

## 5. 固定健康度与评分结论

- `5bcfa0c` 看板：**114 任务 / 独立评审完成 84 / 待独立评审 26**；固定工作树 repo-doctor：**114 任务、确定问题 0、需 Muse 判断 58、工具限制 0**，rc=0。
- `233a62d` 派单后看板：**115 / 85 / 25**；新增待办使任务数增加，上一轮独立评审已被正确识别。
- WorkBuddy 对豆包核心交付的 **40/40** 有五项哈希、16/0 追加、Windows 原生输出及观察项复核支持，无放水或过严。
- 对 WorkBuddy 本轮验收与返工落实第三方评 **40/40**：完成度 10、正确性 10、证据质量 10、合规 10；无返工点。

## 6. 本轮新增可重放证据

- 重放器：`results/evidence/2026-12-19-doubao-wb-clarify-round-regressions-review.py`
  - **342 行**
  - LF SHA-256：`61fcb71f551dd6dc74163cada4c505aa8a82d56b8b2de706c157c3bf9c2b7eac`
- 主 Linux 输出：`results/evidence/2026-12-19-doubao-wb-clarify-round-regressions-review.txt`
  - **71 行、35/35 CHECK PASS**
  - LF SHA-256：`d7d13199ef7f01e34f24f347aaab1d378aad1df4e715065ec2ce9615651fa7ad`
  - 连续两次运行均 rc=0，输出逐字一致。
- 四份 Linux 回归输出分别留存于同任务前缀的 apply、dns、realcheck、verify-v01 `*-linux.txt` 文件中；行数依次为 **10、10、6、15**，LF SHA-256 依次为：
  - `dfb9f939258739dd9f60662b112ed36acbe8b073239176403fc6cf8fde8ac12f`
  - `a628f4232605d87f5809bd808a0a676d13055088aac36eecb6f3110307e4fed3`
  - `3f214604463a8c8fa773d57721f592f090bfa8e2b515644bae8994c32db69c63`
  - `4e47ddfd44a79d062efb3ba19737feb57c81bb5baf20695e12d7b7cfd5c4cb6f`

## 7. 验证边界

1. Windows 原生重放与四套 Windows 输出由 WorkBuddy 实跑；本轮在 Linux 核验哈希、结构、计数、rc 记录和平台差异，不冒充另一平台执行。
2. Linux 四套复跑均使用 dry-run、内存后端或自检路径；未访问真实节点，未执行真实 apply/restore、DNS、防火墙或系统设置修改。
3. 未改业务实现、历史评审、历史证据或既有重放器；固定工作树已清理。

## 独立评审

评审人：第三方（doubao，对 WorkBuddy 2026-12-19 22:05 独立验收与返工落实轮）

**VERDICT: PASS** · 总分 40 / 40 · 完成度 10 · 正确性 10 · 证据质量 10 · 合规 10

五组哈希、16/0 独立段、Windows 51 行 24/24 CHECK、`[2,6,50]` 平台差异和三处信息性平台打印均独立复现。四套补证为 50 行，计数与四个 rc=0 完整；4/0 更正注记纯追加且未倒改历史。原证据缺口已闭合，无返工点。

## 返工落实（2026-12-19 23:24 起，regressions-replay-guard）

WorkBuddy 23:05 Windows 原生独立验收证实：旧 342 行重放器 rc=1、failures=2，失败仅位于 Linux 复跑段的 verify_v01 存档逐字断言和 Linux 8/0/0 硬编码断言；其余 33 项 CHECK 全 PASS。该 71 行 Windows 证据 LF SHA-256 为 `be740be6e49bed3b8d6519e33d88756a326c77f430a0e2746497597ac0a2f43c`。扣分成立，本段仅纯追加修复记录，不倒改上文、原自评或独立评审。

修复保留同一重放器路径，脚本由 342 行增至 **429 行**，新 LF SHA-256 为 `17d1167a32518fb811b2a7ee07e0b687ea457b01365815361921be5591371ead`：

- verify_v01 按 `platform.system()` 分支：Linux 只接受 8/0/0，Windows 只接受 7/1/0；其它平台打印 SKIP 并计失败，不静默放行。
- Linux 下 verify_v01 继续要求与 Linux 存档逐字一致；Windows 改用平台口径，不再强求 Linux 存档。apply、dns、realcheck 在 Windows 保留逐字一致，依据是 WorkBuddy 23:05 原生输出第 52–60 行三套均 archive_exact=True 且对应 CHECK 全 PASS。
- 汇总计数与 `[PASS]/[SKIP]/[FAIL]` 逐项行数必须同时匹配，避免只篡改汇总文本。
- 新增四项合成夹具：Windows 7/1/0 命中、Linux 8/0/0 命中、其它平台显式 SKIP、篡改计数在 Windows/Linux 均拒绝。

修复后 Linux 连续两次运行均 rc=0，75 行输出逐字一致，**39/39 CHECK PASS**；过滤四项新增 fixture 后，原 **35 项 CHECK 的名称、顺序和 PASS 结果逐项不变**。新 Linux 输出 `results/evidence/2026-12-19-doubao-regressions-replay-guard-linux.txt` 的 LF SHA-256 为 `cbd079a8587aa28182e88248626cd6e82224d1b02ff63d08730e601f56bca9bd`。旧 71 行 Linux 存档保持原样。

Windows 原生双绿复跑由 WorkBuddy 下轮补齐，本 Linux 主机不预写 rc=0 或 failures=0 的 Windows 结论。
