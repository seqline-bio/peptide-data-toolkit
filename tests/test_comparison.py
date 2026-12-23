"""Fictional document revisions with explicit before/after provenance."""
from copy import deepcopy
import json
import unittest

from peptide_data_toolkit import compare, export_records, load_records


BASE = dict(issuer="Atlas Example", report_number="R-01", product_name="Aster", lot_id="0007",
            revision="01", test_date="2025-02-01")
SECOND = dict(BASE, report_number="R-02", lot_id="0008")
WATER = dict(test_item="Water", reported_result="2.10%", acceptance_criteria="NMT 3%")
COLOR = dict(test_item="Color", reported_result="White")


class ComparisonTests(unittest.TestCase):
    def test_changed_fields_include_both_sources_and_exact_values(self):
        a = dict(BASE, _source="earlier.csv", _row=7, note=" old ", _private="hidden")
        b = dict(BASE, _source="later.csv", _row=3, revision="02", document="B", note="")
        unchanged = [deepcopy(a), deepcopy(b)]
        changes = compare([a], [b])
        self.assertEqual([a, b], unchanged)
        self.assertEqual([(f["field"], f["before_value"], f["after_value"]) for f in changes],
                         [("document", "", "B"), ("note", " old ", ""), ("revision", "01", "02")])
        for f in changes:
            self.assertEqual((f["change_type"], f["match_basis"], f["side"]), ("changed", "report", "later"))
            self.assertEqual((f["previous_source"], f["previous_row"]), ("earlier.csv", 7))
            self.assertEqual((f["source"], f["row"]), ("later.csv", 3))
            self.assertEqual((f["before_revision"], f["after_revision"]), ("01", "02"))
            self.assertEqual((f["before_report"], f["after_report"]), ("R-01", "R-01"))
            self.assertEqual((f["before_lot"], f["after_lot"]), ("0007", "0007"))
        self.assertNotIn(b"hidden", export_records(changes, "json"))

    def test_only_revision_and_lot_fallback(self):
        finding, = compare([BASE], [dict(BASE, revision="0")])
        self.assertEqual((finding["change_type"], finding["code"]), ("changed", "REVISION_CHANGED"))
        self.assertEqual((finding["before_value"], finding["after_value"]), ("01", "0"))
        finding, = compare([BASE], [dict(BASE, report_number="R-03")])
        self.assertEqual((finding["match_basis"], finding["field"]), ("lot", "report_number"))
        self.assertEqual((finding["before_report"], finding["after_report"]), ("R-01", "R-03"))

    def test_one_sided_rows_are_directional(self):
        later, earlier = compare([BASE], [SECOND])
        for finding in (later, earlier):
            self.assertEqual((finding["code"], finding["match_basis"]), ("NO_MATCH", ""))
            self.assertNotIn("previous_row", finding)
        self.assertEqual((later["change_type"], later["side"], later["source"]), ("later_only", "later", "B"))
        self.assertEqual((earlier["change_type"], earlier["side"], earlier["source"]), ("earlier_only", "earlier", "A"))
        self.assertEqual((later["before_lot"], later["after_lot"]), ("", "0008"))
        self.assertEqual((earlier["before_report"], earlier["after_report"]), ("R-01", ""))

    def test_unchanged_and_missing_evidence(self):
        same, = compare([BASE], [BASE])
        self.assertEqual((same["change_type"], same["before_value"], same["after_value"]), ("unchanged", "", ""))
        bare = dict(BASE, revision="", test_date="")
        f, = compare([bare], [bare])
        self.assertEqual((f["change_type"], f["code"]), ("unresolved", "INSUFFICIENT_EVIDENCE"))

    def test_identity_errors_stop_result_comparison(self):
        newer = dict(BASE, product_name="Cedar", lot_id="0008", test_date="2025-03-04", source_type="lab")
        findings = compare([BASE], [newer])
        self.assertEqual([f["field"] for f in findings], ["lot_id", "product_name", "source_type"])
        self.assertEqual([f["code"] for f in findings], ["IDENTITY_CHANGED", "IDENTITY_CHANGED", "SOURCE_CHANGED"])
        self.assertTrue(all(f["change_type"] == "changed" for f in findings))
        self.assertEqual((findings[0]["before_value"], findings[0]["after_value"]), ("0007", "0008"))

    def test_incomplete_or_duplicate_keys_are_unresolved_in_both_directions(self):
        for records in ([BASE, BASE], [dict(BASE, issuer="")], [dict(BASE, issuer="", lot_id="99")],
                        [dict(BASE, issuer="", report_number="R-99")], [dict(BASE, test_item="Water")],
                        [dict(BASE, report_number="", product_name="")], [{}]):
            for old, new in (([BASE], records), (records, [BASE])):
                with self.subTest(old=old, new=new):
                    findings = compare(old, new)
                    self.assertEqual(len(findings), len(old) + len(new))
                    self.assertTrue(all(f["change_type"] == "unresolved" and not f["match_basis"] for f in findings))
        duplicates = compare([BASE, BASE], [])
        self.assertEqual([f["change_type"] for f in duplicates], ["unresolved", "unresolved"])

    def test_fallback_never_consumes_a_reserved_report_key(self):
        fallback = dict(BASE, report_number="R-03")
        for order in ([BASE, fallback], [fallback, BASE]):
            for old, new in (([BASE], order), (order, [BASE])):
                with self.subTest(old=old, new=new):
                    findings = compare(old, new)
                    self.assertCountEqual([(f["change_type"], f["match_basis"]) for f in findings],
                                          [("unchanged", "report"), ("unresolved", "")])

    def test_multiple_rows_of_one_report_keep_test_item_identity(self):
        left = [dict(BASE, **WATER), dict(BASE, **COLOR)]
        findings = compare(left, left[::-1])
        self.assertEqual([(f["change_type"], f["test_item"], f["previous_row"]) for f in findings],
                         [("unchanged", "Color", 2), ("unchanged", "Water", 1)])

    def test_impurity_is_not_a_purity_method_field(self):
        old = dict(BASE, test_item="Impurity A", reported_result="1%")
        f, = compare([old], [dict(old, reported_result="2%")])
        self.assertEqual((f["code"], f["field"]), ("FIELD_CHANGED", "reported_result"))

    def test_expanded_result_is_bounded_before_export(self):
        old = dict(BASE, report_number="X" * 100_000)
        newer = dict(old, **{f"column{i}": "added" for i in range(180)})
        with self.assertRaisesRegex(ValueError, "32 MiB"):
            compare([old], [newer])


class NestedComparisonTests(unittest.TestCase):
    def test_order_and_whitespace_do_not_count_as_a_change(self):
        left = dict(BASE, report_tests=json.dumps([WATER, COLOR], indent=2))
        right = dict(BASE, report_tests=[COLOR, dict(WATER, test_item=" WATER ")])
        f, = compare([left], [right])
        self.assertEqual(f["change_type"], "unchanged")

    def test_differences_use_the_later_index_and_preserve_precision(self):
        old = dict(BASE, report_tests=[WATER, COLOR])
        new = dict(BASE, report_tests=[COLOR, dict(WATER, reported_result="2.1%", unit="%")])
        inputs = [load_records(json.dumps([row]).encode(), name)
                  for row, name in ((old, "v1.json"), (new, "v2.json"))]
        result, unit = compare(*inputs)
        self.assertEqual((result["change_type"], result["test_item"]), ("changed", "Water"))
        self.assertEqual(result["field"], "report_tests[1].reported_result")
        self.assertEqual((result["before_value"], result["after_value"]), ("2.10%", "2.1%"))
        self.assertEqual((unit["field"], unit["before_value"], unit["after_value"]),
                         ("report_tests[1].unit", "", "%"))
        self.assertEqual((unit["previous_source"], unit["source"]), ("v1.json", "v2.json"))

    def test_added_and_removed_tests_are_changes_in_a_paired_report(self):
        old = dict(BASE, report_tests=[WATER])
        new = dict(BASE, report_tests=[COLOR])
        added, removed = compare([old], [new])
        self.assertEqual((added["code"], added["before_value"], added["after_value"]), ("TEST_ADDED", "", "Color"))
        self.assertEqual((removed["code"], removed["before_value"], removed["after_value"]),
                         ("TEST_REMOVED", "Water", ""))
        self.assertEqual({added["change_type"], removed["change_type"]}, {"changed"})

    def test_ambiguous_tests_do_not_hide_unique_differences(self):
        old = dict(BASE, report_tests=[WATER, COLOR, dict(WATER, test_item="water")])
        new = dict(BASE, report_tests=[WATER, dict(COLOR, reported_result="Blue")])
        differences = compare([old], [new])
        self.assertEqual([(f["code"], f["change_type"]) for f in differences],
                         [("FIELD_CHANGED", "changed"), ("AMBIGUOUS_MATCH", "unresolved")])

    def test_malformed_tables_cannot_be_marked_unchanged(self):
        for raw in ("{}", "[]", "not-json", "[2]", [{}], [{"test_item": " "}], [dict(WATER, report_tests="[]")],
                    '[{"test_item":"a","test_item":"b"}]', [{"test_item": "a", "value": []}]):
            with self.subTest(raw=raw):
                row = dict(BASE, report_tests=raw)
                f, = compare([row], [row])
                self.assertEqual((f["change_type"], f["code"]), ("unresolved", "INVALID_TESTS"))

    def test_unverified_purity_methods_block_result_differences(self):
        old = dict(BASE, report_tests=[dict(test_item="Purity", reported_result="99%")])
        new = dict(BASE, report_tests=[dict(test_item="Purity", reported_result="98%")])
        for a, b in [("", ""), ("unknown", "UNKNOWN"), ("A", "B")]:
            with self.subTest(a=a, b=b):
                left = dict(BASE, report_tests=[dict(old["report_tests"][0], purity_method=a)])
                right = dict(BASE, report_tests=[dict(new["report_tests"][0], purity_method=b)])
                f, = compare([left], [right])
                self.assertEqual((f["change_type"], f["code"]), ("unresolved", "METHOD_UNKNOWN"))
                self.assertEqual((f["before_value"], f["after_value"]), (a, b))
        f, = compare([dict(old, purity_method="M")], [dict(new, purity_method="M")])
        self.assertEqual((f["change_type"], f["code"]), ("changed", "FIELD_CHANGED"))

    def test_limits_include_unmatched_inputs(self):
        for table in ([WATER] * 257, " " * 262145):
            with self.assertRaisesRegex(ValueError, "Split report_tests"):
                compare([dict(BASE, report_tests=table)], [])
        with self.assertRaisesRegex(ValueError, "20,000"):
            compare([], [dict(BASE, report_tests=[WATER] * 256)] * 79)
