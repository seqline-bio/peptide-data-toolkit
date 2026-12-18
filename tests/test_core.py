"""Examples of document-level checks using invented records only."""

from copy import deepcopy
import json
import unittest

from peptide_data_toolkit.core import check, compare, trace


BASE = dict(manufacturer="Issuer A", report_number="R-1", product_name="Item A", lot_id="007", test_date="2025-01-01")
RECEIPT = dict(label_lot="007", coa_lot="007", packing_list_lot="007")


def codes(findings):
    return [item["code"] for item in findings]


def run_check(**kwargs):
    return check([{**BASE, **kwargs}])


class TestReview(unittest.TestCase):
    def test_dates(self):
        data = dict(manufacture_date="2024-02-29", test_date="2024-02-29", expiry_date="2025-02-28")
        self.assertEqual(codes(run_check(**data)), ["CONSISTENT"])
        self.assertIn("DATE_ORDER", codes(run_check(**data, issue_date="2024-02-28")))
        self.assertIn("INVALID_DATE", codes(run_check(**data, retest_date="2025-02-29")))

    def test_scoping(self):
        rows = [dict(BASE, test_item=test, acceptance_criteria=">0", reported_result="1")
                for test in ("Test 1", "Test 2")]
        rows.extend([dict(BASE, revision="2"), dict(BASE, manufacturer="Other", lot_id="002")])
        self.assertEqual(codes(check(rows)), ["CONSISTENT"] * 4)
        self.assertIn("DUPLICATE_REPORT", codes(check([BASE, BASE])))
        self.assertIn("REPORT_CONFLICT", codes(check([BASE, dict(BASE, lot_id="8")])))

    def test_identifiers_without_evidence(self):
        row = dict(BASE, test_date="")
        self.assertEqual(codes(check([row])), ["INSUFFICIENT_EVIDENCE"])
        self.assertEqual(codes(compare([row], [row])), ["INSUFFICIENT_EVIDENCE"])
        self.assertEqual(codes(check([dict(row, lot_id="")])), ["MISSING_FIELD"])

    def test_sparse_groups_and_product_case(self):
        rows = [dict(BASE, lot_id="", product_name=""), BASE,
                dict(BASE, lot_id="7", product_name="item a")]
        conflicts = [f for f in check(rows) if f["code"] == "REPORT_CONFLICT"]
        self.assertEqual([(f["row"], f["field"]) for f in conflicts], [(3, "lot_id")])

    def test_adverse_outcomes(self):
        for criteria, value in (("N/A", ""), ("Not applicable", "N/A"), ("See file", "ND")):
            result = run_check(acceptance_criteria=criteria, reported_result=value, outcome="FAIL")
            self.assertEqual(codes(result), ["ADVERSE_OUTCOME"])

    def test_partial_content(self):
        for missing in ("labeled_amount_mg", "net_content_mg", "content_pct"):
            data = dict(labeled_amount_mg="5", net_content_mg="5", content_pct="100", content_basis="label")
            del data[missing]
            result = run_check(**data)
            self.assertEqual(codes(result), ["MISSING_FIELD"])
            self.assertEqual(result[0]["field"], missing)

    def test_large_or_ambiguous_tables(self):
        duplicate = '[{"acceptance_criteria":"<=1","reported_result":"2","reported_result":"1"}]'
        self.assertEqual(codes(run_check(report_tests=duplicate)), ["INVALID_TESTS"])
        for raw in ([{}] * 257, " " * 262145):
            with self.assertRaisesRegex(ValueError, "Split report_tests"):
                run_check(report_tests=raw)

    def test_limits(self):
        for criterion, result, expected in (
            ("NLT 98%", "98.00%", "CONSISTENT"), ("≤ 12 ppm", "12.1 ppm", "OUTSIDE_CRITERION"),
            ("<2", "2", "OUTSIDE_CRITERION"), (">=3", "3", "CONSISTENT"),
            ("10.0±0.1 Da", "10.10Da", "CONSISTENT"), ("10.0±0.1 Da", "9.89Da", "OUTSIDE_CRITERION"),
            ("5–9 mg/vial", "8 mg/vial", "CONSISTENT"), ("5–9 mg/vial", "8 mg", "NOT_COMPARABLE"),
            ("5%-10%", "11%", "OUTSIDE_CRITERION"), ("NMT 3 ppm", "1pm", "NOT_COMPARABLE"),
            ("NMT 3 ppm", "ND", "NOT_COMPARABLE"), ("5–3", "3", "NOT_COMPARABLE"),
            ("NMT 3%", "<2%", "NOT_COMPARABLE"), ("NMT 3%", "2", "NOT_COMPARABLE"),
            ("3", "1e1000", "NOT_COMPARABLE"), ("", "Suitable", "NOT_COMPARABLE"),
        ):
            with self.subTest(criterion=criterion, result=result):
                self.assertEqual(codes(run_check(acceptance_criteria=criterion, reported_result=result)), [expected])
        self.assertEqual(codes(run_check(unit="pm")), ["UNKNOWN_UNIT"])
        self.assertEqual(codes(run_check(acceptance_criteria="<=1", reported_result="1", unit="ppm",
                                         outcome="fail")), ["OUTCOME_MISMATCH"])

    def test_percentages_and_basis(self):
        data = dict(labeled_amount_mg="5", net_content_mg="5.094", content_pct="101.9%", content_basis="label")
        self.assertEqual(codes(run_check(**data)), ["CONSISTENT"])
        self.assertEqual(codes(run_check(**dict(data, net_content_mg="4.5"))), ["CONTENT_MISMATCH"])
        self.assertEqual(codes(run_check(**dict(data, content_basis="other"))), ["CONTENT_BASIS"])
        self.assertIn("INVALID_AMOUNT", codes(run_check(**dict(data, labeled_amount_mg="0"))))
        self.assertIn("INVALID_PERCENTAGE", codes(run_check(hplc_peak_area_pct="100.1")))
        self.assertIn("METHOD_UNKNOWN", codes(run_check(purity_percent="99.5")))

    def test_independent_nested_findings(self):
        records = [
            dict(test_item="Color", acceptance_criteria="Pale", reported_result="White"),
            dict(test_item="Water", acceptance_criteria="≤4%", reported_result="3%"),
            dict(test_item="Traces", acceptance_criteria="NMT 10 ppm", reported_result="ND"),
        ]
        result = run_check(report_tests=json.dumps(records))
        self.assertEqual(codes(result), ["NOT_COMPARABLE", "NOT_COMPARABLE"])
        self.assertEqual([r["field"] for r in result],
                         ["report_tests[0].reported_result", "report_tests[2].reported_result"])
        self.assertIn("Color", result[0]["message"])
        self.assertIn("Traces", result[1]["message"])

    def test_test_tables_and_provenance(self):
        table = [dict(test_item="Item A", acceptance_criteria=">= 5 mg", reported_result="4 mg")]
        for tests in (table, json.dumps(table)):
            result = run_check(report_tests=tests, _source="table.csv", _row=7)[0]
            self.assertEqual(result["field"], "report_tests[0].reported_result")
            self.assertEqual(result["source"], "table.csv")
            self.assertEqual(result["row"], 7)
            self.assertEqual(result["severity"], "conflict")
        for malformed in ("{}", "null", "[]", "[4]", "{"):
            self.assertIn("INVALID_TESTS", codes(run_check(report_tests=malformed)))


class TestTrace(unittest.TestCase):
    def test_identifiers_are_strings(self):
        row = dict(RECEIPT, independent_lot="7")
        self.assertEqual(codes(trace([row])), ["LOT_MISMATCH"])
        self.assertEqual(codes(trace([dict(RECEIPT, independent_report_id="R-2")])), ["MISSING_FIELD"])
        self.assertEqual(codes(trace([dict(RECEIPT, label_lot="")])), ["MISSING_FIELD"])

    def test_cross_receipt_reuse(self):
        first = dict(RECEIPT, coa_id="R1", supplier="Issuer A")
        second = dict(first, label_lot="008", coa_lot="008", packing_list_lot="008", supplier="issuer a")
        self.assertEqual(codes(trace([first, second])), ["COA_REUSED"] * 2)
        self.assertEqual(codes(trace([first, dict(second, supplier="Issuer B")])), ["CONSISTENT"] * 2)
        self.assertEqual(codes(trace([first, first.copy()])), ["CONSISTENT"] * 2)

    def test_pack_math(self):
        row = dict(RECEIPT, packs="2", vials_per_pack="10", received_vials="20")
        self.assertEqual(codes(trace([row])), ["CONSISTENT"])
        self.assertEqual(codes(trace([dict(row, received_vials="19")])), ["COUNT_MISMATCH"])
        self.assertEqual(codes(trace([dict(row, received_vials="19.1")])), ["INVALID_COUNT"])
        self.assertEqual(codes(trace([dict(row, vials_per_pack="")])), ["MISSING_FIELD"])


class TestComparison(unittest.TestCase):
    def test_linking(self):
        other = dict(BASE, lot_id="8", report_number="R-2")
        rows = [BASE, other]
        original = deepcopy(rows)
        self.assertEqual(codes(compare(rows, rows[::-1])), ["CONSISTENT", "CONSISTENT"])
        self.assertEqual(rows, original)
        self.assertEqual(codes(compare([BASE], [dict(BASE, lot_id="8")])), ["IDENTITY_CHANGED"])
        self.assertEqual(codes(compare([BASE], [dict(BASE, revision="2")])), ["REVISION_CHANGED"])
        self.assertEqual(codes(compare([BASE], [dict(BASE, source_type="Independent")])), ["SOURCE_CHANGED"])
        self.assertEqual(codes(compare([BASE], [dict(BASE, report_number="R-3")])), ["FIELD_CHANGED"])
        self.assertIn("AMBIGUOUS_MATCH", codes(compare([BASE, BASE], [BASE])))
        self.assertIn("NO_MATCH", codes(compare([BASE], [dict(BASE, manufacturer="Other")])))
        self.assertIn("MISSING_IDENTITY", codes(compare([BASE], [{}])))

    def test_issuer_fallback(self):
        a = dict(BASE, manufacturer="", report_source="Example Issuer")
        self.assertEqual(codes(compare([a], [a.copy()])), ["CONSISTENT"])
        self.assertIn("NO_MATCH", codes(compare([a], [dict(a, report_source="Different Issuer")])))

    def test_match_requires_named_issuer(self):
        a = dict(BASE, report_source="manufacturer")
        self.assertIn("NO_MATCH", codes(compare([a], [dict(a, manufacturer="Other")])))
        b = dict(a, manufacturer="")
        self.assertIn("MISSING_IDENTITY", codes(compare([b], [b])))
        self.assertEqual(codes(compare([a], [dict(a, product_name="ITEM A")])), ["CONSISTENT"])
        self.assertEqual(codes(compare([dict(a, lot_id="A")], [dict(a, lot_id="a")])), ["IDENTITY_CHANGED"])

    def test_unstated_methods(self):
        a = dict(BASE, purity_percent="99.1")
        b = dict(BASE, purity_percent="99.6")
        self.assertEqual(codes(compare([a], [b])), ["METHOD_UNKNOWN"])
        self.assertEqual(codes(compare([dict(a, purity_method="M")], [dict(b, purity_method="M")])),
                         ["FIELD_CHANGED"])
