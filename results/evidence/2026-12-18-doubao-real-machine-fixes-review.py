#!/usr/bin/env python3
"""独立评审离线探针：只注入假响应，不访问网络、不修改系统。"""
from pathlib import Path
from unittest.mock import patch
import sys
import urllib.error

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "us-env"))
from us_env import apply as target  # noqa: E402


def check(name, condition):
    print(f"{name}={'PASS' if condition else 'FAIL'}")
    if not condition:
        raise AssertionError(name)


payload = {
    "status": "success", "country": "Japan", "countryCode": "jp",
    "city": "Tokyo", "regionName": "Tokyo", "query": "203.0.113.8",
}
mapped = target._geo_from_ipapi_com(payload)
check("VALID_FIELD_MAPPING", mapped == {
    "ip": "203.0.113.8", "country_code": "JP", "geo": "Tokyo, Tokyo, Japan",
})
for bad in ({"status": "fail", "message": "reserved"},
            {"status": "success", "query": "not-an-ip"}):
    try:
        target._geo_from_ipapi_com(bad)
    except target.ApplyError:
        continue
    raise AssertionError("bad response accepted")
check("BAD_RESPONSE_REJECTION", True)

calls = []
def https_first(url, timeout=5):
    calls.append(url)
    return {"ip": "203.0.113.8", "country": "jp", "country_name": "Japan",
            "city": "Tokyo", "region": "Tokyo"}
with patch.object(target, "_http_json", https_first):
    first = target._ip_geo()
check("HTTPS_FIRST_NO_FALLBACK", len(calls) == 1 and calls[0].startswith("https://ipinfo.io/")
      and first["country_code"] == "JP")

calls = []
def fallback_after_two(url, timeout=5):
    calls.append(url)
    if len(calls) <= 2:
        raise target.ApplyError("状态查询失败（HTTP 429）")
    return payload
with patch.object(target, "_http_json", fallback_after_two):
    fallback = target._ip_geo()
check("FALLBACK_ORDER", len(calls) == 3
      and calls[0].startswith("https://ipinfo.io/")
      and calls[1].startswith("https://ipapi.co/")
      and calls[2].startswith("http://ip-api.com/")
      and fallback == mapped)

secret_url = "https://example.invalid/json?token=secret-token"
http_error = urllib.error.HTTPError(secret_url, 429, "Too Many Requests", {}, None)
with patch.object(target.urllib.request, "urlopen", side_effect=http_error):
    try:
        target._http_json(secret_url)
    except target.ApplyError as exc:
        message = str(exc)
    else:
        raise AssertionError("HTTPError not converted")
check("HTTP_ERROR_READABLE_NO_URL", "HTTP 429" in message
      and secret_url not in message and "secret-token" not in message)

with patch.object(target, "_http_json", lambda url, timeout=5: {
        "ip": "203.0.113.8", "country": "JPN", "country_name": "Japan"}):
    https_invalid = target._ip_geo()["country_code"]
fallback_invalid = target._geo_from_ipapi_com({
    "status": "success", "country": "Japan", "countryCode": "JPN",
    "query": "203.0.113.8",
})["country_code"]
print(f"INVALID_COUNTRY_CODE_NORMALIZATION: HTTPS={https_invalid!r} FALLBACK={fallback_invalid!r}")
check("INVALID_COUNTRY_CODE_FINDING_REPRODUCED", https_invalid == "" and fallback_invalid == "JPN")

launcher = (ROOT / "us-env" / "start.bat").read_text(encoding="utf-8").splitlines()
miniconda_select = next(i for i, line in enumerate(launcher) if "miniconda3\\python.exe" in line)
first_tk_probe = next(i for i, line in enumerate(launcher) if "import tkinter" in line)
run_line = next(line for line in launcher if "-m us_env.main --gui" in line)
check("STATIC_MINICONDA_SKIPS_TK_PROBE", miniconda_select < first_tk_probe)
check("STATIC_PYEXE_UNQUOTED", run_line.strip().startswith("%PYEXE% ")
      and '"%PYEXE%"' not in run_line)
print("REVIEW_PROBES_COMPLETE=6/6 + 2 static findings; no network/system changes")
