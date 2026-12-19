"""Join fictional receipts to supplied COA records without guessing identities."""

from copy import deepcopy
import unittest

from peptide_data_toolkit import export_records, load_records, trace


RECEIPT = dict(record_id="01", receipt_id="RC-2", purchase_order="PO-4",
               issuer="Demo Mill", coa_id="R-007", product_name="Sample A",
               label_lot="00A", coa_lot="00A", packing_list_lot="00A",
               _source="receipts.csv", _row=8)
REPORT = dict(manufacturer="DEMO MILL", report_number="R-007", product_name="sample a",
              lot_id="00A", revision="1", source_type="manufacturer",
              _source="records.xlsx", _row=11)


class LinkedTraceTests(unittest.TestCase):
    def test_identity_and_provenance_survive_export(self):
        inputs = ([RECEIPT], [dict(REPORT, report_number="OTHER"), REPORT])
        original = deepcopy(inputs)
        finding, = trace(*inputs)
        self.assertEqual(inputs, original)
        self.assertEqual(finding["code"], "CONSISTENT")
        self.assertEqual((finding["source"], finding["row"]), ("receipts.csv", 8))
        self.assertEqual((finding["report_source"], finding["report_row"], finding["report_lot"]),
                         ("records.xlsx", 11, "00A"))
        for fmt in ("csv", "json", "xlsx"):
            saved, = load_records(export_records([finding], fmt), f"export.{fmt}")
            for key in ("record_id", "receipt_id", "purchase_order", "issuer", "product_name",
                        "coa_id", "label_lot", "coa_lot", "packing_list_lot"):
                self.assertEqual(saved[key], RECEIPT[key])
            self.assertEqual((saved["report_source"], saved["report_row"], saved["report_lot"]),
                             ("records.xlsx", "11", "00A"))

    def test_no_fallback_to_supplier_lot_position_or_similar_id(self):
        for receipt, reports, code in (
            (dict(RECEIPT, issuer="supplier", supplier="Demo Mill"), [REPORT], "MISSING_IDENTITY"),
            (dict(RECEIPT, coa_id=""), [REPORT], "MISSING_IDENTITY"),
            (RECEIPT, [], "NO_MATCH"),
            (RECEIPT, [dict(REPORT, manufacturer="")], "NO_MATCH"),
            (RECEIPT, [dict(REPORT, issuer="Other")], "NO_MATCH"),
            (RECEIPT, [dict(REPORT, report_number="R-7")], "NO_MATCH"),
            (RECEIPT, [dict(REPORT, report_number="r-007")], "NO_MATCH"),
        ):
            with self.subTest(receipt=receipt, reports=reports):
                finding, = trace([receipt], reports)
                self.assertEqual((finding["severity"], finding["code"]), ("unknown", code))
                self.assertNotIn("report_source", finding)
        self.assertEqual(trace([RECEIPT])[0]["code"], "CONSISTENT")

    def test_multiple_tests_one_document_and_repeated_receipts(self):
        reports = (dict(REPORT, test_item=name, _row=i)
                   for i, name in enumerate(("Test A", "Test B"), 10))
        findings = trace([RECEIPT, dict(RECEIPT, record_id="02")], reports=reports)
        self.assertEqual([(f["record_id"], f["code"], f["report_row"]) for f in findings],
                         [("01", "CONSISTENT", 10), ("02", "CONSISTENT", 10)])

    def test_overlap_across_issuers_does_not_join_by_supplier(self):
        second = dict(RECEIPT, issuer="Other", label_lot="0B", coa_lot="0B", packing_list_lot="0B")
        receipts = [dict(r, supplier="Shared") for r in (RECEIPT, second)]
        reports = [dict(REPORT, issuer="Other", lot_id="0B"), REPORT]
        self.assertEqual([(f["report_lot"], f["code"]) for f in trace(receipts, reports)],
                         [("00A", "CONSISTENT"), ("0B", "CONSISTENT")])

    def test_competing_document_identities_are_ambiguous_in_either_order(self):
        for changes in (dict(revision="2"), dict(product_name="Sample B"), dict(lot_id="00B"),
                        dict(source_type="independent"), dict(lot_id="")):
            other = dict(REPORT, **changes)
            for reports in ([REPORT, other], [other, REPORT]):
                with self.subTest(reports=reports):
                    finding, = trace([RECEIPT], reports)
                    self.assertEqual((finding["severity"], finding["code"]), ("unknown", "AMBIGUOUS_MATCH"))
                    self.assertNotIn("report_lot", finding)
                    self.assertNotIn("report_row", finding)

    def test_conflicting_documents_retain_both_readings(self):
        findings = trace([RECEIPT], [dict(REPORT, product_name="Sample B", lot_id="00a")])
        self.assertEqual({f["code"] for f in findings}, {"REPORT_PRODUCT_MISMATCH", "REPORT_LOT_MISMATCH"})
        for finding in findings:
            self.assertEqual(finding["severity"], "conflict")
            self.assertEqual((finding["label_lot"], finding["report_lot"]), ("00A", "00a"))

    def test_do_not_fill_blanks_or_double_count(self):
        missing, = trace([dict(RECEIPT, coa_lot="")], [REPORT])
        self.assertEqual((missing["field"], missing["coa_lot"], missing["report_lot"]), ("coa_lot", "", "00A"))
        missing, = trace([RECEIPT], [dict(REPORT, lot_id="")])
        self.assertEqual((missing["severity"], missing["field"]), ("unknown", "report_lot"))
        mismatch, = trace([dict(RECEIPT, packing_list_lot="00B")], [REPORT])
        self.assertEqual((mismatch["field"], mismatch["report_lot"]), ("packing_list_lot", "00A"))
        findings = trace([dict(RECEIPT, label_lot="")], [dict(REPORT, lot_id="00B")])
        self.assertEqual([f["code"] for f in findings], ["MISSING_FIELD", "REPORT_LOT_MISMATCH"])
        self.assertIn("coa lot", findings[-1]["message"])
