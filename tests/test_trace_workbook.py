"""Public workbook contracts for receipt tracing and Excel exports."""

import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import openpyxl

from peptide_data_toolkit import export_records, load_records, load_trace_records, trace
from peptide_data_toolkit.cli import main


def save(book):
    output = io.BytesIO()
    book.save(output)
    return output.getvalue()


def linked_book():
    book = openpyxl.Workbook()
    reports = book.active
    reports.title = "COAs"
    reports.append(["Manufacturer", "Report No.", "Batch #"])
    reports.append([])
    reports.append(["Demo Mill", "COA-8", 8])
    reports["C3"].number_format = "00000"
    book.create_sheet("Unused")
    receipts = book.create_sheet("Receipts")
    receipts.append(["issuer", "coa_id", "label_lot", "coa_lot", "packing_list_lot"])
    receipts.append(["Demo Mill", "COA-8", "00008", "00008", "00008"])
    return book


def receiving_book():
    book = openpyxl.Workbook()
    sheet = book.active
    sheet.title = "Receiving"
    sheet["B2"] = "Goods receiving log"
    sheet["B3"], sheet["C3"] = "Receiving", "Fictional example"
    sheet["B5"] = "Use one row per receipt and lot."
    sheet.append([])
    sheet.append([None, "Receipt ID", "Purchase order", "Received", "Item", "Spec.", "Label lot",
                  "COA lot", "Packing list lot", "Lot check", "Expected\nvials", "Received\nvials",
                  "Variance\n(vials)", "Packaging", "Decision", "Issue ID", "Receiver"])
    sheet.append([None, "GR-01", "PO-01", "2026-11-12", "Demo", "1 mg", "007", "007",
                  "070", None, 20, 20, None, "Intact", "Hold", "QD-01", "Receiving"])
    for n in (8, 9):
        sheet[f"J{n}"] = (f'=IF(COUNTA(B{n}:I{n})=0,"",IF(COUNTBLANK(G{n}:I{n})>0,'
                          f'"Missing lot",IF(AND(EXACT(G{n},H{n}),EXACT(G{n},I{n})),"Match","Mismatch")))')
        sheet[f"M{n}"] = f'=IF(COUNT(K{n}:L{n})=2,L{n}-K{n},"")'
    return book


class ReceivingLogTests(unittest.TestCase):
    def test_receipt_only_and_explicit_link(self):
        book = receiving_book()
        raw = save(book)
        with self.assertRaises(ValueError):
            load_records(raw, "log.xlsx")
        (row,), reports = load_trace_records(raw, "log.xlsx")
        self.assertIsNone(reports)
        self.assertEqual((row["_source"], row["_row"]), ("log.xlsx#Receiving", 8))
        self.assertEqual((row["product_name"], row["receipt_id"]), ("Demo", "GR-01"))
        self.assertEqual(trace([row])[0]["code"], "LOT_MISMATCH")
        coa = [{"issuer": "Demo Mill", "report_number": "001", "lot_id": "007"}]
        mismatch, missing = trace([row], coa)
        self.assertNotIn("report_row", mismatch)
        self.assertEqual(missing["code"], "MISSING_IDENTITY")
        self.assertIn("R7", missing["message"])
        sheet = book.active
        sheet["R7"], sheet["S7"] = "issuer", "coa_id"
        sheet["R8"], sheet["S8"] = "Demo Mill", "001"
        with TemporaryDirectory() as folder:
            path = Path(folder) / "log.xlsx"
            path.write_bytes(save(book))
            reports = path.with_name("reports.csv")
            reports.write_bytes(export_records(coa, "csv"))
            output = path.with_name("linked.json")
            self.assertEqual(main(["trace", str(path), "--coa", str(reports), "-o", str(output)]), 0)
            result, = json.loads(output.read_bytes())
            self.assertEqual((result["code"], result["row"], result["report_row"]),
                             ("LOT_MISMATCH", 8, 2))

    def test_log_assesses_entered_counts_without_inventing_pack_size(self):
        for received, code in [(20, "CONSISTENT"), (19, "COUNT_MISMATCH"),
                               (None, "MISSING_FIELD"), (19.2, "INVALID_COUNT")]:
            book = receiving_book()
            book.active["I8"], book.active["L8"] = "007", received
            rows, _ = load_trace_records(save(book), "log.xlsx")
            with self.subTest(received=received):
                self.assertNotIn("packs", rows[0])
                self.assertEqual([x["code"] for x in trace(rows)], [code])

    def test_reject_changes_to_template_and_extra_formulas(self):
        for cell, value in (("C3", "=1"), ("G8", "=1"), ("J8", "=1"), ("M9", "=1"),
                            ("M9", "#N/A"), ("C7", "Unknown"), ("A9", "extra"), ("R8", "extra")):
            book = receiving_book()
            book.active[cell] = value
            with self.subTest(cell=cell), self.assertRaises(ValueError):
                load_trace_records(save(book), "log.xlsx")
        book = receiving_book()
        for cell in book.active[8]:
            if cell.data_type != "f":
                cell.value = None
        with self.assertRaisesRegex(ValueError, "no data records"):
            load_trace_records(save(book), "log.xlsx")


class TraceReceiptCSVTests(unittest.TestCase):
    receipt = {
        "record_id": "R1", "purchase_order": "P1", "receipt_id": "GR1", "received_date": "2026-11-12",
        "supplier": "Demo Supply", "item": "Demo A", "specification": "5 mg", "packs": "2",
        "vials_per_pack": "10", "received_vials": "20", "label_lot": "007", "coa_id": "001",
        "coa_lot": "007", "packing_list_id": "PL1", "packing_list_revision": "1",
        "packing_list_lot": "007", "independent_report_id": "", "discrepancy_id": "",
        "decision": "", "follow_up": "",
    }

    def test_product_mismatch_despite_matching_lots_and_report_id(self):
        coa = [{"issuer": "Demo Mill", "report_number": "001", "lot_id": "007", "product_name": "Demo B"}]
        original = export_records([self.receipt], "csv")
        rows, _ = load_trace_records(original, "log.csv")
        self.assertEqual(rows[0]["product_name"], "Demo A")
        self.assertEqual(trace(rows, coa)[0]["code"], "MISSING_IDENTITY")
        linked = export_records([{"issuer": "Demo Mill", **self.receipt}], "csv")
        rows, _ = load_trace_records(linked, "log.csv")
        finding, = trace(rows, coa)
        self.assertEqual((finding["code"], finding["row"]), ("REPORT_PRODUCT_MISMATCH", 2))
        self.assertEqual(finding["product_name"], "Demo A")

    def test_item_mapping_is_template_specific_and_preserves_explicit_fields(self):
        raw = export_records([self.receipt], "csv")
        self.assertEqual(load_records(raw, "log.csv")[0]["item"], "Demo A")
        rows, _ = load_trace_records(b"item,label_lot,coa_lot,packing_list_lot\nA,1,1,1", "log.csv")
        self.assertEqual(rows[0]["item"], "A")
        rows, _ = load_trace_records(raw, "log.csv", {"item": "sku"})
        self.assertEqual(rows[0]["sku"], "Demo A")
        self.assertNotIn("product_name", rows[0])
        for key, mapping in (("product_name", {}), ("product", {}), ("material", {"material": "product_name"})):
            with self.subTest(key=key):
                raw = export_records([{**self.receipt, key: "Demo B"}], "csv")
                rows, _ = load_trace_records(raw, "log.csv", mapping)
                self.assertEqual((rows[0]["item"], rows[0]["product_name"]), ("Demo A", "Demo B"))


class TraceWorkbookTests(unittest.TestCase):
    def test_pair_identified_by_title_with_distinct_row_coordinates(self):
        raw = save(linked_book())
        (receipt,), (report,) = load_trace_records(raw, "/private/receipt.XLSX")
        self.assertEqual((receipt["_source"], receipt["_row"]), ("receipt.XLSX#Receipts", 2))
        self.assertEqual((report["_source"], report["_row"]), ("receipt.XLSX#COAs", 3))
        self.assertEqual(receipt["coa_id"], report["report_number"])
        self.assertEqual(report["lot_id"], "00008")
        with self.assertRaisesRegex(ValueError, "one nonempty"):
            load_records(raw, "receipt.xlsx")

    def test_aliases_and_overrides_on_both_sheets(self):
        book = linked_book()
        book["COAs"]["B1"] = "My report"
        book["Receipts"]["B1"] = "My COA"
        (receipt,), (report,) = load_trace_records(
            save(book), "book.xlsx", {"My report": "report_number", "My COA": "coa_id"})
        self.assertEqual(receipt["coa_id"], report["report_number"])

    def test_blank_sheet_and_missing_headers_never_disable_matching(self):
        book = linked_book()
        del book["COAs"]
        book.create_sheet("coas")
        with self.assertRaisesRegex(ValueError, "coas.*no data records"):
            load_trace_records(save(book), "book.xlsx")
        for name, column, error in [
            ("COAs", None, "no data records"),
            ("Receipts", None, "no data records"),
            ("COAs", "A1", "issuer"),
            ("COAs", "B1", "report_number"),
            ("COAs", "C1", "lot_id"),
            ("Receipts", "B1", "coa_id"),
        ]:
            book = linked_book()
            if column:
                book[name][column] = "unrecognized"
            else:
                book[name].delete_rows(2, 2)
            with self.subTest(name=name, column=column), self.assertRaisesRegex(ValueError, name + ".*" + error):
                load_trace_records(save(book), "book.xlsx")

    def test_extra_data_formulas_and_combined_row_limit(self):
        book = linked_book()
        book["Unused"]["A1"] = "Additional data"
        with self.assertRaisesRegex(ValueError, "Unused"):
            load_trace_records(save(book), "book.xlsx")
        book = linked_book()
        book["COAs"]["C3"] = "=1+2"
        with self.assertRaisesRegex(ValueError, "COAs.*Formula.*C3"):
            load_trace_records(save(book), "book.xlsx")
        book = linked_book()
        book["Receipts"].append(["Demo Mill", "COA-8", "00008", "00008", "00008"])
        with patch("peptide_data_toolkit.formats.MAX_ROWS", 2), self.assertRaisesRegex(ValueError, "10,000"):
            load_trace_records(save(book), "book.xlsx")

    def test_single_tables_are_backwards_compatible(self):
        for fmt in ("csv", "tsv", "xlsx", "json"):
            raw = export_records([{"label_lot": "001"}], fmt)
            filename = "example." + fmt
            self.assertEqual(load_trace_records(raw, filename), (load_records(raw, filename), None))

    def test_export_has_readable_columns_filters_and_literal_text(self):
        raw = export_records([{"label_lot": "001", "note": "=X", "message": "x" * 100}], "xlsx")
        sheet = openpyxl.load_workbook(io.BytesIO(raw)).active
        self.assertEqual(sheet.freeze_panes, "A2")
        self.assertEqual(sheet.auto_filter.ref, "A1:C2")
        self.assertTrue(sheet["A1"].font.bold)
        self.assertEqual(sheet["A1"].fill.patternType, "solid")
        self.assertEqual(sheet["A2"].value, "001")
        self.assertEqual(sheet["B2"].data_type, "s")
        self.assertEqual(sheet.column_dimensions["C"].width, 60)
        self.assertTrue(sheet["C2"].alignment.wrap_text)
