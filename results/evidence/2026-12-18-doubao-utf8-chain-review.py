# -*- coding: utf-8 -*-
"""豆包第三方复核 WorkBuddy UTF-8 证据链；只读、离线、Linux 可重放。

运行：python3 results/evidence/2026-12-18-doubao-utf8-chain-review.py
不执行真实 apply/restore、DNS 或防火墙修改，不冒充 Windows 本机实测。
"""
from __future__ import annotations

import hashlib
import io
import os
from pathlib import Path
import subprocess
import sys
import types

ROOT = Path(__file__).resolve().parents[2]
RMC_REL = "us-env/tools/real_machine_check.py"
RMC = ROOT / RMC_REL


def lf(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def sha(data: bytes) -> str:
    return hashlib.sha256(lf(data)).hexdigest()


def blob(commit: str, path: str) -> bytes:
    proc = subprocess.run(
        ["git", "show", f"{commit}:{path}"], cwd=ROOT,
        capture_output=True, check=False,
    )
    assert proc.returncode == 0, proc.stderr.decode("utf-8", errors="replace")
    return proc.stdout


def nonblank(data: str) -> list[str]:
    return [line for line in data.splitlines() if line.strip()]


print("# 豆包第三方复核：WorkBuddy UTF-8 证据链")
print(f"# platform={sys.platform} os.name={os.name} python={sys.version.split()[0]}")
print("# 边界：Linux 可重放与逻辑/文本一致性核验；不是 Windows 本机实测。")

print("\n## 1. realcheck-console-utf8 六份申报哈希")
historical_source = blob("a7c00a8", RMC_REL)
old_hashes = [
    ("a7c00a8:real_machine_check.py", historical_source, "1051df7ee97b007c6c5aec948adca571e801219666e63f15d95f0ecd950bb66e"),
    ("selftest", (ROOT / "results/evidence/2026-12-18-doubao-realcheck-console-utf8-selftest.txt").read_bytes(), "22d110e23915d0c1393963ef23f1677f367283df81291318cbd6f59ac69e125e"),
    ("linux-precheck", (ROOT / "results/evidence/2026-12-18-doubao-realcheck-console-utf8-linux-precheck.txt").read_bytes(), "5f2234fe7174f0efda972a6361168a5b81606480dc22faffcd2b688e17660f6f"),
    ("apply", (ROOT / "results/evidence/2026-12-18-doubao-realcheck-console-utf8-apply.txt").read_bytes(), "4ec362fa2a4fd642e10a40d8189259951dcc44429de0949afa00a3b42e9075bf"),
    ("dns", (ROOT / "results/evidence/2026-12-18-doubao-realcheck-console-utf8-dns.txt").read_bytes(), "28b79a43514d4d73a2d68e4266ae4dfcf434a7e120922c3757cb258a74c6046d"),
    ("verify-v01", (ROOT / "results/evidence/2026-12-18-doubao-realcheck-console-utf8-verify-v01.txt").read_bytes(), "1fa1ded9b25f9ef6235ef10976cb3f398e22d238279ccaeeedf335806203ca1e"),
]
for name, data, expected in old_hashes:
    actual = sha(data)
    print(f"OLD_HASH {name}: {actual} match={actual == expected}")
    assert actual == expected

print("\n## 2. console-utf8-newline 五份申报哈希")
new_hashes = [
    ("8d58c17:real_machine_check.py", blob("8d58c17", RMC_REL), "1cec02944a246a3cccee6abf7746a597a7366dc2ebcc6297d0b1165b3dca72f7"),
    ("selftest", (ROOT / "results/evidence/2026-12-18-doubao-console-utf8-newline-selftest.txt").read_bytes(), "22d110e23915d0c1393963ef23f1677f367283df81291318cbd6f59ac69e125e"),
    ("apply", (ROOT / "results/evidence/2026-12-18-doubao-console-utf8-newline-apply.txt").read_bytes(), "4ec362fa2a4fd642e10a40d8189259951dcc44429de0949afa00a3b42e9075bf"),
    ("dns", (ROOT / "results/evidence/2026-12-18-doubao-console-utf8-newline-dns.txt").read_bytes(), "28b79a43514d4d73a2d68e4266ae4dfcf434a7e120922c3757cb258a74c6046d"),
    ("verify-v01", (ROOT / "results/evidence/2026-12-18-doubao-console-utf8-newline-verify-v01.txt").read_bytes(), "1fa1ded9b25f9ef6235ef10976cb3f398e22d238279ccaeeedf335806203ca1e"),
]
for name, data, expected in new_hashes:
    actual = sha(data)
    print(f"NEW_HASH {name}: {actual} match={actual == expected}")
    assert actual == expected

print("\n## 3. WorkBuddy 探针平台无关部分与 newline 根因模型")
module = types.ModuleType("rmc_historical_review")
module.__file__ = str(RMC)
exec(compile(historical_source, str(RMC), "exec"), module.__dict__)

# 等价于 WorkBuddy A1：重配只改变 encoding/errors，不改变 newline。
def encoded_write(newline: str | None) -> bytes:
    buffer = io.BytesIO()
    console = io.TextIOWrapper(buffer, encoding="gbk", errors="strict", newline=newline)
    module._configure_windows_console(windows=True, streams=(console,))
    assert console.encoding.lower().replace("-", "") == "utf8"
    assert console.errors == "replace"
    console.write("[环境] 系统=中文输出\n")
    console.flush()
    return buffer.getvalue()

lf_bytes = encoded_write("\n")
crlf_bytes = encoded_write("\r\n")  # 显式 Windows 换行翻译模型，非 Windows 实测。
lf_text = lf_bytes.decode("utf-8")
crlf_text = crlf_bytes.decode("utf-8")
print("A1 encoding/errors=utf-8/replace: PASS")
print(f"A2 explicit_LF_contains_LF={'[环境] 系统=中文输出\n' in lf_text}")
print(f"A2 explicit_CRLF_contains_LF={'[环境] 系统=中文输出\n' in crlf_text} contains_CRLF={'[环境] 系统=中文输出\r\n' in crlf_text}")
assert "[环境] 系统=中文输出\n" in lf_text
assert "[环境] 系统=中文输出\n" not in crlf_text
assert "[环境] 系统=中文输出\r\n" in crlf_text

class LegacyStream:
    pass

class FailingStream:
    def __init__(self) -> None:
        self.calls = 0

    def reconfigure(self, **kwargs: object) -> None:
        self.calls += 1
        raise OSError("simulated unsupported reconfigure")

module._configure_windows_console(windows=True, streams=(LegacyStream(), FailingStream()))
untouched = FailingStream()
module._configure_windows_console(windows=False, streams=(untouched,))
assert untouched.calls == 0
print("A3 missing/failing reconfigure silent fallback: PASS")
print("A4 non-Windows stream untouched: PASS")
print("结论：显式 CRLF 模型复现 LF 断言失败机制；newline=LF 消除该模型差异。未声称复现 WindowsConsoleIO。")

print("\n## 4. GBK 原始字节、记录 sidecar 与中文内容边界")
raw_path = ROOT / "results/evidence/2026-12-18-workbuddy-gbk-stdout-bytes.txt"
raw = raw_path.read_bytes()
raw_text = raw.decode("utf-8")
gbk_ok = True
try:
    raw.decode("gbk")
except UnicodeDecodeError:
    gbk_ok = False
print(f"GBK_STDOUT utf8_decode=True gbk_decode={gbk_ok} replacement_chars={raw_text.count(chr(0xfffd))}")
assert not gbk_ok and "NOT_ADMIN" in raw_text
assert raw_text.count(chr(0xfffd)) > 0
records = sorted((ROOT / "results/evidence").glob("real-machine-workbuddy-gbk*/precheck-*.md"))
assert len(records) == 2
for record in records:
    data = record.read_bytes()
    text = data.decode("utf-8")
    sidecar = record.with_suffix(".sha256").read_text(encoding="utf-8").split()[0]
    actual = sha(data)
    replacements = text.count(chr(0xfffd))
    print(f"RECORD {record.relative_to(ROOT)} sidecar_match={sidecar == actual} replacement_chars={replacements} NOT_ADMIN={'NOT_ADMIN' in text}")
    assert sidecar == actual and "NOT_ADMIN" in text and replacements > 0
print("结论：UTF-8 可解码及 sidecar 一致成立；记录仍含 U+FFFD，不能表述为所有中文内容完好。")

print("\n## 5. 当前修复版 Linux 离线复跑与 Windows 文本一致性")
commands = {
    "selftest": ([sys.executable, str(RMC), "--selftest"], ROOT),
    "apply": ([sys.executable, "-m", "us_env.apply", "--selftest"], ROOT / "us-env"),
    "dns": ([sys.executable, "-m", "us_env.dns", "--selftest"], ROOT / "us-env"),
    "verify-v01": ([sys.executable, str(ROOT / "us-env/tools/verify_v01.py")], ROOT),
}
outputs: dict[str, str] = {}
env = os.environ.copy()
env.update(USENV_DRY_RUN="1", PYTHONDONTWRITEBYTECODE="1")
for name, (command, cwd) in commands.items():
    proc = subprocess.run(command, cwd=cwd, env=env, capture_output=True, text=True, check=False)
    outputs[name] = proc.stdout
    print(f"RUN {name}: rc={proc.returncode}")
    print(proc.stdout, end="")
    if proc.stderr:
        print(proc.stderr, end="")
    assert proc.returncode == 0

for name in ("selftest", "apply", "dns"):
    windows_path = ROOT / f"results/evidence/2026-12-18-workbuddy-console-utf8-newline-windows-{name}.txt"
    windows_text = windows_path.read_text(encoding="utf-8")
    same = nonblank(windows_text) == nonblank(outputs[name])
    print(f"WINDOWS_TEXT_MATCH {name}: {same}")
    assert same
windows_verify = (ROOT / "results/evidence/2026-12-18-workbuddy-console-utf8-newline-windows-verify-v01.txt").read_text(encoding="utf-8")
assert "汇总：PASS 7 / SKIP 1 / FAIL 0（共 8 项）" in windows_verify
# verify_v01.check_tkinter 只按当前解释器能否 import tkinter 决定 PASS/SKIP；
# 用同一可用性条件构造精确期望，既接受 Windows 的已知 SKIP，也不放行其它缺失项。
try:
    import tkinter  # noqa: F401
except ImportError:
    expected_verify = "汇总：PASS 7 / SKIP 1 / FAIL 0（共 8 项）"
else:
    expected_verify = "汇总：PASS 8 / SKIP 0 / FAIL 0（共 8 项）"
assert expected_verify in outputs["verify-v01"]
print(f"WINDOWS_TEXT verify-v01: PASS 7 / SKIP 1 / FAIL 0；当前平台期望: {expected_verify}；均无 FAIL")

print("\n## 6. 引用路径核验")
alias = ROOT / "results/evidence/2026-12-18-workbuddy-console-utf8-gbk-stdout-bytes.txt"
print(f"task_background_alias_exists={alias.exists()} actual_path={raw_path.relative_to(ROOT)} actual_exists={raw_path.exists()}")
assert raw_path.exists()
print("\nALL_REVIEW_CHECKS=PASS")
