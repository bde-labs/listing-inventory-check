from __future__ import annotations

import re
from typing import Dict, List, Tuple
from .models import DataFile, Result
from .parsing import METADATA

TEXT_KEY = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9 .,'()/-]*[A-Za-z0-9.'()/-])?$")


def inspect(data: DataFile, result: Result) -> Tuple[List[Tuple[int, Dict[str, str]]], str, bool]:
    eligible = []
    seen = {}
    expected = ""
    valid_months = True
    duplicate = False
    for rownum, values in enumerate(data.rows, 2):
        if len(values) != len(data.header):
            result.add(rownum, "keys", "error", "ragged row: expected %d columns, got %d" % (len(data.header), len(values)))
            valid_months = False
            continue
        row = dict(zip(data.header, values))
        month = row["month_date_yyyymm"]
        if not re.fullmatch(r"[0-9]{6}", month) or not 1 <= int(month[4:6]) <= 12:
            result.add(rownum, "keys", "error", "invalid month_date_yyyymm %r" % month)
            valid_months = False
        elif not expected:
            expected = month
        elif month != expected:
            result.add(rownum, "keys", "error", "month_date_yyyymm %r differs from %r" % (month, expected))
            valid_months = False
        key = row[data.key]
        if not key:
            result.empty_key_rows += 1
            metrics = [c for c in data.header if c not in METADATA and row[c] != ""]
            result.add(rownum, "keys", "warning", "empty %s key carrying %s; excluded from per-key checks" % (data.key, ", ".join(metrics) if metrics else "no metrics"))
            continue
        if data.key in ("postal_code", "county_fips", "cbsa_code"):
            if re.fullmatch(r"[0-9]{1,4}", key):
                result.add(rownum, "keys", "error", "%s %r has %d digits (leading zero lost; expected 5 digits)" % (data.key, key, len(key)))
            elif not re.fullmatch(r"[0-9]{5}", key):
                result.add(rownum, "keys", "error", "%s %r is not a valid 5-digit code" % (data.key, key))
        elif not TEXT_KEY.fullmatch(key):
            result.add(rownum, "keys", "error", "invalid %s key %r" % (data.key, key))
        if "state_id" in row and not re.fullmatch(r"[A-Za-z]{2}", row["state_id"]):
            result.add(rownum, "keys", "error", "invalid state_id %r" % row["state_id"])
        if key in seen:
            duplicate = True
            result.add(rownum, "keys", "error", "duplicate key %r; first seen on row %d" % (key, seen[key]))
        else:
            seen[key] = rownum
        eligible.append((rownum, row))
    return eligible, expected if valid_months else "", duplicate
