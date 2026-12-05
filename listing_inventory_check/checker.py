from __future__ import annotations

from dataclasses import asdict
from decimal import localcontext
from typing import Dict, List, Mapping, Optional
from .models import DataFile, Result
from .parsing import InputError, parse_csv
from . import rules_keys, rules_flags, rules_identities, rules_fractions


def check_files(files: List[DataFile], previous: Optional[DataFile] = None, strict_total: bool = False) -> Dict[str, object]:
    # Allow enough digits for exact addition and subtraction, plus guard digits
    # for division and comparison with the specified tolerances.
    inputs = files + ([previous] if previous is not None else [])
    longest = max((len(cell) for data in inputs for row in data.rows for cell in row), default=0)
    with localcontext() as context:
        context.prec = max(28, longest * 4 + 32)
        return _check_files(files, previous, strict_total)


def _check_files(files: List[DataFile], previous: Optional[DataFile], strict_total: bool) -> Dict[str, object]:
    if previous and any(data.level != previous.level for data in files):
        raise InputError("--prev geographic level differs from target")
    prev_rows, prev_month, prev_duplicate = [], "", False
    if previous:
        prev_result = Result(previous.file, previous.level, len(previous.rows))
        prev_rows, prev_month, prev_duplicate = rules_keys.inspect(previous, prev_result)
    results = []
    for data in files:
        result = Result(data.file, data.level, len(data.rows))
        rows, month, _ = rules_keys.inspect(data, result)
        rules_flags.inspect(data, result, rows)
        rules_identities.inspect(data, result, rows, strict_total)
        rules_fractions.inspect(data, result, rows, month, previous, prev_rows, prev_month, prev_duplicate)
        results.append(result)
    counts = {severity: sum(f.severity == severity for result in results for f in result.findings) for severity in ("error", "warning", "info")}
    summary = {"files": len(results), "errors": counts["error"], "warnings": counts["warning"], "infos": counts["info"], "status": "fail" if counts["error"] else "pass"}
    return {"files": [asdict(result) for result in results], "summary": summary}


def check_csv_texts(texts: Mapping[str, str], prev_text: Optional[str] = None, strict_total: bool = False) -> Dict[str, object]:
    """Check a mapping of display names to CSV strings, entirely in memory."""
    files = [parse_csv(text, name) for name, text in texts.items()]
    previous = parse_csv(prev_text, "<prev>") if prev_text is not None else None
    return check_files(files, previous, strict_total)
