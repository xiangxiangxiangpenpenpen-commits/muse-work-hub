"""v0.3 统一只读环境诊断。

不查询公网、不修改系统。ok 只表示诊断采集完成；各能力的真实可用性仍由
sandbox/dns/unknowns 分项表达，不能由本报告推断全流程真机验收通过。
"""

from __future__ import annotations

import json
import os
import platform as platform_module
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from . import apply as apply_engine
from . import preflight as sandbox_preflight
from . import sandboxie_backend
from .nodes import ConfigSource, Node, discover_configs, load_nodes


UNKNOWN_FULL_VALIDATION = [
    "PROXY_PATH_AND_KILL_SWITCH_NOT_TESTED",
    "PUBLIC_DOH_AND_DNS_GEO_NOT_TESTED",
    "WINDOWS_FULL_APPLY_RESTORE_NOT_TESTED",
]


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


_HOME_DEPLOYMENT_FILENAME = "home_deployment_record.json"


def home_deployment_record_path() -> Path:
    """返回人工部署记录路径；只读，不创建状态目录或文件。"""
    base = Path(os.environ.get("USENV_STATE_DIR") or
                (Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "UsEnv"))
    return base / _HOME_DEPLOYMENT_FILENAME


def read_home_deployment_record() -> dict[str, Any]:
    """读取并按 Sandboxie 既有契约校验记录；任何异常均失败关闭且不回显内容。

    ``missing`` 表示文件不存在，``present`` 表示文件存在但损坏/校验失败，
    ``valid`` 才在 ``record`` 中返回可传给 ``engage`` 的副本。
    """
    path = home_deployment_record_path()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"status": "missing", "reason": "DEPLOYMENT_RECORD_MISSING", "record": None}
    except json.JSONDecodeError:
        return {"status": "present", "reason": "DEPLOYMENT_RECORD_INVALID_JSON", "record": None}
    except (OSError, UnicodeError):
        return {"status": "present", "reason": "DEPLOYMENT_RECORD_UNREADABLE", "record": None}
    try:
        record = sandboxie_backend._validate_record(raw)
    except Exception:
        record = None
    if record is None:
        return {"status": "present", "reason": "DEPLOYMENT_RECORD_INVALID", "record": None}
    return {"status": "valid", "reason": "DEPLOYMENT_RECORD_VALID", "record": record}


def _home_deployment_record_summary() -> dict[str, Any]:
    """诊断只暴露状态/固定原因码，不暴露版本、许可层级或证据链接。"""
    loaded = read_home_deployment_record()
    return {
        "status": loaded["status"],
        "valid": loaded["status"] == "valid",
        "reason": loaded["reason"],
    }


def _home_isolation_summary() -> dict[str, Any]:
    """家庭版外层事务只读摘要；非法上游形态失败关闭，不穿透诊断采集。"""
    try:
        from . import home_isolation
        report = home_isolation.status()
        unknowns = list(report.get("unknowns") or [])
        checks_valid = True
        try:
            guest_network_checks = dict(report.get("guest_network_checks") or {})
        except Exception:
            # 非映射或不可构造映射只降级来宾网络分节，不让异常穿透 collect()。
            checks_valid = False
            guest_network_checks = {}
            unknowns.append("HOME_GUEST_NETWORK_CHECKS_INVALID")
        return {
            "available": True,
            "phase": str(report.get("phase") or "unknown"),
            "phase_label": str(report.get("phase_label") or "UNKNOWN"),
            "ok": report.get("ok") is True,
            "delivered": report.get("delivered") is True,
            "active": report.get("active") is True,
            "dry_run": report.get("dry_run") is True,
            "recovery_point": report.get("recovery_point") is True,
            "recovery_required": report.get("recovery_required") is True,
            "core_restored": report.get("core_restored") is True,
            "guest_network_verified": checks_valid and report.get("guest_network_verified") is True,
            "guest_network_source": str(report.get("guest_network_source") or "NONE") if checks_valid else "NONE",
            "guest_host_source": str(report.get("guest_host_source") or "NONE") if checks_valid else "NONE",
            "guest_network_checks": guest_network_checks,
            "errors": list(report.get("errors") or []),
            "unknowns": unknowns,
        }
    except Exception as exc:
        return {
            "available": False, "phase": "unknown", "phase_label": "UNKNOWN",
            "ok": False, "delivered": False, "active": False,
            "recovery_point": True, "recovery_required": True,
            "core_restored": False, "errors": ["HOME_STATUS_READ_FAILED"],
            "unknowns": ["HOME_STATE_UNKNOWN"], "error_type": type(exc).__name__,
            "guest_network_verified": False, "guest_network_source": "NONE",
            "guest_host_source": "NONE", "guest_network_checks": {},
        }


def collect(*, sandbox_report: dict[str, Any] | None = None,
            source_loader: Callable[[], list[ConfigSource]] = discover_configs,
            node_loader: Callable[[ConfigSource], list[Node]] = load_nodes) -> dict[str, Any]:
    dry_run = not (os.name == "nt" and os.environ.get("USENV_DRY_RUN", "").casefold() not in {"1", "true", "yes"})
    collection_errors: list[str] = []
    blockers: list[str] = []
    unknowns = list(UNKNOWN_FULL_VALIDATION)
    if dry_run:
        unknowns.append("WINDOWS_REAL_VALIDATION_REQUIRED")
    python_ok = sys.version_info >= (3, 10)
    if not python_ok:
        blockers.append("PYTHON_3_10_REQUIRED")

    if sandbox_report is None:
        try:
            # 联网代理尚无验证实现，诊断只检查明确不申请联网的 Sandbox 条件。
            sandbox_report = sandbox_preflight.preflight(networking=False)
        except Exception:
            sandbox_report = {"ok": False, "dry_run": dry_run, "errors": ["SANDBOX_PREFLIGHT_FAILED"]}
            collection_errors.append("SANDBOX_PREFLIGHT_FAILED")
    for code in sandbox_report.get("errors", []):
        if isinstance(code, str) and code not in blockers:
            blockers.append(code)

    source_count = 0
    node_count = 0
    config_errors: list[str] = []
    try:
        sources = source_loader()
    except Exception:
        sources = []
        config_errors.append("CONFIG_DISCOVERY_FAILED")
        collection_errors.append("CONFIG_DISCOVERY_FAILED")
    for source in sources:
        source_count += 1
        try:
            node_count += len(node_loader(source))
        except Exception:
            # 不输出配置路径、节点名或解析内容，避免泄露订阅信息。
            config_errors.append("CONFIG_PARSE_FAILED")
    if node_count == 0:
        blockers.append("NO_US_NODE_AVAILABLE")
    if config_errors:
        blockers.extend(code for code in dict.fromkeys(config_errors) if code not in blockers)

    try:
        dns_state = apply_engine._dns_core_status()
    except Exception:
        dns_state = {"backend": "UNKNOWN", "state": "UNKNOWN", "note": "DNS 核心状态无法读取"}
        collection_errors.append("DNS_STATE_READ_FAILED")

    home_state = _home_isolation_summary()
    home_deployment = _home_deployment_record_summary()
    home_phase = home_state["phase"]
    if not home_state["available"]:
        collection_errors.append("HOME_STATUS_READ_FAILED")
    if home_phase in {"failed", "unknown"}:
        blockers.append("HOME_ISOLATION_" + home_phase.upper())
    if (home_state["recovery_required"] and not home_state["active"]
            and home_phase != "not_delivered"):
        blockers.append("HOME_RECOVERY_REQUIRED")

    next_actions: list[str] = []
    if not python_ok:
        next_actions.append("安装 Python 3.10+ 后重跑诊断")
    if node_count == 0:
        next_actions.append("在本机受支持 VPN 软件中准备美国节点；不要向本工具填写真实订阅")
    if any(code.startswith("SANDBOX_") or code.startswith("UNSUPPORTED_") for code in blockers):
        next_actions.append("按 sandbox.errors 处理 Windows 版本、虚拟化、功能或 executable 阻塞")
    if "HOME_RECOVERY_REQUIRED" in blockers:
        next_actions.append("先执行家庭版一键恢复并核对 UNKNOWN/恢复点；不要盲目删除状态")
    if not home_deployment["valid"]:
        next_actions.append("按 REAL_MACHINE_CHECKLIST_HOME.md §1 在状态目录填写部署记录；缺失或无效不会放行")
    next_actions.append("真实使用前由 Windows 管理员完成 apply/restore、DNS、代理与 Sandbox 真机验收")

    return {
        "ok": not collection_errors,
        "dry_run": dry_run,
        "checked_at": _utc_now(),
        "platform": platform_module.system() or "UNKNOWN",
        "python": {"version": platform_module.python_version(), "ok": python_ok},
        "configuration": {
            "source_count": source_count,
            "us_node_count": node_count,
            "errors": list(dict.fromkeys(config_errors)),
        },
        "sandbox": sandbox_report,
        "dns_core": dns_state,
        "home_isolation": home_state,
        "home_deployment_record": home_deployment,
        "features": {
            "core_apply_restore": "IMPLEMENTED_WINDOWS_REAL_VALIDATION_PENDING",
            "home_isolation_orchestration": "IMPLEMENTED_OFFLINE_WINDOWS_REAL_VALIDATION_PENDING",
            "sandbox_spec_and_preflight": "IMPLEMENTED_LIFECYCLE_PENDING",
            "browser_profile": "IMPLEMENTED_WINDOWS_REAL_VALIDATION_PENDING",
            "time_sync": "IMPLEMENTED_WINDOWS_REAL_VALIDATION_PENDING",
            "per_app_routing": "BACKEND_CAPABILITY_PENDING",
        },
        "blockers": blockers,
        "unknowns": unknowns,
        "collection_errors": collection_errors,
        "next_actions": next_actions,
        "note": "ok 仅表示诊断采集完成，不代表应用已完成真实环境验收；本诊断零公网查询、零系统修改",
    }


def doctor(*, sandbox_report: dict[str, Any] | None = None,
           source_loader: Callable[[], list[ConfigSource]] = discover_configs,
           node_loader: Callable[[ConfigSource], list[Node]] = load_nodes) -> dict[str, Any]:
    """PROJECT_DOCS §3 的公开诊断入口；功能与 collect() 完全一致。"""
    return collect(sandbox_report=sandbox_report,
                   source_loader=source_loader, node_loader=node_loader)


def _selftest() -> int:
    source = ConfigSource(path=__import__("pathlib").Path("dry-run.yaml"), kind="dry-run")
    node = Node("DRY-RUN", "dry-run.invalid", 443, "ss", "US", "America/New_York")
    sandbox = {"ok": False, "dry_run": True, "errors": ["DRY_RUN"]}
    # 自测必须隔离真实状态目录：本机若有 core v0.1 残留状态（无 home_isolation 段），
    # home_isolation.status() 会按安全设计返回 phase=unknown，导致 not_delivered 断言误报。
    # 用与第 5/7 步一致的 monkeypatch 注入合成摘要，并临时把状态目录指向隔离路径。
    original_summary = globals()["_home_isolation_summary"]
    synthetic_not_delivered = {
        "available": True, "phase": "not_delivered", "phase_label": "未交付",
        "ok": True, "delivered": False, "active": False, "dry_run": True,
        "recovery_point": False, "recovery_required": False, "core_restored": False,
        "guest_network_verified": False, "guest_network_source": "NONE",
        "guest_host_source": "NONE", "guest_network_checks": {},
        "errors": [], "unknowns": [],
    }
    import os as _os
    original_state_dir = _os.environ.get("USENV_STATE_DIR")
    try:
        globals()["_home_isolation_summary"] = lambda: dict(synthetic_not_delivered)
        _os.environ["USENV_STATE_DIR"] = str(
            __import__("pathlib").Path(__import__("tempfile").gettempdir()) / "usenv-diagnostics-selftest-isolated"
        )
        report = doctor(sandbox_report=sandbox, source_loader=lambda: [source], node_loader=lambda _: [node])
    finally:
        globals()["_home_isolation_summary"] = original_summary
        if original_state_dir is None:
            _os.environ.pop("USENV_STATE_DIR", None)
        else:
            _os.environ["USENV_STATE_DIR"] = original_state_dir
    assert report["ok"] and report["configuration"]["us_node_count"] == 1
    assert "NO_US_NODE_AVAILABLE" not in report["blockers"]
    assert all("dry-run.invalid" not in str(value) for value in report["configuration"].values())
    assert report["home_isolation"]["phase"] == "not_delivered"
    assert report["home_isolation"]["delivered"] is False
    assert set(report["home_deployment_record"]) == {"status", "valid", "reason"}
    assert report["home_deployment_record"]["status"] in {"missing", "present", "valid"}
    assert report["features"]["home_isolation_orchestration"].startswith("IMPLEMENTED_OFFLINE")
    print("[1/7] OK doctor() 包装 collect()；节点脱敏且家庭版只读摘要未交付")

    empty = collect(sandbox_report=sandbox, source_loader=lambda: [], node_loader=lambda _: [])
    assert "NO_US_NODE_AVAILABLE" in empty["blockers"] and empty["ok"]
    print("[2/7] OK 无节点是环境阻塞，不伪造成诊断采集失败")

    broken = collect(sandbox_report=sandbox, source_loader=lambda: [source],
                     node_loader=lambda _: (_ for _ in ()).throw(ValueError("secret config")))
    assert broken["configuration"]["errors"] == ["CONFIG_PARSE_FAILED"]
    assert "secret config" not in str(broken)
    print("[3/7] OK 配置解析错误稳定脱敏，不回显订阅内容")

    failed = collect(sandbox_report=sandbox,
                     source_loader=lambda: (_ for _ in ()).throw(OSError("private path")),
                     node_loader=lambda _: [])
    assert not failed["ok"] and failed["collection_errors"] == ["CONFIG_DISCOVERY_FAILED"]
    assert "private path" not in str(failed)
    print("[4/7] OK 发现后端异常与采集 ok 分离，诊断过程不泄露路径")

    assert report["unknowns"] == UNKNOWN_FULL_VALIDATION + (["WINDOWS_REAL_VALIDATION_REQUIRED"] if report["dry_run"] else [])
    assert report["features"]["per_app_routing"] == "BACKEND_CAPABILITY_PENDING"
    assert "零公网查询、零系统修改" in report["note"]

    original_summary = globals()["_home_isolation_summary"]
    try:
        globals()["_home_isolation_summary"] = lambda: {
            "available": True, "phase": "unknown", "phase_label": "UNKNOWN",
            "ok": False, "delivered": False, "active": False, "dry_run": True,
            "recovery_point": True, "recovery_required": True, "core_restored": False,
            "errors": [], "unknowns": ["SANDBOX_CLEANUP_UNKNOWN"],
        }
        recovery = collect(sandbox_report=sandbox, source_loader=lambda: [], node_loader=lambda _: [])
    finally:
        globals()["_home_isolation_summary"] = original_summary
    assert "HOME_ISOLATION_UNKNOWN" in recovery["blockers"]
    assert "HOME_RECOVERY_REQUIRED" in recovery["blockers"]
    assert recovery["home_isolation"]["core_restored"] is False
    assert any("一键恢复" in item for item in recovery["next_actions"])
    print("[5/7] OK 全流程 UNKNOWN 与家庭版恢复点不冒充真机可用/已恢复")

    from . import home_isolation
    original_status = home_isolation.status
    synthetic = {
        "guest_network_verified": True,
        "guest_network_source": "sandboxie_start",
        "guest_host_source": "core_apply_live_geo",
        "guest_network_checks": {
            "exit_ip": True, "dns_proxy": True, "doh_direct_blocked": True,
            "port_53_direct_blocked": True, "proxy_stop_no_direct": True,
        },
    }
    try:
        home_isolation.status = lambda: synthetic
        guest_summary = _home_isolation_summary()
        assert guest_summary["guest_network_verified"] is True
        assert guest_summary["guest_network_source"] == "sandboxie_start"
        assert guest_summary["guest_host_source"] == "core_apply_live_geo"
        assert set(guest_summary["guest_network_checks"]) == set(synthetic["guest_network_checks"])
        synthetic["guest_network_checks"]["exit_ip"] = False
        assert guest_summary["guest_network_checks"]["exit_ip"] is True

        home_isolation.status = lambda: (_ for _ in ()).throw(OSError("private status"))
        fallback = _home_isolation_summary()
        assert fallback["available"] is False
        assert fallback["guest_network_verified"] is False
        assert fallback["guest_network_source"] == "NONE"
        assert fallback["guest_host_source"] == "NONE"
        assert fallback["guest_network_checks"] == {}
        assert "private status" not in str(fallback)
    finally:
        home_isolation.status = original_status
    print("[6/7] OK 摘要透出来宾网络四字段、复制布尔映射且异常兜底不缺键")

    original_status = home_isolation.status
    try:
        for malformed in (["invalid"], "invalid"):
            home_isolation.status = lambda malformed=malformed: {
                "phase": "isolated", "guest_network_verified": True,
                "guest_network_source": "sandboxie_start",
                "guest_host_source": "core_apply_live_geo",
                "guest_network_checks": malformed, "errors": [], "unknowns": [],
            }
            degraded = collect(sandbox_report=sandbox, source_loader=lambda: [source],
                               node_loader=lambda _: [node])
            guest = degraded["home_isolation"]
            assert degraded["ok"] and guest["available"] is True
            assert guest["guest_network_verified"] is False
            assert guest["guest_network_source"] == "NONE"
            assert guest["guest_host_source"] == "NONE"
            assert guest["guest_network_checks"] == {}
            assert "HOME_GUEST_NETWORK_CHECKS_INVALID" in guest["unknowns"]
    finally:
        home_isolation.status = original_status
    print("[7/7] OK 非映射 checks 失败关闭并留痕，异常不穿透 collect()")
    print("=== diagnostics 自测通过 7/7（原回归口径 5/5 + 新增 2/2；合成输入；零网络/零系统修改）===")
    return 0


if __name__ == "__main__":
    raise SystemExit(_selftest())
