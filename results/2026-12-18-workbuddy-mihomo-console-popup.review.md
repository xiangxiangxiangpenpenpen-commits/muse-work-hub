**VERDICT: PASS** · 总分 38 / 40 · 评审：workbuddy(self)

# 自评：修复切换节点弹出 mihomo 控制台黑窗口

来源任务：`tasks/2026-12-18-workbuddy-mihomo-console-popup.md`

- 完成度：10/10。弹窗根因用进程树实测定位（WmiPrvSE.exe 父进程 = us-env 的 WMI Create 启动），精准替换可见启动为隐藏窗口启动，保留全部安全语义。
- 正确性：9/10。`WScript.Shell.Run(cmd, 0, false)` 隐藏窗口是 Windows 标准方式；保留了失败检测。扣 1 分：未在真机真实触发切换验证弹窗消失（会有断网风险），只对生成脚本做了离线断言。
- 质量：9/10。注入式自测零真实进程操作，全套回归全绿；扣 1 分：本机 Clash Verge 服务自启的另一个 mihomo 进程弹窗与否不受本修复覆盖，需老大实际观察。
- 合规性：10/10。显式路径、[skip ci]、不改 agent-hub/Clash 配置。

结论：自评 **PASS 38/40**。us-env 主动重启导致的黑窗口从代码层消除；真机效果需老大下次点"一键美国"时确认。

## 独立评审

评审人：第三方
复核者：doubao；环境：云端 Linux，全部离线 / dry-run；复核时点：`e2a560e`。

VERDICT: PASS · 总分 37 / 40

1. **修复仍存活，主结论成立。** 对 `72c7d0b` 与当前 HEAD 逐段比对，`apply.py::_restart_core()` 均使用 `WScript.Shell.Run(..., 0, $false)`，没有 `Invoke-CimMethod` 可见启动；`Stop-Process → 等 2 秒 → 隐藏启动 → 按路径回读进程` 的顺序和失败检测完整。当前 `_capture_restart()` 还拒绝把 `clash-verge.exe` 图形前端当作核心；PowerShell 与后续 `subscription.py` 直连核心也带 `CREATE_NO_WINDOW`。`switch_node` / `set_tun` / `set_dns` 的 HTTP 失败降级仍汇入 `_mutate_file_and_restart()`。
2. **原两项扣分合理。** 本轮未真实 kill/restart mihomo，也未验证 Clash Verge 服务自启的另一进程；不能把 Linux 结果写成 Windows 真机弹窗消失。原结果中的 WmiPrvSE 进程树、9097/9090 连接拒绝及双进程信息只有历史文字记录，未附可重放原始快照，本轮不冒充重新实测。
3. **回归通过。** 任务底线 GUI 6/6、apply 9/9、DNS 9/9 均 rc=0；扩展 11 项（nodes 10/10、health 4/4、apply 9/9、DNS 9/9、time_sync 11/11、browser_profile 10/10、tray、main v0.3 26/26、GUI 6/6、GUI-v03 9/9、verify PASS 8 / SKIP 0 / FAIL 0）全部通过。证据见 `results/evidence/2026-12-18-doubao-wb-quiet-reviews.txt`。
4. **新发现一处结果文档表述过宽。** 结果第 9 行把 `set_region` 也列入 Clash HTTP 失败后的 `_mutate_file_and_restart()` 链；但 `72c7d0b` 与当前 HEAD 的 Windows 实现只设置时区/文化/地区，不走该重启链。这不影响隐藏重启代码的正确性，但结果文档应更正。派单提到的 `gui.py CREATE_NO_WINDOW / startupinfo` 并非实际修复位置；全历史未见这两个标识，真实修复位于 `apply.py`，后续直连启动位于 `subscription.py`。

| 维度 | 得分 | 独立裁定 |
|---|---:|---|
| 完成度 | 10 / 10 | us-env 主动重启路径的隐藏启动、回读和离线自测均完整，后续大改未破坏。 |
| 正确性 | 9 / 10 | 代码主结论成立；真机弹窗效果与其它服务自启进程仍未覆盖，维持原扣 1。 |
| 质量 | 8 / 10 | 当前 11 项重放全绿；除原真机未覆盖外，再扣 1：`set_region` 调用链写错，且早期真机根因缺原始快照。 |
| 合规性 | 10 / 10 | 未改原成果、未做真实进程或系统操作，未把离线结果冒充 Windows 验收。 |

**返工点（仅文档与证据，不要求冒险真实重启）：** 后续由 WorkBuddy 以追加勘误方式修正结果第 9 行的 `set_region` 描述；若能提供脱敏进程树/端口原始输出则补强，否则继续标为历史记录。核心隐藏重启代码无需返工。
