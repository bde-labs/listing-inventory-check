from __future__ import annotations

from decimal import Decimal
from .models import DataFile, Result, Rows
from .parsing import number


def inspect(data: DataFile, result: Result, rows: Rows, strict_total: bool) -> None:
    if {"pending_ratio", "pending_listing_count", "active_listing_count"}.issubset(data.header):
        skipped = 0
        for rownum, row in rows:
            if row["pending_listing_count"] == "":
                skipped += 1
                continue
            pending, active, stated = (number(row[c]) for c in ("pending_listing_count", "active_listing_count", "pending_ratio"))
            if pending is None or active is None or stated is None:
                continue
            if active == 0:
                result.add(rownum, "identities", "warning", "pending_ratio cannot be recomputed when active_listing_count is zero")
                continue
            expected = pending / active
            diff = abs(stated - expected)
            if diff > Decimal("0.0005"):
                result.add(rownum, "identities", "warning", "pending_ratio %s differs from pending/active (%s) by %s (tolerance 0.0005)" % (row["pending_ratio"], format(expected, ".4f"), format(diff, ".5f")))
        if skipped:
            result.add(0, "identities", "info", "pending_ratio skipped %d rows with blank pending_listing_count" % skipped)
    if {"total_listing_count", "active_listing_count", "pending_listing_count"}.issubset(data.header):
        exact = differ = skipped = 0
        max_diff = Decimal(0)
        for rownum, row in rows:
            total, active, pending = (number(row[c]) for c in ("total_listing_count", "active_listing_count", "pending_listing_count"))
            if total is None or active is None or pending is None:
                skipped += 1
                continue
            diff = abs(total - (active + pending))
            max_diff = max(max_diff, diff)
            if diff == 0:
                exact += 1
            else:
                differ += 1
                if strict_total:
                    result.add(rownum, "identities", "error", "total_listing_count (%s) != active + pending (%s); difference %s" % (total, active + pending, diff))
        result.metrics["total_listing_count"] = {"exact": exact, "differ": differ, "skipped": skipped, "max_diff": str(max_diff)}
        result.add(0, "identities", "info", "total_listing_count vs active+pending: exact=%d, differ=%d, skipped=%d, max_diff=%s" % (exact, differ, skipped, max_diff))
