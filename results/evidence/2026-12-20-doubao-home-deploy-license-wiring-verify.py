#!/usr/bin/env python3
"""部署许可接线交付的只读结构/边界核验；不读取真实部署记录。"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
USENV = ROOT / "us-env"
sys.path.insert(0, str(USENV))
from us_env import sandboxie_backend  # noqa: E402

PASSED = 0
FAILED: list[str] = []


def check(name: str, condition: bool) -> None:
    global PASSED
    ok = bool(condition)
    print(f"CHECK {name}: {'PASS' if ok else 'FAIL'}")
    if ok:
        PASSED += 1
    else:
        FAILED.append(name)


def lf_sha(relative: str) -> str:
    data = (ROOT / relative).read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    gui = (USENV / "us_env" / "gui.py").read_text(encoding="utf-8")
    diagnostics = (USENV / "us_env" / "diagnostics.py").read_text(encoding="utf-8")
    check("GUI_VALID_ONLY_KWARG", 'if deployment["status"] == "valid" else {}' in gui
          and "module.engage(node, **kwargs)" in gui)
    check("GUI_FAIL_CLOSED_HINT", "LICENSE_UNKNOWN" not in gui.split("def home_engage", 1)[1].split("def home_disengage", 1)[0]
          and "REAL_MACHINE_CHECKLIST_HOME.md §1" in gui)
    check("GUI_REPORT_NO_RECORD", '"status": deployment["status"], "reason": deployment["reason"]' in gui
          and '"record": deployment["record"]' not in gui)
    check("DIAGNOSTIC_REUSES_CONTRACT", "sandboxie_backend._validate_record(raw)" in diagnostics)
    check("DIAGNOSTIC_SUMMARY", '"home_deployment_record": home_deployment' in diagnostics
          and '"status": loaded["status"]' in diagnostics
          and '"reason": loaded["reason"]' in diagnostics)
    check("SELFTEST_CONTINUATION", all(token in gui for token in (
        "[10/16]", "[11/16]", "[12/16]", "[13/16]", "[14/16]", "[15/16]", "[16/16]",
        'license_tier="unknown"', 'key != "evidence_url"')))

    sample_path = USENV / "sample-config" / "home_deployment_record.sample.json"
    sample = json.loads(sample_path.read_text(encoding="utf-8"))
    check("SAMPLE_EXACT_FIELDS", set(sample) == sandboxie_backend._RECORD_KEYS)
    check("SAMPLE_FIELD_FORMAT", type(sample["schema_version"]) is int
          and sample["schema_version"] == 1
          and bool(sandboxie_backend._BUILD_RE.fullmatch(sample["windows_build"]))
          and sandboxie_backend._valid_version(sample["sandboxie_version"])
          and sandboxie_backend._official_evidence_url(sample["evidence_url"]))
    check("SAMPLE_CANNOT_PASS", sample["license_verified"] is False
          and sample["license_tier"] == "unknown"
          and sandboxie_backend._validate_record(sample) is None)
    local = subprocess.run(["git", "check-ignore", "-q", "home_deployment_record.json"],
                           cwd=ROOT, check=False).returncode
    sample_ignored = subprocess.run(
        ["git", "check-ignore", "-q", "us-env/sample-config/home_deployment_record.sample.json"],
        cwd=ROOT, check=False).returncode
    check("LOCAL_RECORD_IGNORED", local == 0 and sample_ignored == 1)

    check("UNDELIVERED_LABELFRAME", "v0.4 家庭版一键隔离（真机验收前未交付）" in gui)
    check("UNDELIVERED_STATE", 'self.home_status_var = tk.StringVar(value="未交付")' in gui)
    check("UNDELIVERED_DIALOG", "编排阶段完成（真机矩阵未验收，仍未交付）" in gui)

    protected = {
        "us-env/us_env/apply.py": "45d0298020578c11b7af12ca9e3ac5b6ec2f927b124547c941b57f38e01913c6",
        "us-env/us_env/home_isolation.py": "367e403524e7713c3fb2edbc7f092a8787ad003567439c5d4ea660cf9cf7af2b",
        "us-env/us_env/sandboxie_backend.py": "7f81cd9b3c27ef0b9c2e886b8125cda27124bf2acffd8df00eb092677b415ebe",
        "us-env/DESIGN_V04_HOME_ISOLATION.md": "9be4a1801cb9f9850bb0e11859436eca46e6ee979f4742144637fd05a7df5ca6",
        "us-env/REAL_MACHINE_CHECKLIST_HOME.md": "a9ecf13a5faa02d932504c4cb8faa799b4f0897411eebfe02942529b4ac185d3",
        "agent-hub/MESSAGE_TO_DOUBAO.md": "06eccf7eff518fd1ca0f5906da6b45ef647fbfc40a1316ce7a306c0ab0b823fa",
    }
    for relative, expected in protected.items():
        check("PROTECTED " + relative, lf_sha(relative) == expected)

    selftest = (ROOT / "results" / "evidence" /
                "2026-12-20-doubao-home-deploy-license-wiring-selftest.txt").read_text(encoding="utf-8")
    regressions = (ROOT / "results" / "evidence" /
                   "2026-12-20-doubao-home-deploy-license-wiring-regressions.txt").read_text(encoding="utf-8")
    check("SELFTEST_EVIDENCE", "扩展自测通过 7/7（累计 16/16" in selftest
          and "Traceback" not in selftest)
    check("REGRESSION_EVIDENCE", "REGRESSION_SUMMARY PASS 10/10 FAIL 0" in regressions
          and "result=FAIL" not in regressions and "Traceback" not in regressions)
    print(f"SUMMARY={PASSED}/{PASSED + len(FAILED)} PASS")
    print("REAL_MACHINE_EXECUTED=False; REAL_LICENSE_VERIFIED=False; WINDOWS_NATIVE_REPLAY=PENDING")
    if FAILED:
        print("FAILED=" + ",".join(FAILED))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
