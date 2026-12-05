# listing-inventory-check

Check synthetic housing inventory CSV files for counts, fractions, and quality flags.

[![Checks](https://github.com/bde-labs/listing-inventory-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/listing-inventory-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.9+, zero dependencies):

```sh
# Run without installing. Pass a file on your machine.
uvx --from git+https://github.com/bde-labs/listing-inventory-check listing-inventory-check --prev path/to/previous.csv path/to/current.csv

# Or install as a CLI command, then pass a local file
pipx install git+https://github.com/bde-labs/listing-inventory-check
listing-inventory-check --prev path/to/previous.csv path/to/current.csv

# Or clone the repository and run the module
git clone https://github.com/bde-labs/listing-inventory-check.git && cd listing-inventory-check
python3 -B -m listing_inventory_check --prev samples/county-clean-prev.csv samples/county-clean.csv
```

A clean run of `samples/county-clean.csv` ends with:

```
samples/county-clean.csv:0 flags-and-formats info: quality_flag flagged 0/2 rows (0.0%) [dictionary]
samples/county-clean.csv:0 flags-and-formats info: column active_listing_count formats: integer=2, float=0, blank=0, other=0 [dictionary]
samples/county-clean.csv:0 flags-and-formats info: column active_listing_count_mm formats: integer=0, float=2, blank=0, other=0 [dictionary]
samples/county-clean.csv:0 flags-and-formats info: column pending_listing_count formats: integer=2, float=0, blank=0, other=0 [dictionary]
samples/county-clean.csv:0 flags-and-formats info: column pending_ratio formats: integer=0, float=2, blank=0, other=0 [dictionary]
samples/county-clean.csv:0 flags-and-formats info: column pending_ratio_mm formats: integer=0, float=2, blank=0, other=0 [dictionary]
samples/county-clean.csv:0 flags-and-formats info: column total_listing_count formats: integer=2, float=0, blank=0, other=0 [dictionary]
samples/county-clean.csv:0 identities info: total_listing_count vs active+pending: exact=2, differ=0, skipped=0, max_diff=0 [dictionary]
samples/county-clean.csv:0 fractions info: the dictionary describes _mm and _yy columns as 'percentage change', while the file holds fractions (e.g., 0.0189 for 1.89%) and plain differences for ratio/share columns [dictionary]
summary: files=1 errors=0 warnings=0 infos=9 status=pass
```

This is an offline engineering demo using made-up rows and places. It is not price, rate, or market advice. The CSV layout is attributed to [Realtor.com Economic Research](https://www.realtor.com/research/data/); the vendor's data dictionary governs interpretation. The vendor reissues the full history each month, so findings apply to one vintage. Any real-file counts are observed in the October 2026 vintage on Dec 1, 2026; this project includes no real rows.

Run `bash check` to test. Check CSV files with:

```sh
python3 -B -m listing_inventory_check [--json] [--prev previous.csv] [--strict-total] current.csv
```

Use `-` once to read a target from standard input. The checker validates keys, month, flags and numeric formats; reports ratio and total identities; and checks monthly or yearly changes against a previous vintage. With `--prev`, a `_mm` or `_yy` column whose base column is missing from the current or previous file is an error, because the change cannot be recomputed. A CSV with a header but no data rows is invalid input (exit 2). Total mismatches are informational unless `--strict-total` is set. Exit status is 0 for no errors, 1 for findings with errors, and 2 for invalid input or arguments. Warnings do not fail the check.

## Contributing

Bug reports and sanitized fixtures are welcome. Open an [issue](https://github.com/bde-labs/listing-inventory-check/issues) or start a [discussion](https://github.com/bde-labs/listing-inventory-check/discussions). Run `bash check` from the repository root to verify all tests offline.
