from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Tuple

Rows = List[Tuple[int, Dict[str, str]]]


@dataclass
class Finding:
    row: int
    check: str
    severity: str
    message: str
    source: str = "dictionary"


@dataclass
class DataFile:
    file: str
    header: List[str]
    rows: List[List[str]]
    level: str
    key: str


@dataclass
class Result:
    file: str
    level: str
    rows: int
    empty_key_rows: int = 0
    findings: List[Finding] = field(default_factory=list)
    metrics: Dict[str, object] = field(default_factory=dict)

    def add(self, row: int, check: str, severity: str, message: str) -> None:
        self.findings.append(Finding(row, check, severity, message))
