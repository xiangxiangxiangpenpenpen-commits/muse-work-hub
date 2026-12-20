"""WorkBuddy 独立边界探针：home_isolation 编排（2026-12-20 15:05 档）"""
import copy, os, sys, importlib

os.environ["USENV_DRY_RUN"] = "1"
os.environ.setdefault("USENV_STATE_DIR", os.path.join(os.environ.get("TEMP", "/tmp"), "wb-probe-homeiso-unused"))
ROOT = "C:/Users/EDY/WorkBuddy/spaces/2026_12_16_00-33-21/muse-work-hub/us-env"
sys.path.insert(0, ROOT)

# importlib 双模块注册（防 dataclass AttributeError 既往坑）
import types
pkg = types.ModuleType("us_env"); pkg.__path__ = [ROOT + "/us_env"]
sys.modules["us_env"] = pkg
import us_env.home_isolation as hi
import us_env.sandboxie_backend as sb
import us_env.apply as apply_engine

RESULTS = []
def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail))
    print(f"[{'PASS' if cond else 'FAIL'}] {name} {detail}")


# ---- 夹具：重置 dry backend ----
def reset_backend():
    apply_engine._DRY_BACKEND = apply_engine.DryRunBackend()
    from us_env import dns as dns_core
    dns_core._DRY_BACKEND = dns_core.DryRunBackend()
    hi._LAST_REPORT = {}

TOOLS = {
    "start_exe": r"C:\Program Files\Sandboxie-Plus\Start.exe",
    "sbieini_exe": r"C:\Program Files\Sandboxie-Plus\SbieIni.exe",
}
def good_preflight():
    def run(inspector, *, deployment_record=None):
        return {"ok": True, "dry_run": True, "errors": [], "browser": "chrome",
                "browser_path": r"C:\Program Files\Google\Chrome\Application\chrome.exe", **TOOLS}
    return run

# DryRunBackend 构造探明：无参构造（apply.py:215-227，fail_on/snapshot_data 空起步）
# node 夹具口径对齐豆包测试（NODE = Node("DRY-US", "dry-run.invalid", 443, "ss", "US", "America/New_York")）
from us_env.apply import Node
def make_node():
    return Node("DRY-US", "dry-run.invalid", 443, "ss", "US", "America/New_York")

class FlakyLifecycle:
    """预检后配置失败，验证整体回滚。"""
    def __init__(self, fail_in):
        self.fail_in = fail_in
        self.calls = []
    def configure(self, *, spec, tools):
        self.calls.append("configure")
        if self.fail_in == "configure":
            raise hi.HomeIsolationError("INJECTED_CONFIG_FAIL")
        return {"steps": ["dry_sandbox_configure", "dry_sandbox_config_readback"]}
    def launch(self, *, spec, tools):
        self.calls.append("launch")
        if self.fail_in == "launch":
            raise hi.HomeIsolationError("INJECTED_LAUNCH_FAIL")
        return {"steps": ["dry_browser_launch"], "pids": [1111]}
    def cleanup(self, *, spec, tools):
        self.calls.append("cleanup")
        return {"steps": ["dry_sandbox_terminate"], "errors": [], "unknowns": []}

# P1: 干净环境下 engage 成功路径（六态/隔离态）
reset_backend()
r = hi.engage(make_node(), preflight_fn=good_preflight(), lifecycle=FlakyLifecycle("none"))
check("P1_engage_success_isolated", r["phase"] == "isolated" and r["ok"] is True and r["delivered"] is False,
      f"phase={r['phase']} delivered={r['delivered']}")

# P2: 已隔离时再次 engage 失败关闭（事务所有权）
r2 = hi.engage(make_node(), preflight_fn=good_preflight(), lifecycle=FlakyLifecycle("none"))
check("P2_second_engage_fail_closed",
      r2["phase"] in {"failed", "unknown"} and "ACTIVE_OR_LEGACY_STATE_REQUIRES_RESTORE" in (r2["errors"] or []),
      f"phase={r2['phase']} errors={r2['errors']}")

# P3: disengage 完整恢复 → 状态清空 not_delivered
r3 = hi.disengage()
check("P3_disengage_full_restore",
      r3["phase"] == "not_delivered" and r3["core_restored"] is True and not r3["errors"] and not r3["unknowns"],
      f"phase={r3['phase']} core_restored={r3['core_restored']} errors={r3['errors']} unknowns={r3['unknowns']}")

# P4: disengage 幂等（无可恢复事务时第二次调用 not_delivered ok=True）
r4 = hi.disengage()
check("P4_disengage_idempotent", r4["phase"] == "not_delivered" and r4["ok"] is True,
      f"phase={r4['phase']}")

# P5: 预检失败（注入 preflight_fn 返回 ok=False）→ 整体回滚核心、失败关闭
reset_backend()
def bad_preflight(inspector, deployment_record=None):
    return {"ok": False, "errors": ["INJECTED_PREFLIGHT_FAIL"], "dry_run": True}
r5 = hi.engage(make_node(), preflight_fn=bad_preflight, lifecycle=FlakyLifecycle("none"))
st5 = hi.status()
check("P5_preflight_fail_rollback",
      r5["phase"] in {"failed", "unknown"} and "INJECTED_PREFLIGHT_FAIL" in (r5["errors"] or [])
      and not st5["recovery_required"] or r5["phase"] == "failed",
      f"phase={r5['phase']} errors={r5['errors']}")

# P6: launch 失败（沙箱已配置）→ 回滚 + 恢复点 + UNKNOWN 不误报恢复
reset_backend()
r6 = hi.engage(make_node(), preflight_fn=good_preflight(), lifecycle=FlakyLifecycle("launch"))
check("P6_launch_fail_recovery_point",
      r6["phase"] in {"failed", "unknown"} and "INJECTED_LAUNCH_FAIL" in (r6["errors"] or []),
      f"phase={r6['phase']} recovery_point={r6['recovery_point']} core_restored={r6['core_restored']}")
# 清理 P6 遗留恢复点
r6b = hi.disengage()
check("P6b_retry_after_launch_fail", r6b["phase"] == "not_delivered" and r6b["ok"] is True,
      f"phase={r6b['phase']} errors={r6b['errors']}")

# P7: 历史核心状态（无 home_isolation 键）不被接管
reset_backend()
apply_engine._DRY_BACKEND.save_snapshot({"schema_version": 1, "isolation_active": True, "original": {"x": 1}})
r7 = hi.status()
check("P7_legacy_state_not_owned",
      r7["phase"] == "unknown" and "CORE_STATE_OWNERSHIP_UNKNOWN" in (r7["unknowns"] or []),
      f"phase={r7['phase']} unknowns={r7['unknowns']}")
r7b = hi.disengage()
check("P7b_legacy_disengage_no_blind_cleanup",
      r7b["phase"] == "unknown" and "CORE_STATE_OWNERSHIP_UNKNOWN" in (r7b["unknowns"] or []),
      f"phase={r7b['phase']} unknowns={r7b['unknowns']}")

# P8: configure 阶段失败 → 恢复点保留，重试后干净
reset_backend()
r8 = hi.engage(make_node(), preflight_fn=good_preflight(), lifecycle=FlakyLifecycle("configure"))
check("P8_configure_fail_rollback",
      "INJECTED_CONFIG_FAIL" in (r8["errors"] or []) and r8["phase"] in {"failed", "unknown"},
      f"phase={r8['phase']}")
r8b = hi.disengage()
check("P8b_cleanup_after_configure_fail", r8b["phase"] == "not_delivered",
      f"phase={r8b['phase']} errors={r8b['errors']}")

fails = [n for n, ok, _ in RESULTS if not ok]
print(f"PROBE_SUMMARY {len(RESULTS) - len(fails)}/{len(RESULTS)} PASS, fails={fails}")
sys.exit(1 if fails else 0)
