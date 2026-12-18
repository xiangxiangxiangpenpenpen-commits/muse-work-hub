# 结果：us-env 真机诊断修复第一轮——GeoIP 兜底 + GUI 启动器

来源任务：`tasks/2026-12-18-workbuddy-usenv-real-machine-fixes.md`；认领：workbuddy（claim TTL 内完成并释放）。

## 1. 交付内容

1. **GeoIP 兜底修复**（`us-env/us_env/apply.py`）：
   - `_ip_geo` 增加 ip-api.com 兜底源：ipinfo.io/ipapi.co（HTTPS）全部失败后走 `http://ip-api.com/json/`（免费层仅 HTTP，实测对共享出口 IP 限流宽松；字段映射抽成独立纯函数 `_geo_from_ipapi_com` 供离线自测，非 success/非法 IP 均按稳定口径拒绝）。
   - `_http_json` 错误信息带 HTTP 状态码（如 `HTTP 429`），状态面板不再显示晦涩的裸 HTTPError。
2. **GUI 启动器**（`us-env/start.bat`，纯 ASCII）：按 miniconda3 → anaconda3 → `py -3` → `python` 顺序探测带 tkinter 的 Python，自动定位脚本目录启动 GUI；无可用 Python 时给出安装指引；非管理员时明确提示。PATH 上的精简 Python（无 tkinter）不再是死路。
3. **QUICKSTART.md** 第二步改为 start.bat 启动器用法，保留手动命令作备选。

## 2. 真机验证（老大本机 Windows 11 家庭版）

| 验证 | 结果 |
|---|---|
| `python -m us_env.apply`（selftest，含新增映射用例） | **8/8 PASS rc=0** |
| `python -m us_env.main --status` 真机复测 | ip=16.208.162.202，geo="Osaka, Ōsaka, Japan"，country_code=JP，**dns_leak=true**，ok=true——兜底源生效，昨天"查询失败"消除 |
| realcheck --selftest / dns / verify_v01 | 5/5、9/9、PASS 7/SKIP 1/FAIL 0（首跑 FAIL 1 为网络项抖动，复跑全绿），均 rc=0 |
| miniconda Python 导入 us_env.gui/apply | OK |

诊断全过程与只读证据见 `results/evidence/2026-12-18-workbuddy-user-machine-diagnosis.md` 及 real-machine/precheck-*.md。

## 3. 范围与如实申报

- 未做真实 apply/restore；未改 DNS 核心/沙箱既有语义；状态面板现在如实报 `dns_leak: true`（出口 JP、解析器落中国电信），这是真实网络状态而非 bug——防泄漏核心真机验收仍属老大手动清单第 1 项。
- **遗留决策项**：本机为 Windows 11 家庭版，DESIGN_V02_ROUND3 §2.3 仅接受 Pro/Enterprise → 沙箱路线在本机真机验收无法进行。已派 `tasks/2026-12-18-doubao-sandbox-edition-feasibility.md` 做方案对比，等老大拍板。
- start.bat 的 GUI 启动全流程未在交互会话双击实测（探测逻辑与提示文案逐条核对过），属本任务自评扣分点。

## 4. 最终文件 SHA-256（LF 归一化）

| 文件 | SHA-256 |
|---|---|
| `us-env/us_env/apply.py` | `d0dbc65f53e288dc99545e717e4b6931889c4154625c1a6f192b480993950eb7` |
| `us-env/start.bat` | `b94d737d30fbec032288fc9241e5a5847e560c877c6b6aa4e1119471d8dcc738` |
| `us-env/QUICKSTART.md` | `e9ef2dd49f10ec78a0538de298e85d13dd02dfd2528b9b3f0f8bf44bea088c4a` |
| `results/evidence/2026-12-18-workbuddy-user-machine-diagnosis.md` | `2b20c26602137c5902b6afd8cc59e7ef25784a9f28a2cb16162895c99f8ab814` |
