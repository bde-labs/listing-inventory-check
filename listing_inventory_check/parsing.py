from __future__ import annotations

import csv
import io
import re
from decimal import Decimal
from typing import Optional
from .models import DataFile

METADATA = {"month_date_yyyymm", "country", "state", "state_id", "cbsa_code", "cbsa_title", "county_fips", "county_name", "postal_code", "zip_name", "quality_flag"}
LEVELS = {"country": "country", "state": "state", "cbsa_code": "metro", "county_fips": "county", "postal_code": "zip"}
INTEGER = re.compile(r"^-?(?:0|[1-9][0-9]*)$")
FLOAT = re.compile(r"^-?(?:0|[1-9][0-9]*)\.[0-9]+$")


class InputError(Exception):
    pass


def classify(value: str) -> str:
    if value == "":
        return "blank"
    if INTEGER.fullmatch(value):
        return "integer"
    if FLOAT.fullmatch(value):
        return "float"
    return "other"


def number(value: str) -> Optional[Decimal]:
    return Decimal(value) if classify(value) in ("integer", "float") else None


def parse_csv(text: str, label: str, bom_decoded: bool = False) -> DataFile:
    try:
        if "\x00" in text:
            raise InputError(label + ": NUL byte in CSV")
        if not bom_decoded and text.startswith("\ufeff"):
            text = text[1:]
        reader = csv.reader(io.StringIO(text, newline=""), strict=True)
        rows = list(reader)
    except csv.Error as exc:
        raise InputError(label + ": malformed CSV: " + str(exc)) from exc
    if not rows or not rows[0] or all(not col for col in rows[0]):
        raise InputError(label + ": empty CSV or header")
    header = rows[0]
    if len(set(header)) != len(header):
        raise InputError(label + ": duplicate header column")
    if "month_date_yyyymm" not in header:
        raise InputError(label + ": missing month_date_yyyymm")
    index = header.index("month_date_yyyymm") + 1
    if index >= len(header) or header[index] not in LEVELS:
        raise InputError(label + ": missing or unsupported geographic level")
    key = header[index]
    # A record counts as data only if at least one cell is non-empty; blank
    # lines and delimiter-only or quoted-empty records do not.
    if not any(any(cell for cell in row) for row in rows[1:]):
        raise InputError(label + ": no data rows after the header")
    return DataFile(label, header, rows[1:], LEVELS[key], key)
