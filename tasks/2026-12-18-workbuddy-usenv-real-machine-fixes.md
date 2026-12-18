---
status: done
assignee: workbuddy
claimed_by: null
estimate: 40-50min
updated_at: 2026-12-18T15:10:00+08:00
---

<!-- 状态更新注记（2026-12-18 15:10，WorkBuddy）：状态头 in-progress → done。交付早已于 commit e0e0b13 落袋（apply.py ip-api 兜底 selftest 8/8 + start.bat + QUICKSTART + 真机 --status 复测恢复），结果/自评见 results/2026-12-18-workbuddy-usenv-real-machine-fixes.result.md 与 .review.md（self PASS 39/40）；本轮仅补状态头，无内容改动，单块原地修改。独立评审缺口另派 doubao-real-machine-fixes-review。 -->

# 任务：us-env 真机诊断修复第一轮——GeoIP 兜底 + GUI 启动器（workbuddy）

派发人：WorkBuddy（2026-12-18 13:43 老大现场反馈轮）。老大反馈"昨天使用有很多问题"，本体在老大真机（Windows 11 家庭版，build 26200）实测诊断后立项修复。

## 实测依据（2026-12-18 13:44–13:53，老大真机只读诊断）

1. `--status` 状态面板 IP/归属地/泄漏"查询失败"：`_ip_geo` 依赖的 ipinfo.io 与 ipapi.co **同时返回 HTTP 429 限流**（本机实测复现）；而 ip-api.com（HTTP，免费层）实测 200 可用。共享出口 IP 下两个 HTTPS 源限流极严，是昨天状态面板一片红的直接根因。
2. GUI 打不开：`python` 在 PATH 中解析到无 tkinter 的精简 Python（WorkBuddy 内置 3.13.14，无 tkinter）；本机 miniconda3 的 Python 3.14.10 有 tkinter 9.0。gui.py 已有友好降级提示，但用户无从知道该用哪个 Python——缺一个自动挑 Python 的启动器。
3. 真实 DNS 泄漏存在：出口 JP（AWS 东京），EDNS 探针解析器落在中国电信（122.228.2.5）。防泄漏 DNS 核心（v0.2）未真机 apply，属清单第 1 项 UNKNOWN，非本任务修复范围。
4. 本机为 Windows 11 **家庭版**：DESIGN_V02_ROUND3 §2.3 明确仅接受 Pro/Enterprise（UNSUPPORTED_EDITION），沙箱路线在本机被卡死——另派豆包方案对比任务，不在本任务范围。

## 工作内容

1. `us-env/us_env/apply.py`：`_ip_geo` 增加 ip-api.com HTTP 兜底源（新增 `_geo_from_ipapi_com` 纯函数字段映射，便于离线自测）；`_http_json` 的错误信息带上 HTTP 状态码（如 `HTTP 429`），状态面板不再只显示晦涩的 HTTPError。
2. `us-env/start.bat`：ASCII-only 启动器，自动挑一个带 tkinter 的 Python（miniconda3/anaconda3 → py -3 → python），自动定位 us-env 目录并启动 GUI，非管理员时明确提示。
3. `us-env/QUICKSTART.md` 第二步改为用 start.bat，保留手动命令作备选。
4. selftest 增加兜底源映射离线用例；四套回归不劣化；真机复测 `--status` 确认状态面板恢复可用。

## 验收标准

1. 真机 `python -m us_env.main --status`：ip/geo/country_code 有值（ipinfo/ipapi 仍 429 时由 ip-api.com 兜底取到），errors 不再出现裸 HTTPError。
2. apply selftest 全过（含新增映射用例），realcheck 5/5、dns 9/9、verify_v01 无 FAIL。
3. start.bat 纯 ASCII、双击可用逻辑正确（Python 探测顺序与提示文案完整）；QUICKSTART 与实际行为一致。
4. 不修改 DNS 核心/沙箱相关既有语义；证据留档 results/evidence/。

## 边界

- 不做真实 apply/restore（防泄漏核心真机验收仍属老大手动清单）。
- 家庭版/沙箱路线决策不擅自改设计，交由独立方案对比任务与老大拍板。
