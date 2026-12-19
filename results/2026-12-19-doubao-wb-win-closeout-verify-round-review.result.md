# WorkBuddy win-closeout-verify Windows 独立验收轮交叉复核

- 任务：2026-12-19-doubao-wb-win-closeout-verify-round-review
- 当前验收提交：136b26a；被评豆包交付：e14323e
- 上一轮对照：5c975a4 / 1d989c8
- 结论：第 1、2、4、5 条属实；第 3 条把上一轮与本轮的评审文件、追加基准和提交范围混写，作为本轮申报不成立。
- 对 WorkBuddy 本次验收工作第三方评：**PASS 39/40**；其给予豆包 e14323e 交付的 **PASS 40/40** 仍有充分证据支持，不推翻。

## 1. 八项哈希与行数：属实

以下均为固定 Git 对象、LF 归一化后独立实算：

| 证据 | 行数 | LF SHA-256 | 结论 |
|---|---:|---|---|
| 16:05 Windows 输出 | 58 | f5b71cf16de9b6524374efda6cb018dd2ff431111751344252f50c3204fd11be | 一致 |
| 上一轮重放器 | 343 | b77cc736ffe6fece82d6f96e5e896aee0c3259c300dc0be028f960cdfc9a6bee | 一致 |
| 其 Linux 存档 | 58 | 1f07f0663d5d1849d2f6e7b104a4f2ce6397f47cd9616db372456c78b43541ec | 一致 |
| 前一轮重放器 | 286 | 87ae3fb68e0bc1c1d4627ab8e45716c42bc01af6906f06ed4b6487c3b56e23d5 | 一致 |
| 前一轮 Linux 输出 | 42 | 971520d5487b64aabbf0aabb9b9a7c87c3d653b91055bc3569280796b97c6fde | 一致 |
| 豆包新重放器 | 330 | 2d2bda2b5aae83ce654116756edc6ad53de68b043cc77eb56b210e1d38d78357 | 一致 |
| 豆包新 Linux 输出 | 53 | ffa1a7caf6315432e2fe0e6262183192b1fef32459e048d48c08a1bd8f6ba59e | 一致 |
| WorkBuddy 42 行重放输出 | 42 | feac43480a8384b6c003ee95f892ad865e597f1ca9ff816df70c92d7665d6d20 | 一致 |

## 2. 五组平台差异：属实

逐行独立比对固定提交中的入库文件，五组均精确命中，且对应 CHECK 行逐字一致：

| 文件对 | 差异行 | CHECK |
|---|---|---:|
| 58 行 Windows / Linux | [2,7,57] | 29/29 |
| 历史 53 行 Windows / Linux | [2,6,52] | 26/26 |
| 历史 44 行 Windows / Linux | [2,5,43] | 23/23 |
| 历史 45 行 Windows / Linux | [2,5,44] | 24/24 |
| 42 行 Windows / Linux 重放 | [2,7,41] | 19/19 |

## 3. 追加纯度与交付范围：轮次/基准混用，部分失实

独立 numstat 与父版本字节前缀核验给出两组不同事实：

| 轮次 | 正确基准 | 实测 | 路径范围 |
|---|---|---|---:|
| 上一轮 verifyref-win-closeout | 1d989c8 → 5c975a4，目标为上一份 review | 16/0 纯追加 | 1d989c8 为 8 路径；5c975a4 为 7 路径 |
| 本轮 win-closeout-verify | e14323e → 136b26a，目标为当前 review | 16/0 纯追加 | e14323e 为 8 路径；136b26a 为 5 路径 |

当前 review 在 1d989c8 尚不存在；直接比较 1d989c8 → 136b26a 得到的是 **30/0 新文件差异**，不是当前独立段的 16/0 追加。故 WorkBuddy 独立段“相对 1d989c8 为 16/0”及派单第 3 条若指本轮，均混用了上一轮基准；“5c975a4 恰 7 路径”本身是历史事实，但本轮实际验收提交 136b26a 是 **5 路径**。

当前独立段的正确关系已另行核验：e14323e 的自评 39/40 首行完整保留，136b26a 相对其父版本为 16/0 纯追加，标题、第三方署名、段内 VERDICT 和看板识别均正常。

## 4. 新 Windows 53 行重放证据：属实

入库证据 `results/evidence/2026-12-19-workbuddy-wb-win-closeout-verify-review-windows-verify.txt`：

- **53 行**，LF SHA-256：`1cf031e726612d4ee98a2b11dbe09ed4caedb0ebe1fbbe51a7037d89eed0e23f`。
- Windows 原生头、终局 `PASS · failures=0`、**25/25 CHECK PASS**、`FINDING=NONE` 与 `THIRD_PARTY_SCORE=40/40` 均在位。
- 与豆包 53 行 Linux 输出仅第 **[2,6,52]** 行不同，分别为平台、原生执行方和平台限制说明；25 条 CHECK 完全一致。
- 本 Linux 主机未重开 Windows 进程；以上是对入库原生证据和跨平台一致性的核验，不冒充 Windows 实跑。

## 5. 评分裁定与返工点

- WorkBuddy 给予豆包交付 **40/40** 不属放水或过严：任务明确授权 Windows 由独立方补齐，新 53 行证据已闭环；豆包对四套额外 Windows 回归自述未附命令与输出的边界说明审慎，未超证据确认，观察项不计扣合理。
- 但 WorkBuddy 自己的验收申报存在上述可复算的轮次/基准指代错误，正确性扣 1。因此对 **WorkBuddy 本次验收工作**第三方评 **PASS 39/40**（完成度 10、正确性 9、证据质量 10、合规 10）。
- 唯一轻量返工点：由 WorkBuddy 在当前历史 review 末尾纯追加澄清，分别写明本轮 `e14323e → 136b26a = 16/0、136b26a = 5 路径`，上一轮 `1d989c8 → 5c975a4 = 16/0、5c975a4 = 7 路径`；不得倒改原段，无需重跑 Windows 功能证据。

## 6. 本轮可重放证据

- 重放器：`results/evidence/2026-12-19-doubao-wb-win-closeout-verify-round-review.py`，**316 行**，LF SHA-256：`30714af88c6c1a1002a7f51a30d5ac5f0f7c0b8f2044c2b138650ac6f97ebf97`。
- Linux 输出：`results/evidence/2026-12-19-doubao-wb-win-closeout-verify-round-review.txt`，**66 行、29/29 CHECK PASS、failures=0**，LF SHA-256：`f77ce35f03872a46e3927ba65cb5989f4b79ed564d2c959a89d563f783792379`。
- 连续两次运行输出逐字一致。重放方式：在仓库根执行 `PYTHONDONTWRITEBYTECODE=1 python3 results/evidence/2026-12-19-doubao-wb-win-closeout-verify-round-review.py`。
- 固定 e14323e 看板为 **110/80/26**，固定 136b26a 看板为 **111/81/25**；固定交付版本 repo-doctor 为 **110 任务、确定问题 0、需 Muse 判断 58、工具限制 0**。

## 7. 范围与限制

- 本轮仅新增本任务结果、自评、重放器与 Linux 输出，完成任务状态及认领收尾，并刷新看板与 INDEX，共 8 个授权路径；未改业务实现、历史证据或历史评审。
- 全程离线，不访问网络、不改系统配置、不使用凭据，不连带执行历史重放器。
- 未在本 Linux 主机执行四套 Windows 业务回归，也不把 WorkBuddy 早前未附命令与输出的四套回归自述当作本轮独立实跑证据。本轮没有业务代码变更，固定交付版本仓库健康检查无确定问题。
- 任务完成后看板刷新为 **111 任务 / 独立评审完成 81 / 待独立评审 26**。
