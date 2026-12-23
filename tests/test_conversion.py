"""Conversion and CLI regression cases using fictional records."""
import csv
from contextlib import redirect_stderr
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from peptide_data_toolkit import convert_records, export_records, load_records
from peptide_data_toolkit.cli import main


class ConversionTests(unittest.TestCase):
    def test_preview_matches_default_conversion_and_keeps_text(self):
        data = ' Batch # ,报告号,product_name,Notes\n0007,0002,Cedar," comments, here "\n'.encode()
        rows, fields = convert_records(data, "input.csv")
        self.assertEqual(rows, load_records(data, "input.csv"))
        self.assertEqual(fields, [
            {"original": " Batch # ", "output": "lot_id", "status": "mapped"},
            {"original": "报告号", "output": "report_number", "status": "mapped"},
            {"original": "product_name", "output": "product_name", "status": "unchanged"},
            {"original": "Notes", "output": "Notes", "status": "unrecognized"},
        ])
        self.assertEqual(json.loads(export_records(rows, "json")), [
            {"lot_id": "0007", "report_number": "0002", "product_name": "Cedar", "Notes": " comments, here "}
        ])

    def test_alias_collisions_can_be_resolved_or_preserved(self):
        data = b" Lot ,Batch,Other\n013,003,012\n"
        with self.assertRaisesRegex(ValueError, "Multiple columns map to 'lot_id'"):
            convert_records(data, "input.csv")
        rows, fields = convert_records(data, "input.csv", {" Lot ": "label_lot"})
        self.assertEqual(fields[0], {"original": " Lot ", "output": "label_lot", "status": "custom"})
        self.assertEqual((rows[0]["label_lot"], rows[0]["lot_id"]), ("013", "003"))
        original, fields = convert_records(data, "input.csv", preserve_headers=True)
        self.assertEqual([f["output"] for f in fields], [" Lot ", "Batch", "Other"])
        self.assertTrue(all(f["status"] == "unchanged" for f in fields))
        for fmt in ("csv", "tsv", "json", "xlsx"):
            with self.subTest(fmt=fmt):
                saved = export_records(original, fmt)
                back, preview = convert_records(saved, "input." + fmt, preserve_headers=True)
                self.assertEqual(preview, fields)
                self.assertEqual(json.loads(export_records(back, "json")), [
                    {" Lot ": "013", "Batch": "003", "Other": "012"}
                ])

    def test_editing_one_original_header_leaves_others_intact(self):
        data = b" Lot ,Batch,Other\n013,003,012\n"
        edits = {" Lot ": " Lot ", "Batch": "label_lot", "Other": "Other"}
        rows, fields = convert_records(data, "input.csv", edits)
        self.assertEqual([f["output"] for f in fields], [" Lot ", "label_lot", "Other"])
        self.assertEqual((rows[0][" Lot "], rows[0]["label_lot"]), ("013", "003"))

    def test_json_aliases_preview_every_original_only_once(self):
        data = b'[{"Lot":"0012"},{"Batch":"0003","test_id":"001"},{"Lot":"0111"}]'
        rows, fields = convert_records(data, "input.json")
        self.assertEqual([r["lot_id"] for r in rows], ["0012", "0003", "0111"])
        self.assertEqual([(f["original"], f["output"]) for f in fields],
                         [("Lot", "lot_id"), ("Batch", "lot_id"), ("test_id", "report_number")])
        with self.assertRaisesRegex(ValueError, "Multiple columns"):
            convert_records(b'[{"Lot":"001"},{"Lot":"002","Batch":"003"}]', "input.json")
        with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
            convert_records(b'[{"Lot":"001","Lot":"002"}]', "input.json", preserve_headers=True)

    def test_invalid_names_and_mapping_combinations_fail_before_export(self):
        data = b"Lot,Notes\n003,A\n"
        for mapping in ({"Lot": "Notes"}, {"Lot": ""}, {"Lot": " _row"}, {"Lot": None}, ["lot_id"]):
            with self.subTest(mapping=mapping), self.assertRaises(ValueError):
                convert_records(data, "file.csv", mapping)
        with self.assertRaisesRegex(ValueError, "preserve_headers"):
            convert_records(data, "file.csv", {"Lot": "label_lot"}, preserve_headers=True)
        for headers in ("Lot,Lot", "Lot, _source", "Lot, "):
            with self.subTest(headers=headers), self.assertRaises(ValueError):
                convert_records((headers + "\nA,B").encode(), "file.csv", preserve_headers=True)

    def test_percentages_use_the_meaning_of_the_output_header(self):
        import openpyxl
        book = openpyxl.Workbook()
        sheet = book.active
        sheet.append(["Batch #", "Purity (%)", "含量(%)", "Result", "Extra"])
        sheet.append([72, .992, 1.005, .992, .992])
        sheet["A2"].number_format = "000000"
        for cell in sheet[2][1:]:
            cell.number_format = "0.00%"
        stream = io.BytesIO()
        book.save(stream)
        data = stream.getvalue()
        rows, _ = convert_records(data, "vendor.xlsx", preserve_headers=True)
        self.assertEqual(json.loads(export_records(rows, "json")), [
            {"Batch #": "000072", "Purity (%)": "99.2", "含量(%)": "100.5", "Result": "99.2%", "Extra": "99.2%"}
        ])
        rows, _ = convert_records(data, "vendor.xlsx", {"Extra": "hplc_peak_area_pct", "Purity (%)": "Custom"})
        self.assertEqual((rows[0]["hplc_peak_area_pct"], rows[0]["Custom"]), ("99.2", "99.2%"))

    def test_delimited_exports_reject_header_collisions_after_safety_escaping(self):
        rows = [{"=x": "A", "'=x": "B"}]
        for fmt in ("csv", "tsv"):
            with self.subTest(fmt=fmt), self.assertRaisesRegex(ValueError, "duplicate headers"):
                export_records(rows, fmt)
        self.assertEqual(json.loads(export_records(rows, "json")), rows)

    @staticmethod
    def numeric_book(header, value, mask):
        import openpyxl
        book = openpyxl.Workbook()
        book.active.append([header])
        book.active.append([value])
        book.active["A2"].number_format = mask
        stream = io.BytesIO()
        book.save(stream)
        return stream.getvalue()

    def test_reject_number_masks_that_hide_identifiers_units_or_limits(self):
        for header, value, mask in [
            ("Batch", 72, '"LOT-"000000'), ("Batch", 72, "000-000"),
            ("Batch", 72, "000000;[Red]000000;000000"), ("Batch", 72.5, "000000"),
            ("Result", 0.243, '0.00" mg"'), ("Result", 0.243, "0.00 mg"),
            ("Result", 0.243, '"≤ "0.00" ppm"'),
        ]:
            data = self.numeric_book(header, value, mask)
            for preserve in (False, True):
                with self.subTest(mask=mask, preserve=preserve), self.assertRaisesRegex(
                    ValueError, "Unsupported number format at A2.*as text"
                ):
                    convert_records(data, "vendor.xlsx", preserve_headers=preserve)

    def test_plain_number_masks_keep_values_and_simple_zero_padding(self):
        for mask, value, expected in [
            ("General", 72, "72"), ("@", 72, "72"), ("000000", 72, "000072"),
            ("000000", -72, "-000072"), ("0.00", 0.243, "0.243"),
            ("#,##0.00", 1234.5, "1234.5"), ("0.00E+00", 0.0012, "0.0012"),
        ]:
            with self.subTest(mask=mask, value=value):
                data = self.numeric_book("Batch", value, mask)
                rows, _ = convert_records(data, "input.xlsx")
                self.assertEqual(rows[0]["lot_id"], expected)

    def test_flat_export_does_not_silently_drop_blank_json_records(self):
        for blank in (None, "", "   "):
            data = json.dumps([{"Lot": "007"}, {"Lot": blank}]).encode()
            rows, _ = convert_records(data, "input.json")
            self.assertEqual(len(json.loads(export_records(rows, "json"))), 2)
            for fmt in ("csv", "tsv", "xlsx"):
                with self.subTest(fmt=fmt, blank=blank), self.assertRaisesRegex(
                    ValueError, "Record 2 has only blank values.*JSON"
                ):
                    export_records(rows, fmt)
            rows[1]["record_id"] = "002"
            for fmt in ("csv", "tsv", "xlsx"):
                self.assertEqual(len(load_records(export_records(rows, fmt), "kept." + fmt)), 2)

    def test_reject_characters_that_would_make_exports_unreadable(self):
        for fmt, character in (("csv", "\x00"), ("tsv", "\x00"), ("xlsx", "\ufffe"), ("xlsx", "\uffff")):
            data = json.dumps([{"lot_id": "A" + character + "B"}]).encode()
            rows, _ = convert_records(data, "input.json")
            with self.subTest(fmt=fmt, character=character), self.assertRaisesRegex(ValueError, "JSON"):
                export_records(rows, fmt)
            self.assertEqual(json.loads(export_records(rows, "json")), json.loads(data))


class ConversionCliTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "vendor.csv"
        self.source.write_text("Product,Lot,Notes\nCedar,0002,=2+2\n", encoding="utf-8")

    def test_preview_and_tsv_use_the_selected_mode(self):
        preview = self.root / "fields.json"
        out = self.root / "rows.tsv"
        convert = ["convert", str(self.source)]
        self.assertEqual(main([*convert, "--show-mapping", "-o", str(preview)]), 0)
        self.assertNotIn("Cedar", preview.read_text())
        self.assertEqual(json.loads(preview.read_bytes())[1],
                         {"original": "Lot", "output": "lot_id", "status": "mapped"})
        self.assertEqual(main([*convert, "--preserve-headers", "-o", str(out)]), 0)
        with out.open(encoding="utf-8-sig", newline="") as stream:
            self.assertEqual(list(csv.DictReader(stream, delimiter="\t")), [
                {"Product": "Cedar", "Lot": "0002", "Notes": "'=2+2"}
            ])

    def test_reject_invalid_and_conflicting_cli_options_without_writing(self):
        dest, config = self.root / "out.tsv", self.root / "mapping.json"
        args = ["convert", str(self.source), "-o", str(dest), "--mapping", str(config)]
        with redirect_stderr(io.StringIO()):
            for payload in ('{"Lot":"label_lot","Lot":"coa_lot"}', '[]', '{"Lot":"_source"}'):
                config.write_text(payload)
                self.assertEqual(main(args), 2)
                self.assertFalse(dest.exists())
            with self.assertRaises(SystemExit) as exit_status:
                main([*args, "--preserve-headers"])
            self.assertEqual(exit_status.exception.code, 2)
            self.assertFalse(dest.exists())

    def test_blank_row_cannot_leave_an_incomplete_output_file(self):
        source, dest = self.root / "lots.json", self.root / "converted.xlsx"
        source.write_text('[{"lot_id":"007"},{"lot_id":null},{"lot_id":"008"}]')
        with redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(main(["convert", str(source), "-o", str(dest)]), 2)
        self.assertIn("Record 2 has only blank values", errors.getvalue())
        self.assertFalse(dest.exists())

    def test_changes_only_keeps_conflicts_and_unresolved_findings(self):
        later, dest = self.root / "later.csv", self.root / "changes.tsv"
        header = "issuer,report_number,lot_id,revision\n"
        self.source.write_text(header + "Atlas,R1,001,1\nAtlas,R2,002,1\n")
        later.write_text(header + "Atlas,R1,001,1\nAtlas,R2,099,2\n,R3,003,1\n")
        status = main(["compare", str(self.source), str(later), "--changes-only",
                       "--fail-on-conflict", "-o", str(dest)])
        self.assertEqual(status, 1)
        with dest.open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream, delimiter="\t"))
        self.assertNotIn("unchanged", {r["change_type"] for r in rows})
        self.assertIn("unresolved", {r["change_type"] for r in rows})
        self.assertIn("IDENTITY_CHANGED", {r["code"] for r in rows})
