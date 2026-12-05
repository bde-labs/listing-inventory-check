from __future__ import annotations

from .models import DataFile, Result, Rows
from .parsing import METADATA, classify, number

SHARES = {"price_increased_share", "price_increased_share_mm", "price_increased_share_yy", "price_reduced_share", "price_reduced_share_mm", "price_reduced_share_yy"}


def inspect(data: DataFile, result: Result, rows: Rows) -> None:
    if "quality_flag" in data.header:
        flagged = evaluated = 0
        for rownum, row in rows:
            flag = row["quality_flag"]
            if flag not in ("0", "1"):
                result.add(rownum, "flags-and-formats", "error", "invalid quality_flag %r; expected 0 or 1" % flag)
            else:
                evaluated += 1
                flagged += flag == "1"
        result.metrics["quality_flag"] = {"flagged": flagged, "evaluated": evaluated}
        result.add(0, "flags-and-formats", "info", "quality_flag flagged %d/%d rows (%.1f%%)" % (flagged, evaluated, 100 * flagged / evaluated if evaluated else 0))
        if evaluated and flagged * 4 > evaluated:
            result.add(0, "flags-and-formats", "warning", "quality_flag rate exceeds 25%; the dictionary calls the flag rare")
    formats = {}
    for col in data.header:
        if col in METADATA:
            continue
        counts = dict.fromkeys(("integer", "float", "blank", "other"), 0)
        for rownum, row in rows:
            kind = classify(row[col])
            counts[kind] += 1
            if kind == "other":
                result.add(rownum, "flags-and-formats", "error", "column %s has invalid numeric value %r" % (col, row[col]))
        formats[col] = counts
        result.add(0, "flags-and-formats", "info", "column %s formats: integer=%d, float=%d, blank=%d, other=%d" % (col, counts["integer"], counts["float"], counts["blank"], counts["other"]))
        if counts["integer"] and counts["float"]:
            result.add(0, "flags-and-formats", "warning", "column %s mixes integer and float formats" % col)
    result.metrics["formats"] = formats
    for col in data.header:
        if col in SHARES:
            result.add(0, "flags-and-formats", "warning", "%s has no entry in the published data dictionary" % col)
    if "price_reduced_count" in data.header and "active_listing_count" in data.header:
        for rownum, row in rows:
            reduced, active = number(row["price_reduced_count"]), number(row["active_listing_count"])
            if reduced is not None and active is not None and reduced > active:
                result.add(rownum, "flags-and-formats", "warning", "price_reduced_count exceeds active_listing_count; it is a monthly event count, not a snapshot")
