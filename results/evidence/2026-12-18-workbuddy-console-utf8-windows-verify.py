# -*- coding: utf-8 -*-
"""WorkBuddy 独立 Windows 验收：doubao realcheck-console-utf8 交付。

运行：python results/evidence/2026-12-18-workbuddy-console-utf8-windows-verify.py > <同名>.txt
必须在 Windows 仓库根目录运行；全程只读，不执行真实 apply/restore。
"""
import hashlib
import importlib.util
import io
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
RMC = ROOT / "us-env" / "tools" / "real_machine_check.py"

spec = importlib.util.spec_from_file_location("rmc", RMC)
m = importlib.util.module_from_spec(spec)
sys.modules["rmc"] = m
spec.loader.exec_module(m)

print("# WorkBuddy 独立 Windows 验收：realcheck-console-utf8")
print("# python:", sys.version.split()[0], "| os.name:", os_name := __import__("os").name)
print()

print("## 1. Windows 本机 selftest（暴露 [5/5] 缺陷）")
r = subprocess.run([sys.executable, str(RMC), "--selftest"], capture_output=True, text=True)
print(r.stdout, end="")
print("SELFTEST_RC =", r.returncode)
assert r.returncode == 1 and "[FAIL] AssertionError" in r.stdout, "预期 Windows selftest 复现失败"
print()

print("## 2. 独立探针：隔离 [5/5] 失败断言")
buf = io.BytesIO()
console = io.TextIOWrapper(buf, encoding="gbk", errors="strict")
m._configure_windows_console(windows=True, streams=(console,))
print("A1 reconfigure 后 encoding =", console.encoding, "| errors =", console.errors)
console.write("[环境] 系统=中文输出\n")
console.flush()
decoded = buf.getvalue().decode("utf-8")
has_lf = "[环境] 系统=中文输出\n" in decoded
has_crlf = "[环境] 系统=中文输出\r\n" in decoded
print("A2 UTF-8 可解码: True | 含 \\n 形式:", has_lf, "| 含 \\r\\n 形式:", has_crlf, "| 实际尾部:", repr(decoded[-24:]))
assert console.encoding.lower().replace("-", "") == "utf8" and console.errors == "replace"
assert not has_lf and has_crlf, "根因：newline=None 在 Windows 把 \\n 翻译为 \\r\\n，断言按 \\n 精确匹配必挂"


class LegacyStream:
    pass


class FailingStream:
    def reconfigure(self, **kwargs):
        raise OSError("simulated unsupported reconfigure")


m._configure_windows_console(windows=True, streams=(LegacyStream(), FailingStream()))
print("A3 无 reconfigure/抛错静默降级: OK")
untouched = FailingStream()
m._configure_windows_console(windows=False, streams=(untouched,))
print("A4 非 Windows 不触碰流: OK")
print("根因结论: TextIOWrapper 默认 newline=None，Windows 上 write('\\n') 落盘 '\\r\\n'；")
print("          豆包自测第 5 项断言按 '\\n' 逐字匹配 -> 仅 Windows 失败（Linux 过）。")
print()

print("## 3. GBK 代码页只读预检实跑（功能面验证）")
rec_dir = ROOT / "results" / "evidence" / "real-machine-workbuddy-gbk"
records = sorted(rec_dir.glob("precheck-*.md"))
rec = records[0]
side = (rec.with_suffix(".sha256")).read_text().split()[0]
calc = hashlib.sha256(rec.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")).hexdigest()
text = rec.read_text(encoding="utf-8")
print("记录:", rec.relative_to(ROOT), "| sidecar 一致:", side == calc, "| NOT_ADMIN 如实:", "NOT_ADMIN" in text)
assert side == calc and "NOT_ADMIN" in text
print()

print("## 4. stdout 字节口径（chcp 936 重定向捕获）")
raw = (ROOT / "results" / "evidence" / "2026-12-18-workbuddy-gbk-stdout-bytes.txt").read_bytes()
utf8_ok = True
try:
    raw.decode("utf-8")
except UnicodeDecodeError:
    utf8_ok = False
gbk_ok = True
try:
    raw.decode("gbk")
except UnicodeDecodeError:
    gbk_ok = False
print("stdout 字节 UTF-8 可解码:", utf8_ok, "| GBK 可解码:", gbk_ok, "-> 重配后管道输出确为 UTF-8 字节")
assert utf8_ok and not gbk_ok
print()

print("## 5. 回归")
for label, cmd in [
    ("apply 自测", [sys.executable, "-m", "us_env.apply", "--selftest"]),
    ("dns 自测", [sys.executable, "-m", "us_env.dns", "--selftest"]),
    ("verify_v01", [sys.executable, str(ROOT / "us-env" / "tools" / "verify_v01.py")]),
    ("repo_doctor", [sys.executable, str(ROOT / "tools" / "repo_doctor.py")]),
]:
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT / "us-env") if len(cmd) > 2 and "us_env" in cmd[2] else str(ROOT))
    lines = [ln for ln in (r.stdout.splitlines() + r.stderr.splitlines()) if ln.strip()]
    tail = lines[-1] if lines else "(no output)"
    print(f"{label}: rc={r.returncode} | {tail}")
    assert r.returncode == 0

print()
print("=== WorkBuddy 独立验收完成：功能修复 Windows 有效；自测第 5 项 newline 断言缺陷实证，需返工 ===")
