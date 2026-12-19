#!/usr/bin/env python3
"""Offline structural and source-fact checks for the v0.4 home-isolation design."""
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "us-env/DESIGN_V04_HOME_ISOLATION.md"
APPLY = ROOT / "us-env/us_env/apply.py"
NODES = ROOT / "us-env/us_env/nodes.py"
V01 = ROOT / "us-env/DESIGN_V01.md"


def main() -> int:
    failures = []

    def check(name, condition):
        passed = bool(condition)
        print(f"CHECK {name} {'PASS' if passed else 'FAIL'}")
        if not passed:
            failures.append(name)

    text = DOC.read_text(encoding="utf-8")
    apply_text = APPLY.read_text(encoding="utf-8")
    nodes_text = NODES.read_text(encoding="utf-8")
    print("HOME_ISOLATION_DESIGN_CHECK · offline design and source facts")
    print("NETWORK=NOT_USED · SYSTEM_CHANGES=NONE · WINDOWS_VALIDATION=NOT_RUN")
    check("new v0.4 design exists and identifies design-only status", DOC.is_file() and "不是功能已经实施或真机验收通过的声明" in text)
    check("primary route is B plus narrowed D", "主路线：B（Sandboxie-Plus）+ D" in text)
    check("D alone is rejected for lack of application isolation", "D 单独使用" in text and "没有新增应用隔离边界" in text)
    check("C is rejected for current lightweight one-click goal", "C 虚拟机" in text and "难以在当前目标下同时做到轻量与日常一键" in text)
    check("professional edition upgrade is excluded without reopening decision", "用户已明确排除" in text and "不再将其作为备选或隐式依赖" in text)
    check("one-click runtime has no manual selection beyond UAC", "无需手动选择节点、配置文件、沙箱、浏览器档案、DNS、时区或恢复项目" in text)
    check("one-time driver deployment is separated from daily one-click", "一次性部署不属于日常“一键隔离”动作" in text)
    check("single-exit limitation is explicit", "不宣称沙箱拥有与宿主日常浏览器完全独立的并行双出口" in text)
    check("Sandboxie application-level boundary is explicit", "应用级隔离与虚拟化" in text and "不是完整虚拟机或绝对系统级安全边界" in text)

    flow_tokens = ["优选", "开启Clash TUN", "配置DoH", "53阻断", "启用Kill Switch", "清理DNS缓存", "真实出口", "时区", "专用空沙箱", "独立浏览器档案", "全项校验"]
    check("mermaid one-click flow contains every required stage", all(token in text for token in flow_tokens))
    ordered = ["switch_node", "set_tun", "set_dns（TUN DNS + dns_core.apply）", "enable_kill_switch", "flush_dns_cache（严格、可报错）", "live_geo", "set_region(real_exit_timezone)", "verify_core_network", "sandbox_start", "browser_profile_apply_and_sandboxed_launch", "verify_full"]
    gap1_section = text[text.index("核心 apply 定稿为："):text.index("具体要求：", text.index("核心 apply 定稿为："))]
    positions = [gap1_section.find(token) for token in ordered]
    check("GAP-1 target order is exact and kill switch precedes real region", all(pos >= 0 for pos in positions) and positions == sorted(positions))
    check("early node-name set_region is explicitly rejected", "当前 `_apply_with_backend()` 中 `set_dns → set_region(node) → enable_kill_switch` 的顺序**不正确**" in text)
    check("GeoIP fallback exception is not accepted as success", "except Exception: pass" in text and "不得回退到 `node.timezone` 后判 PASS" in text)
    check("browser profile is brought into the outer transaction", "独立浏览器档案从 GUI 的“事后提示”纳入 v0.4 统一外层事务" in text)
    check("old checklist expectations are flagged for implementation-time update", "REAL_MACHINE_CHECKLIST.md" in text and "避免旧断言拒绝正确顺序" in text)

    rollback = ["dns_core.restore", "disable_kill_switch", "restore_region", "restore_clash_file / runtime DNS / TUN / selected node", "flush_dns_cache", "全项回读", "clear_state"]
    rollback_pos = [text.find(token, text.find("### 4.1")) for token in rollback]
    check("GAP-2 flush follows network restoration and precedes state clearing", all(pos >= 0 for pos in rollback_pos) and rollback_pos == sorted(rollback_pos))
    check("rollback flush failure is recorded and remaining actions continue", "rollback_errors" in text and "finally" in text and "不能提前 return" in text)
    check("outer rollback closes guest before profile and network restoration", text.find("关闭本事务浏览器及沙箱进程") < text.find("browser_profile.restore") < text.find("restore_time（若存在后续独立同步快照）"))
    check("process ownership requires PID StartTime image and sandbox identity", all(token in text for token in ("PID、StartTime、映像路径和沙箱 ID", "不得按窗口标题")))

    check("residential IP cannot be manufactured by isolation", "隔离层不能把机房 IP 变成住宅 IP" in text)
    check("95/70/30 are described only as pre-connect name heuristics", "95 / 70 / 30 仅是连接前名称启发式排序" in text)
    check("residential unknown is neither confirmed nor faked as network failure", "住宅属性未知 / 未确认" in text and "住宅属性未知本身不伪装成网络失败" in text)
    check("nodes come only from the user's local VPN software", "全部来自用户本地 Clash / Mihomo / Hiddify 等 VPN 软件" in text)

    required_boundaries = ["不修改 GPS", "不做浏览器指纹", "不保证任何平台“检测不出来”", "需要管理员权限", "节点来自用户本地 VPN 软件"]
    check("all mandated honesty boundaries have a dedicated section", all(token in text for token in required_boundaries))
    check("current host can share the session exit and no parallel dual exit is promised", "其它宿主应用可能共享当前美国出口" in text)
    check("rollback cannot undo external effects or securely erase disk", "不能撤销外部账号、网络或业务副作用" in text and "不等于对磁盘做安全擦除" in text)

    for module in ("nodes.py", "health.py", "apply.py", "dns.py", "time_sync.py", "browser_profile.py", "tray.py", "diagnostics.py"):
        check(f"module integration is specified: {module}", f"`{module}`" in text)
    check("new adapter and coordinator modules are named", "us_env/sandboxie_backend.py" in text and "us_env/home_isolation.py" in text)
    check("DESIGN_V01 public signatures are preserved", "DESIGN_V01.md` §3.1 公共接口" in text and "apply(node)" in text and "restore()" in text and "status()" in text)
    check("real Windows acceptance is mandatory before enabling the GUI", "只有上述必需项全部有真实证据后，GUI 才从“设计/预检”切换为正式可用入口" in text)

    current_steps = re.search(r'steps = \[\("switch_node".*?\]\n', apply_text, re.S)
    check("source fact: current apply still has early node region before kill switch", bool(current_steps) and current_steps.group(0).find('("set_region"') < current_steps.group(0).find('("enable_kill_switch"'))
    failure_block = apply_text[apply_text.index("    except Exception as exc:", apply_text.index("def _apply_with_backend")):apply_text.index("def _is_windows_admin")]
    check("source fact: current core failure rollback lacks flush_dns_cache", "dns_core.restore()" in failure_block and "backend.restore(snapshot)" in failure_block and "flush_dns_cache" not in failure_block)
    check("source fact: manual restore has a later flush to mirror in failure path", "errors.extend(backend.restore(snapshot))\n    if hasattr(backend, \"flush_dns_cache\"):\n        backend.flush_dns_cache()" in apply_text)
    check("source fact: purity scores are 95/70/30", all(token in nodes_text for token in ("return 95", "return 30", "return 70")))
    check("interface source contains the unchanged public apply/restore/status contract", all(token in V01.read_text(encoding="utf-8") for token in ("def apply(node) -> ApplyReport", "def restore() -> RestoreReport", "def status() -> Status")))
    tracked = subprocess.run(["git", "diff", "--name-only", "--", "us-env"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
    check("no existing product code or historical design file was edited", tracked == [])

    print(f"HOME_ISOLATION_DESIGN_CHECK {'PASS' if not failures else 'FAIL'} · failures={len(failures)}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
