"""Public workbook contracts for receipt tracing and Excel exports."""

import io
import unittest
from unittest.mock import patch

import openpyxl

from peptide_data_toolkit.formats import export_records, load_records, load_trace_records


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
