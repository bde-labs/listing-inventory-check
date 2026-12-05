from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional
from .checker import check_files
from .models import DataFile
from .parsing import InputError, parse_csv


def read_file(path: str) -> DataFile:
    try:
        if path == "-":
            return parse_csv(sys.stdin.buffer.read().decode("utf-8-sig"), "<stdin>", bom_decoded=True)
        with open(path, encoding="utf-8-sig", newline="") as stream:
            return parse_csv(stream.read(), path, bom_decoded=True)
    except (OSError, UnicodeError) as exc:
        raise InputError("%s: %s" % (path, exc)) from exc


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Check synthetic housing inventory CSV files offline.", allow_abbrev=False)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--prev")
    parser.add_argument("--strict-total", action="store_true")
    parser.add_argument("files", nargs="+")
    args = parser.parse_args(argv)
    try:
        if args.files.count("-") > 1 or args.prev == "-":
            raise InputError("stdin may be used once as a target and not as --prev")
        previous = read_file(args.prev) if args.prev else None
        files = [read_file(path) for path in args.files]
        report = check_files(files, previous, args.strict_total)
    except InputError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report))
    else:
        for result in report["files"]:
            for finding in result["findings"]:
                print("%s:%d %s %s: %s [dictionary]" % (result["file"], finding["row"], finding["check"], finding["severity"], finding["message"]))
        print("summary: files={files} errors={errors} warnings={warnings} infos={infos} status={status}".format(**report["summary"]))
    return 1 if report["summary"]["errors"] else 0


def main_cli() -> int:
    return main(sys.argv[1:])
