from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
ENV = ROOT / "us-env"
BASE = "ed0f4e1"
DOC = ENV / "QUICKSTART.md"
TITLE = "## 家庭版一键隔离（验收中，暂不可用）"


def lf(path: Path) -> str:
    return path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n").decode("utf-8")


def base_text(rel: str) -> str:
    raw = subprocess.run(
        ["git", "-C", str(ROOT), "show", f"{BASE}:{rel}"],
        check=True, capture_output=True,
    ).stdout
    return raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n").decode("utf-8")


text = lf(DOC)
original = base_text("us-env/QUICKSTART.md")
checklist = lf(ENV / "REAL_MACHINE_CHECKLIST_HOME.md")
design = lf(ENV / "DESIGN_V04_HOME_ISOLATION.md")
diagnostics = lf(ENV / "us_env" / "diagnostics.py")
gui = lf(ENV / "us_env" / "gui.py")
chapter = text.split(TITLE, 1)[1] if TITLE in text else ""
results = []


def check(name: str, condition: bool) -> None:
    results.append((name, bool(condition)))
    print(f"QUICKSTART_VERIFY [{len(results):02d}] {name}={'PASS' if condition else 'FAIL'}")


check("ORIGINAL_APPEND_ONLY", text.startswith(original + "\n---\n\n" + TITLE))
check("SINGLE_REQUIRED_CHAPTER", text.count(TITLE) == 1)
positions = [chapter.find(f"### {i}.") for i in range(1, 7)]
check("SIX_SECTIONS_ORDERED", all(i >= 0 for i in positions) and positions == sorted(positions))
check("INDEPENDENT_FROM_V01_GLOBAL_TUN", all(s in chapter for s in (
    "外层事务", "Sandboxie 来宾隔离", "来宾出口五类校验", "恢复点", "一键恢复",
    "v0.1 全局 TUN", "独立分区、互不替代")))
check("UNDELIVERED_DESIGN_STEPS", all(s in chapter for s in (
    "DESIGN_V04_HOME_ISOLATION.md", "§11 第 4 步", "第 5 步", "未交付", "独立验收"))
    and "## 11. 实施顺序" in design and "4. 完成离线故障注入" in design
    and "5. 独立验收通过后开放一键入口" in design)
check("OFFICIAL_VERSION_SIGNATURE_CHECK", all(s in chapter for s in (
    "https://sandboxie-plus.com/downloads/", "核对当次稳定版本、平台与签名", "§12"))
    and "Sandboxie 官方下载页" in design)
check("DEPLOYMENT_RECORD_READ_ONLY_GATE", all(s in chapter for s in (
    "home_deployment_record.json", "sample-config/HOME_DEPLOYMENT_RECORD.md",
    "us_env/diagnostics.py", "read_home_deployment_record()", "valid", "不放行 engage"))
    and "def read_home_deployment_record()" in diagnostics
    and 'deployment["status"] == "valid"' in gui)
sections = {int(x) for x in re.findall(r"(?m)^## (\d+)\.", checklist)}
check("CHECKLIST_12_ITEMS_AND_0_13", set(range(1, 13)).issubset(sections)
    and 0 in sections and 13 in sections
    and all(s in chapter for s in ("§0 执行边界", "12 项人工矩阵", "§13 汇总签署与摘牌门禁")))
check("HUMAN_ONLY_REAL_MACHINE_BOUNDARY", all(s in chapter for s in (
    "老大本人", "受控测试机", "不得代跑真实 apply/restore", "不得自动安装 Sandboxie",
    "不得代替老大勾选 PASS", "dry-run、Linux、mock、合成探针和旧记录都不能替代真机结果")))
check("GUEST_EXIT_IP", "出口 IP" in chapter and "与宿主不同" in chapter and "宿主结果不能冒充来宾结果" in chapter)
check("GUEST_DNS_PROXY", "DNS 走代理" in chapter and "经本事务代理路径" in chapter)
check("DOH_DIRECT_BLOCKED", "DoH 直连阻断" in chapter)
check("TCP_UDP_53_BLOCKED", "53 直连阻断" in chapter and "TCP 与 UDP 53" in chapter)
check("PROXY_STOP_NO_DIRECT_AND_RECHECK", all(s in chapter for s in (
    "代理停止无直连回落", "直接连接或直接 DNS 回落", "恢复代理后还要重新执行活动态探针")))
check("FAIL_CLOSED_UNKNOWN_NOT_PASS", all(s in chapter for s in (
    "失败关闭", "UNKNOWN", "不冒充 PASS", "不能反推出口校验通过")))
check("FAQ_THREE_ENGAGE_BLOCKS", all(s in chapter for s in (
    "部署记录缺失或无效", "UNSUPPORTED_EDITION", "恢复点未清理", "真机清单 §2", "真机清单 §9")))
check("FORBIDDEN_AVAILABILITY_CLAIMS_ABSENT", not any(s in text for s in (
    "已交付", "已可用", "立即可用", "正式可用")))
check("NO_HARDCODED_SANDBOXIE_VERSION", re.search(
    r"Sandboxie(?:-Plus)?[^\n]{0,30}\bv?\d+\.\d+(?:\.\d+)?\b", chapter) is None)
check("NO_REAL_OPERATION_COMMANDS", not any(s in chapter for s in (
    "--apply", "--restore", "Start.exe", "SbieIni.exe", "Set-DnsClientServerAddress",
    "reg.exe ADD", "New-NetFirewallRule")))
references = [
    "DESIGN_V04_HOME_ISOLATION.md",
    "REAL_MACHINE_CHECKLIST_HOME.md",
    "sample-config/HOME_DEPLOYMENT_RECORD.md",
    "sample-config/home_deployment_record.sample.json",
    "us_env/diagnostics.py",
]
check("EXPLICIT_REFERENCE_PATHS_EXIST", all((ENV / rel).is_file() for rel in references))
check("CAPABILITY_BOUNDARIES_RETAINED", all(s in chapter for s in (
    "不是虚拟机或绝对安全边界", "住宅属性未知时必须写未知", "不承诺住宅 IP",
    "指纹不可关联", "GPS 修改", "平台不可检测", "并行双出口")))
protected = [
    "us-env/us_env/apply.py",
    "us-env/us_env/gui.py",
    "us-env/us_env/home_isolation.py",
    "us-env/us_env/sandboxie_backend.py",
    "us-env/us_env/diagnostics.py",
    "us-env/REAL_MACHINE_CHECKLIST_HOME.md",
    "us-env/DESIGN_V04_HOME_ISOLATION.md",
    "agent-hub",
]
diff = subprocess.run(["git", "-C", str(ROOT), "diff", "--quiet", BASE, "--", *protected])
check("PROTECTED_FILES_UNCHANGED", diff.returncode == 0)

passed = sum(ok for _, ok in results)
print(f"QUICKSTART_VERIFY_SUMMARY={passed}/{len(results)} PASS · failures={len(results)-passed}")
print("WINDOWS_NATIVE_EXECUTED=False（文档与静态探针；不冒充真机证据）")
sys.exit(0 if passed == len(results) else 1)
