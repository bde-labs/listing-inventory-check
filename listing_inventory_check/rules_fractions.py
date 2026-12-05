from __future__ import annotations

from decimal import Decimal
from typing import Optional
from .models import DataFile, Result, Rows
from .parsing import METADATA, number

DIFFERENCES = {"pending_ratio", "price_increased_share", "price_reduced_share"}


def inspect(data: DataFile, result: Result, rows: Rows, month: str, previous: Optional[DataFile], prev_rows: Rows, prev_month: str, prev_duplicate: bool) -> None:
    columns = [c for c in data.header if (c.endswith("_mm") or c.endswith("_yy")) and c[:-3] and c[:-3] not in METADATA]
    if columns:
        result.add(0, "fractions", "info", "the dictionary describes _mm and _yy columns as 'percentage change', while the file holds fractions (e.g., 0.0189 for 1.89%) and plain differences for ratio/share columns")
    if previous is None:
        result.add(0, "fractions", "info", "--prev not provided; skipping _mm/_yy recomputation")
        return
    if not columns:
        return
    if not month or not prev_month or prev_duplicate:
        result.add(0, "fractions", "error", "current and previous files need valid uniform months and previous keys must be unique")
        return
    delta = (int(month[:4]) - int(prev_month[:4])) * 12 + int(month[4:]) - int(prev_month[4:])
    if delta not in (1, 12):
        result.add(0, "fractions", "error", "previous month must be 1 or 12 months earlier (month_delta=%d)" % delta)
        return
    suffix = "_mm" if delta == 1 else "_yy"
    skipped = "_yy" if delta == 1 else "_mm"
    if any(c.endswith(skipped) for c in columns):
        result.add(0, "fractions", "info", "%s columns skipped for month_delta=%d" % (skipped, delta))
    previous_by_key = {row[previous.key]: row for _, row in prev_rows}
    for col in columns:
        base = col[:-3]
        if not col.endswith(suffix):
            continue
        missing = [name for name, header in (("current", data.header), ("previous", previous.header)) if base not in header]
        if missing:
            result.add(0, "fractions", "error", "%s cannot be recomputed: base column %s is missing from the %s file" % (col, base, " and ".join(missing)))
            continue
        for rownum, row in rows:
            old = previous_by_key.get(row[data.key])
            if old is None or not row[base] or not old[base] or not row[col]:
                continue
            prior = number(old[base])
            if prior is None:
                result.add(rownum, "fractions", "error", "previous %s has invalid numeric value %r" % (base, old[base]))
                continue
            current, stated = number(row[base]), number(row[col])
            if current is None or stated is None:
                continue
            difference = base in DIFFERENCES
            if not difference and prior == 0:
                result.add(rownum, "fractions", "error", "%s cannot be recomputed with previous %s equal to zero" % (col, base))
                continue
            expected = current - prior if difference else current / prior - 1
            diff = abs(stated - expected)
            if diff > Decimal("0.00051"):
                method = "difference (current - previous)" if difference else "fraction (current / previous - 1)"
                result.add(rownum, "fractions", "error", "%s stated %s differs from recomputed %s %s by %s (tolerance 0.00051)" % (col, row[col], method, format(expected, ".4f"), format(diff, ".5f")))
