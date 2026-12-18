import csv
import io
import json
import unittest
import zipfile
from datetime import date
from importlib.util import find_spec

from peptide_data_toolkit.core import check
from peptide_data_toolkit.formats import MAX_BYTES, MAX_ROWS, export_records, load_records


class FormatTests(unittest.TestCase):
    def test_csv_source_coordinates_and_leading_zeros(self):
        text = '\ufeffProduct,Lot #,Report No.,remarks\r\n"A,\nB",007,0009,"  keep  "\r\n\r\nC,001,002,\r\n'
        a, b = load_records(text.encode(), "/tmp/sample.CSV")
        self.assertEqual((a["product_name"], a["lot_id"], a["report_number"]), ("A,\nB", "007", "0009"))
        self.assertEqual(a["remarks"], "  keep  ")
        self.assertEqual((a["_source"], a["_row"], b["_row"]), ("sample.CSV", 2, 5))

    def test_external_headers_keep_purity_separate(self):
        raw = b"compound,batch_id,test_id,claimed_dose_mg,measured_dose_mg,purity_percent,purity_method,test_date\nExample,0004,02,5,5.1,99,,2026-01-01\n"
        row, = load_records(raw, "other.csv")
        self.assertEqual(row["labeled_amount_mg"], "5")
        self.assertEqual(row["net_content_mg"], "5.1")
        self.assertEqual(row["purity_percent"], "99")
        self.assertNotIn("hplc_peak_area_pct", row)
        self.assertEqual(row["purity_method"], "")

    def test_chinese_tsv_roundtrip(self):
        row, = load_records("产品名称\t批号\t报告编号\t检测日期\t实际含量（mg）\n样例\t001\tR1\t2026-01-01\t1.0".encode(), "source.tsv")
        self.assertEqual(row["product_name"], "样例")
        self.assertEqual(row["net_content_mg"], "1.0")
        for fmt in ["tsv", "csv", "json"]:
            saved = export_records([row], fmt)
            self.assertNotIn(b"_source", saved)
            self.assertNotIn(b"_row", saved)
            reread, = load_records(saved, "back." + fmt)
            self.assertEqual(reread["lot_id"], "001")
            self.assertEqual(reread["test_date"], "2026-01-01")

    def test_header_collision_and_manual_override(self):
        raw = b"Lot,Batch ID,ID\n1,2,3"
        with self.assertRaisesRegex(ValueError, "lot_id"):
            load_records(raw, "test.csv")
        row, = load_records(raw, "test.csv", {"Batch ID": "label_lot", "ID": "coa_id"})
        self.assertEqual((row["lot_id"], row["label_lot"], row["coa_id"]), ("1", "2", "3"))

    def test_json_envelope_and_nested_tests(self):
        data = b'{"records":[{"Lot":"007","report_tests":[{"reported_result":"a"}],"count":2,"n":null,"purity_percent":99.3456789012345678}]}'
        row, = load_records(data, "example.json")
        self.assertEqual((row["lot_id"], row["count"], row["n"], row["_row"]), ("007", "2", "", 1))
        self.assertEqual(row["purity_percent"], "99.3456789012345678")
        self.assertEqual(json.loads(row["report_tests"])[0]["reported_result"], "a")

    def test_parse_failures(self):
        for data, ext in [
            (b'{"data":[],"rows":[]}', "json"), (b"[3]", "json"), (b"[{}]", "json"),
            (b'[{"k":1,"k":2}]', "json"), (b'[{"k":NaN}]', "json"), (b"[]", "json"),
            (b"k,\na,b", "csv"), (b"a,b\n1", "csv"), (b'a\n"bad', "csv"),
            (b"head\n", "csv"), (b"_source\nf", "csv"), (b"foo", "pdf"),
            (b"a,b\n0,\xff", "csv"), (b"b\x00,c", "csv"),
        ]:
            with self.subTest(data=data), self.assertRaises(ValueError):
                load_records(data, "file." + ext)
        with self.assertRaises(ValueError):
            export_records([], "pdf")

    def test_input_limits(self):
        for raw in [b"x" * (MAX_BYTES + 1), b"header\n" + b"1\n" * (MAX_ROWS + 1),
                    ",".join(map(str, range(257))).encode()]:
            with self.assertRaises(ValueError):
                load_records(raw, "too-large.csv")

    def test_delimited_export_injection_guard_and_mixed_fields(self):
        records = [{"=bad": " \t=1", "id": "@x", "amount": "-5.0"},
                   {"id": "\n+bad", "odd": "-1+2"}, {"odd": "＝1+1"}]
        exported = export_records(records, "csv").decode("utf-8-sig")
        rows = list(csv.reader(io.StringIO(exported, newline="")))
        self.assertEqual(rows[0], ["'=bad", "id", "amount", "odd"])
        self.assertEqual(rows[1], ["' \t=1", "'@x", "-5.0", ""])
        self.assertEqual(rows[2], ["", "'\n+bad", "", "'-1+2"])
        self.assertEqual(rows[3][-1], "'＝1+1")
        self.assertEqual(json.loads(export_records(records, "json")), records)


@unittest.skipUnless(find_spec("openpyxl"), "optional openpyxl not installed")
class WorkbookTests(unittest.TestCase):
    def workbook(self, formula=False, multi=False):
        import openpyxl
        book = openpyxl.Workbook()
        sheet = book.active
        sheet.append(["Batch #", "Tested on", "content_pct", "comment"])
        sheet.append([7, date(2026, 1, 1), 0.992, "=1+1" if formula else None])
        sheet["A2"].number_format = "00000"
        sheet["C2"].number_format = "0.00%"
        if multi:
            book.create_sheet().append(["more"])
        stream = io.BytesIO()
        book.save(stream)
        return stream.getvalue()

    def test_dates_percent_and_padding(self):
        row, = load_records(self.workbook(), "demo.xlsx")
        self.assertEqual(row["lot_id"], "00007")
        self.assertEqual(row["test_date"], "2026-01-01")
        self.assertEqual(row["content_pct"], "99.2")
        self.assertEqual(row["comment"], "")
        self.assertEqual(row["_row"], 2)

    def percent_workbook(self, mask="0.00%"):
        import openpyxl
        book = openpyxl.Workbook()
        sheet = book.active
        sheet.append(["Batch", "Report ID", "Product", "Manufacturer", "Test Item",
                      "Acceptance Criterion", "检测结果", "Peak", "含量(%)", "Purity (%)", "Extra"])
        sheet.append(["001", "R1", "Sample", "Example", "Area", "NLT 98%", 0.992, 0.992, 0.992, 0.992, 0.992])
        sheet.append(["002", "R2", "Sample", "Example", "Area", 0.99, 0.99])
        for ref in ("G2", "H2", "I2", "J2", "K2", "F3", "G3"):
            sheet[ref].number_format = mask
        stream = io.BytesIO()
        book.save(stream)
        return stream.getvalue()

    def test_percentage_units_follow_resolved_headers(self):
        a, b = load_records(self.percent_workbook(), "demo.xlsx", {"Peak": "hplc_peak_area_pct"})
        self.assertEqual(a["reported_result"], "99.2%")
        self.assertEqual(a["Extra"], "99.2%")
        for field in ("content_pct", "purity_percent", "hplc_peak_area_pct"):
            self.assertEqual(a[field], "99.2")
        self.assertEqual(b["acceptance_criteria"], "99%")
        self.assertEqual(b["reported_result"], "99%")
        a["purity_method"] = "HPLC"
        for row in (a, b):
            self.assertNotIn("NOT_COMPARABLE", [f["code"] for f in check([row])])
        self.assertIn("OUTSIDE_CRITERION", [
            f["code"] for f in check([dict(a, acceptance_criteria="NLT 99.5%")])
        ])

    def test_reject_ambiguous_percentage_masks(self):
        for mask in ('0.00%;[Red](0.00%);"-"', '0.0"%"', r"0.0\%"):
            with self.subTest(mask=mask), self.assertRaisesRegex(ValueError, "percentage format at G2"):
                load_records(self.percent_workbook(mask), "demo.xlsx")

    def test_xlsx_output_bounds_and_sparse_cells(self):
        for rows in (({"a": "x"} for _ in range(MAX_ROWS + 1)),
                     [{str(k): "x" for k in range(257)}],
                     [{"column" + str(k): "" for k in range(100)}] * 2501):
            with self.assertRaisesRegex(ValueError, "250,000 cells"):
                export_records(rows, "xlsx")
        with self.assertRaisesRegex(ValueError, "8 MiB"):
            export_records([{"x": "x" * 32767}] * 257, "xlsx")
        sparse = [{"x": "A", "y": ""}, {"y": "B", "z": "C"}]
        raw = export_records(sparse, "xlsx")
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            xml = z.read("xl/worksheets/sheet1.xml")
            self.assertNotIn(b'r="B2"', xml)
            self.assertNotIn(b'r="A3"', xml)
        a, b = load_records(raw, "demo.xlsx")
        self.assertEqual((a["x"], a["y"], b["x"], b["z"]), ("A", "", "", "C"))

    def test_spreadsheet_literals(self):
        records = [{"lot_id": "001", "remarks": "=1+1", "other": "#N/A"}]
        exported = export_records(records, "xlsx")
        with zipfile.ZipFile(io.BytesIO(exported)) as z:
            self.assertNotIn(b"<f>", z.read("xl/worksheets/sheet1.xml"))
        row, = load_records(exported, "demo.xlsx")
        self.assertEqual(row["remarks"], "=1+1")
        self.assertEqual(row["lot_id"], "001")
        self.assertEqual(row["other"], "#N/A")

    def test_reject_multi_sheet_formulas_broken_or_unsafe_workbook(self):
        with self.assertRaisesRegex(ValueError, "Formula"):
            load_records(self.workbook(formula=True), "demo.xlsx")
        with self.assertRaisesRegex(ValueError, "one nonempty"):
            load_records(self.workbook(multi=True), "demo.xlsx")
        with self.assertRaises(ValueError):
            load_records(b"not a zip", "bad.xlsx")
        for xml, rule in [(b"<!DOCTYPE test>", "Unsafe XML"), (b'<row r="999999"/>', "Worksheet exceeds")]:
            stream = io.BytesIO()
            with zipfile.ZipFile(stream, "w") as archive:
                archive.writestr("xl/worksheets/sheet1.xml", xml)
            with self.assertRaisesRegex(ValueError, rule):
                load_records(stream.getvalue(), "unsafe.xlsx")

    def test_excel_length_limit(self):
        with self.assertRaisesRegex(ValueError, "32,767"):
            export_records([{"notes": "a" * 32768}], "xlsx")
