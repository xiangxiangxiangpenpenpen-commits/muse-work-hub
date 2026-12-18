#!/usr/bin/env python3
"""只读校验 real-machine/README.md 台账；任一缺失或不符返回 1，不写任何记录。"""
from __future__ import annotations

import hashlib
from pathlib import Path
import re
import sys

LEDGER = Path(__file__).resolve().with_name("README.md")
ROOT = LEDGER.parents[3]
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def clean(cell: str) -> str:
    value = cell.strip()
    return value[1:-1] if len(value) >= 2 and value[0] == value[-1] == "`" else value


def lf_sha256(data: bytes) -> str:
    normalized = data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    return hashlib.sha256(normalized).hexdigest()


def main() -> int:
    rows: list[list[str]] = []
    for line in LEDGER.read_text(encoding="utf-8").splitlines():
        if re.match(r"^\| E[1-5] \|", line):
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if len(cells) != 8:
                print(f"LEDGER_ROW_INVALID columns={len(cells)} line={line}")
                return 1
            rows.append(cells)
    if [row[0] for row in rows] != [f"E{number}" for number in range(1, 6)]:
        print(f"LEDGER_ROWS_INVALID expected=E1..E5 actual={[row[0] for row in rows]}")
        return 1

    failures = 0
    for row in rows:
        entry = row[0]
        relative = clean(row[1])
        path = ROOT / relative
        count_cell = clean(row[4])
        expected_count = int(count_cell) if count_cell.isdigit() else None
        expected_file_sha = clean(row[5])
        expected_sidecar = clean(row[6])
        if not path.is_file():
            print(f"{entry} MISSING path={relative}")
            failures += 1
            continue

        data = path.read_bytes()
        actual_count = data.decode("utf-8").count(chr(0xFFFD))
        actual_file_sha = lf_sha256(data)
        count_ok = expected_count == actual_count
        file_sha_ok = HEX64.fullmatch(expected_file_sha) is not None and expected_file_sha == actual_file_sha

        sidecar = path.with_suffix(".sha256")
        if expected_sidecar == "NONE":
            sidecar_ok = not sidecar.exists()
            actual_sidecar = "NONE"
        elif HEX64.fullmatch(expected_sidecar):
            actual_sidecar = sidecar.read_text(encoding="utf-8").split()[0] if sidecar.is_file() else "MISSING"
            sidecar_ok = actual_sidecar == expected_sidecar
        else:
            actual_sidecar = "UNVERIFIABLE"
            sidecar_ok = False

        ok = count_ok and file_sha_ok and sidecar_ok
        if not ok:
            failures += 1
        print(
            f"{entry} {'PASS' if ok else 'FAIL'} ufffd={actual_count} expected={expected_count} "
            f"count_match={count_ok} file_sha={actual_file_sha} file_sha_match={file_sha_ok} "
            f"sidecar={actual_sidecar} sidecar_match={sidecar_ok}"
        )

    if failures:
        print(f"LEDGER_VERIFY=FAIL rc=1 failures={failures}")
        return 1
    print("LEDGER_VERIFY=PASS rc=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
