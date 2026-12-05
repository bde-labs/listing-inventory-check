from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from listing_inventory_check import check_csv_texts
from listing_inventory_check.parsing import InputError


def csv(rows, columns="county_fips,value", month="202610"):
    return "month_date_yyyymm," + columns + "\n" + "".join(month + "," + row + "\n" for row in rows)


def report(text, prev=None, strict=False):
    return check_csv_texts({"test.csv": text}, prev, strict)


def messages(result, severity=None):
    return [f["message"] for f in result["files"][0]["findings"] if severity is None or f["severity"] == severity]


def run(*args, input=None):
    return subprocess.run([sys.executable, "-B", "-m", "listing_inventory_check", *args], input=input, text=True, capture_output=True)


class ListingInventoryTests(unittest.TestCase):
    def test_clean_county_with_prev_exits_0(self):
        p = run("--prev", "samples/county-clean-prev.csv", "samples/county-clean.csv")
        self.assertEqual(p.returncode, 0); self.assertIn("errors=0 warnings=0 infos=9", p.stdout); self.assertIn("percentage change", p.stdout)

    def test_lost_leading_zero_zip_and_valid_zip(self):
        for key, errors in [("123", 1), ("00123", 0)]:
            r = report(csv([key + ",10"], "postal_code,value")); self.assertEqual(r["summary"]["errors"], errors)
            if errors: self.assertIn("leading zero lost", str(messages(r)))

    def test_lost_leading_zero_county_fips_and_cbsa_code(self):
        for col, key in [("county_fips", "9001"), ("cbsa_code", "9990"), ("county_fips", "9900A")]:
            r = report(csv([key + ",10"], col + ",value")); self.assertEqual(r["summary"]["errors"], 1)
            self.assertIn("leading zero lost" if key.isdigit() else "5-digit", str(messages(r)))

    def test_fraction_vs_percent_mm_error_and_pass(self):
        prev = csv(["99001,80"], month="202609")
        for value, errors in [("25.0", 1), ("0.25", 0), ("0.25051", 0), ("0.25052", 1)]:
            self.assertEqual(report(csv(["99001,100," + value], "county_fips,value,value_mm"), prev)["summary"]["errors"], errors)
        large = "1" + "0" * 400
        r = report(csv(["99001," + large + ",0"], "county_fips,value,value_mm"), csv(["99001,1"], month="202609"))
        expected = "9" * 400
        self.assertIn("fraction (current / previous - 1) " + expected + ".0000 by " + expected + ".00000", str(messages(r, "error")))

    def test_difference_change_mm_for_ratio_and_shares(self):
        cols = "county_fips,pending_ratio,pending_ratio_mm,price_increased_share,price_increased_share_mm,price_reduced_share,price_reduced_share_mm"
        prev = csv(["99001,0,0,0,0,0,0"], cols, "202609")
        for change, errors in [("0.2", 0), ("0.21", 3)]:
            r = report(csv(["99001,0.2," + change + ",0.2," + change + ",0.2," + change], cols), prev)
            self.assertEqual(r["summary"]["errors"], errors)

    def test_yy_columns_with_12_month_prev_and_dec_jan_rollover(self):
        for current, previous, suffix, errors in [("202610", "202510", "yy", 0), ("202601", "202512", "mm", 0), ("202610", "202608", "mm", 1)]:
            r = report(csv(["99001,100,0.25"], "county_fips,value,value_" + suffix, current), csv(["99001,80"], month=previous))
            self.assertEqual(r["summary"]["errors"], errors)
        bad_yy = report(csv(["99001,100,0.50"], "county_fips,value,value_yy", "202610"), csv(["99001,80"], month="202510"))
        self.assertEqual(bad_yy["summary"]["errors"], 1)
        self.assertTrue(any(f["check"] == "fractions" and f["severity"] == "error" for f in bad_yy["files"][0]["findings"]))

    def test_fractions_without_prev_and_zero_previous_error(self):
        cur = csv(["99001,10,0.1"], "county_fips,value,value_mm")
        self.assertIn("--prev not provided", str(messages(report(cur))))
        prev = csv(["99001,0"], month="202609")
        self.assertEqual(report(cur, prev)["summary"]["errors"], 1)
        self.assertEqual(report(cur.replace("0.1", ""), prev)["summary"]["errors"], 0)

    def test_change_column_without_recomputable_base_is_error(self):
        prev = csv(["99001,80"], month="202609")
        # Base column missing from the current file: value_mm=999 cannot be checked.
        r = report(csv(["99001,999"], "county_fips,value_mm"), prev)
        self.assertEqual(r["summary"]["errors"], 1)
        self.assertIn("value_mm cannot be recomputed: base column value is missing from the current file", messages(r, "error"))
        # Base column missing from the previous file.
        r = report(csv(["99001,100,999"], "county_fips,value,value_mm"), csv(["99001,80"], "county_fips,other", "202609"))
        self.assertIn("value_mm cannot be recomputed: base column value is missing from the previous file", messages(r, "error"))
        # Missing from both files.
        r = report(csv(["99001,999"], "county_fips,value_mm"), csv(["99001,80"], "county_fips,other", "202609"))
        self.assertIn("value_mm cannot be recomputed: base column value is missing from the current and previous file", messages(r, "error"))
        # Columns for the other suffix are skipped, not errors; no --prev stays informational.
        r = report(csv(["99001,999"], "county_fips,value_yy"), prev)
        self.assertEqual(r["summary"]["errors"], 0)
        self.assertEqual(report(csv(["99001,999"], "county_fips,value_mm"))["summary"]["errors"], 0)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "prev.csv")
            with open(path, "w", encoding="utf-8") as fh: fh.write("month_date_yyyymm,county_fips,pending_ratio\n202609,99001,0.25\n202609,99002,0.25\n")
            p = run("--prev", path, "samples/county-clean.csv")
        self.assertEqual(p.returncode, 1); self.assertIn("active_listing_count_mm cannot be recomputed", p.stdout)

    def test_header_only_csv_exits_2(self):
        for text in ["month_date_yyyymm,county_fips,value\n", "month_date_yyyymm,county_fips,value", "month_date_yyyymm,county_fips,value\n\n\n", "month_date_yyyymm,county_fips,value\n,,\n", "month_date_yyyymm,county_fips,value\n\"\",\"\",\"\"\n,,\n"]:
            with self.assertRaises(InputError) as ctx: report(text)
            self.assertIn("no data rows", str(ctx.exception))
            p = run("-", input=text); self.assertEqual(p.returncode, 2); self.assertEqual(p.stdout, ""); self.assertIn("no data rows", p.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "prev.csv")
            with open(path, "w", encoding="utf-8") as fh: fh.write("month_date_yyyymm,county_fips,active_listing_count\n")
            p = run("--prev", path, "samples/county-clean.csv")
        self.assertEqual(p.returncode, 2); self.assertIn("no data rows", p.stderr)
        # One real data row next to empty records is still a file with data.
        self.assertEqual(report("month_date_yyyymm,county_fips,value\n,,\n202610,99001,10\n")["files"][0]["rows"], 2)

    def test_prev_duplicate_keys_or_bad_month_errors(self):
        cur = csv(["99001,10,0.1"], "county_fips,value,value_mm")
        for prev in [csv(["99001,9", "99001,9"], month="202609"), csv(["99001,9"], month="202609") + "202608,99002,9\n"]:
            self.assertEqual(report(cur, prev)["summary"]["errors"], 1)

    def test_total_identity_default_info_and_strict_total_error(self):
        p = run("samples/county-total-diff.csv"); self.assertEqual(p.returncode, 0); self.assertIn("exact=0, differ=1, skipped=0, max_diff=2", p.stdout)
        self.assertEqual(run("--strict-total", "samples/county-total-diff.csv").returncode, 1)
        large = "10000000000000000000000000001"
        cols = "county_fips,active_listing_count,pending_listing_count,total_listing_count"
        r = report(csv(["99001," + large + ",0," + large], cols), strict=True)
        self.assertEqual(r["summary"]["errors"], 0)
        self.assertIn("exact=1, differ=0, skipped=0, max_diff=0", str(messages(r)))

    def test_pending_ratio_warning_clean_boundary_and_blank_skip(self):
        cols = "county_fips,active_listing_count,pending_listing_count,pending_ratio"
        for row, warnings in [("99001,7,1,0.0714", 1), ("99001,7,1,0.1429", 0), ("99001,10,1,0.1005", 0), ("99001,10,1,0.10051", 1), ("99001,0,1,0.1", 1)]:
            self.assertEqual(report(csv([row], cols))["summary"]["warnings"], warnings)
        self.assertIn("skipped 1", str(messages(report(csv(["99001,10,,0.1"], cols)))))
        large = "1" + "0" * 400
        r = report(csv(["99001,1," + large + ",0"], cols))
        self.assertIn("pending/active (" + large + ".0000) by " + large + ".00000", str(messages(r, "warning")))

    def test_quality_flag_rate_boundary_and_invalid_value(self):
        cols = "county_fips,quality_flag"
        for n, flags, warning in [(10, 3, 1), (8, 2, 0)]:
            r = report(csv(["%05d,%d" % (99000 + i, i < flags) for i in range(n)], cols)); self.assertEqual(r["summary"]["warnings"], warning)
            self.assertIn("%d/%d rows (%.1f%%)" % (flags, n, 100 * flags / n), str(messages(r, "info")))
            self.assertEqual(any("the dictionary calls the flag rare" in m for m in messages(r, "warning")), bool(warning))
        for flag in ("2", "0.0", ""):
            self.assertEqual(report(csv(["99001," + flag], cols))["summary"]["errors"], 1)

    def test_mixed_integer_float_formats_and_invalid_other_cells(self):
        self.assertEqual(report(csv(["99001,10", "99002,10.0"]))["summary"]["warnings"], 1)
        for value in ("NaN", "1e3", '"1,000"', " 10 ", "01"):
            cols = "county_fips,active_listing_count,pending_listing_count,pending_ratio,total_listing_count,active_listing_count_mm"
            prev = csv(["99001,10"], "county_fips,active_listing_count", "202609")
            r = report(csv(["99001," + value + ",1,0.1,11,0.0"], cols), prev, strict=True)
            self.assertEqual(r["summary"]["errors"], 1)
            self.assertIn("invalid numeric value", str(messages(r, "error")))
            self.assertIn("skipped=1", str(messages(r, "info")))

    def test_empty_cbsa_key_warning_and_exclusion(self):
        p = run("samples/metro-empty-key.csv"); self.assertEqual(p.returncode, 0); self.assertIn("empty cbsa_code key carrying active_listing_count", p.stdout)
        cols = "cbsa_code,state_id,quality_flag,active_listing_count,pending_listing_count,pending_ratio,total_listing_count,price_reduced_count,active_listing_count_mm"
        current = csv(["99990,TS,0,10,1,0.1,11,1,0.0", ",,,500,NaN,9,1,999,1.0"], cols)
        prev = csv(["99990,10", ",bad", ",bad"], "cbsa_code,active_listing_count", "202609")
        r = report(current, prev, strict=True)
        self.assertEqual(r["summary"]["errors"], 0)
        self.assertEqual(r["summary"]["warnings"], 1)
        self.assertEqual(r["files"][0]["empty_key_rows"], 1)
        self.assertIn("quality_flag flagged 0/1 rows", str(messages(r)))
        self.assertIn("column active_listing_count formats: integer=1, float=0, blank=0, other=0", str(messages(r)))
        self.assertIn("exact=1, differ=0, skipped=0", str(messages(r)))

    def test_undocumented_share_columns_and_event_vs_snapshot_warning(self):
        p = run("samples/formats-shares.csv"); self.assertEqual(p.returncode, 0); self.assertIn("no entry in the published data dictionary", p.stdout); self.assertIn("monthly event count", p.stdout)

    def test_duplicate_key_and_month_mismatch_and_ragged_row(self):
        for text in [csv(["99001,1", "99001,2"]), csv(["99001,1"]) + "202609,99002,2\n", csv(["99001,1"], month="202613"), csv(["99001"])]:
            self.assertGreater(report(text)["summary"]["errors"], 0)

    def test_all_five_levels_detected_and_state_id_validated(self):
        for col, key, level in [("country", "Testland", "country"), ("state", "Sampleton", "state"), ("cbsa_code", "99990", "metro"), ("county_fips", "99001", "county"), ("postal_code", "00123", "zip")]:
            r = report(csv([key + ",TS"], col + ",state_id")); self.assertEqual(r["files"][0]["level"], level); self.assertEqual(r["summary"]["errors"], 0)
        self.assertEqual(report(csv(["Sampleton,T"], "state,state_id"))["summary"]["errors"], 1)

    def test_json_output_and_multi_file_run(self):
        p = run("--json", "samples/zip-valid.csv", "samples/county-clean.csv"); obj = json.loads(p.stdout)
        self.assertEqual(p.returncode, 0); self.assertEqual(obj["summary"]["files"], 2); self.assertIn("metrics", obj["files"][0]); self.assertIn("findings", obj["files"][0])

    def test_stdin_dash_and_utf8_bom_support(self):
        p = run("-", input="\ufeff" + csv(["99001,10"])); self.assertEqual(p.returncode, 0); self.assertIn("<stdin>", p.stdout)
        p = run("-", input="\ufeff\ufeff" + csv(["99001,10"])); self.assertEqual(p.returncode, 2); self.assertEqual(p.stdout, ""); self.assertIn("missing month_date_yyyymm", p.stderr)
        with self.assertRaises(InputError):
            report("\ufeff\ufeff" + csv(["99001,10"]))
        p = run("samples/double-bom.csv"); self.assertEqual(p.returncode, 2); self.assertEqual(p.stdout, ""); self.assertIn("missing month_date_yyyymm", p.stderr)
        self.assertEqual(run("-", "-", input="").returncode, 2)
        bad_utf8 = subprocess.run([sys.executable, "-B", "-m", "listing_inventory_check", "-"], input=b"month_date_yyyymm,county_fips,value\n202610,99001,\xff\n", capture_output=True)
        self.assertEqual(bad_utf8.returncode, 2)
        self.assertEqual(bad_utf8.stdout, b"")
        self.assertTrue(bad_utf8.stderr)

    def test_missing_month_column_exits_2(self):
        p = run("samples/missing-month.csv"); self.assertEqual(p.returncode, 2); self.assertEqual(p.stdout, ""); self.assertIn("month_date_yyyymm", p.stderr)

    def test_unsupported_level_duplicate_header_empty_and_nul_csv_exit_2(self):
        for text in ["month_date_yyyymm,unknown\n", "month_date_yyyymm,county_fips,county_fips\n", "", "month_date_yyyymm,county_fips\n202610,99001\x00\n"]:
            p = run("-", input=text); self.assertEqual(p.returncode, 2); self.assertEqual(p.stdout, "")

    def test_unreadable_file_and_prev_level_mismatch_exit_2(self):
        for args in [("missing.csv",), ("--prev", "missing.csv", "samples/zip-valid.csv"), ("--prev", "samples/county-clean-prev.csv", "samples/zip-valid.csv")]:
            p = run(*args); self.assertEqual(p.returncode, 2); self.assertEqual(p.stdout, "")

    def test_cli_missing_required_file_arg_and_missing_prev_value_exit_2(self):
        for args in [(), ("--prev",), ("--unknown",), ("--js", "samples/zip-valid.csv")]:
            self.assertEqual(run(*args).returncode, 2)

    def test_committed_samples_via_cli_subprocess(self):
        for name, code, line in [("zip-lost-zero.csv", 1, "leading zero lost"), ("zip-valid.csv", 0, "status=pass"), ("zip-ratio-warn.csv", 0, "0.1429"), ("duplicate-key.csv", 1, "duplicate key"), ("flags-invalid.csv", 1, "invalid quality_flag")]:
            p = run("samples/" + name); self.assertEqual(p.returncode, code); self.assertIn(line, p.stdout)
        p = run("--prev", "samples/county-clean-prev.csv", "samples/county-percent-error.csv"); self.assertEqual(p.returncode, 1); self.assertIn("24.75000", p.stdout)
        self.assertFalse([os.path.join(root, name) for root, dirs, files in os.walk(".") if not (dirs.__setitem__(slice(None), [d for d in dirs if d != ".git"]) or False) for name in dirs + files if name == "__pycache__" or name.endswith(".pyc")])

    @staticmethod
    def _iter_project_files(base="."):
        skip_dirs = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".venv", "venv"}
        base_abs = os.path.abspath(base)
        for root, dirs, files in os.walk(base):
            is_root = os.path.abspath(root) == base_abs
            dirs[:] = sorted(d for d in dirs if d not in skip_dirs and not (is_root and d == ".github"))
            for name in sorted(files):
                yield os.path.join(root, name)

    def test_no_forbidden_public_export_strings_in_project(self):
        with open("README.md", encoding="utf-8") as f: text = f.read()
        for phrase in ("Realtor.com Economic Research", "observed in the October 2026 vintage on Dec 1, 2026", "reissues the full history each month", "not price, rate, or market advice"):
            self.assertIn(phrase, text)
        forbidden = ["big" + "degenenergy", "software" + "-factory", "@superficial" + "SI", "codex" + "-local", "rusty" + "-prod-codex", "indexer" + "-v3", "/home/" + "factory"]
        for path in self._iter_project_files("."):
            with open(path, encoding="utf-8") as stream:
                contents = stream.read()
            for phrase in forbidden:
                self.assertNotIn(phrase, contents)

    def test_export_string_scan_skips_git_and_root_github_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".git", "objects", "pack"))
            with open(os.path.join(tmp, ".git", "index"), "wb") as f:
                f.write(b"\xff\xfe\x00DIRC")
            os.makedirs(os.path.join(tmp, ".github", "workflows"))
            with open(os.path.join(tmp, ".github", "CODEOWNERS"), "w", encoding="utf-8") as f:
                f.write("* @owner\n")
            os.makedirs(os.path.join(tmp, "nested", ".github"))
            nested_file = os.path.join(tmp, "nested", ".github", "note.txt")
            with open(nested_file, "w", encoding="utf-8") as f:
                f.write("checked\n")
            with open(os.path.join(tmp, "README.md"), "w", encoding="utf-8") as f:
                f.write("clean\n")
            paths = list(self._iter_project_files(tmp))
            self.assertEqual(paths, [os.path.join(tmp, "README.md"), nested_file])


if __name__ == "__main__":
    unittest.main()
