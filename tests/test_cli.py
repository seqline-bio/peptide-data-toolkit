import csv
from contextlib import redirect_stderr
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from peptide_data_toolkit.cli import main

ROOT = Path(__file__).resolve().parents[1] / "examples"


class CliTests(unittest.TestCase):
    def test_trace_workbook_receipt_and_report_sources(self):
        with TemporaryDirectory() as folder:
            dest = Path(folder) / "linked.json"
            workbook = ROOT / "trace-demo.xlsx"
            code = main(["trace", str(workbook), "-o", str(dest), "--fail-on-conflict"])
            self.assertEqual(code, 1)
            rows = json.loads(dest.read_bytes())
            self.assertEqual([r["code"] for r in rows],
                             ["LOT_MISMATCH", "MISSING_FIELD", "CONSISTENT", "REPORT_LOT_MISMATCH"])
            self.assertEqual([r["report_row"] for r in rows], [5, 4, 3, 2])
            self.assertEqual(rows[3]["report_source"], "trace-demo.xlsx#COAs")
            with redirect_stderr(io.StringIO()):
                self.assertEqual(main(["trace", str(workbook), "--coa", str(ROOT / "coa.csv")]), 2)

    def test_link_two_tables_with_same_filename(self):
        with TemporaryDirectory() as folder:
            receipts = Path(folder) / "input.csv"
            reports = Path(folder) / "other" / "input.csv"
            reports.parent.mkdir()
            receipts.write_text("issuer,coa_id,label_lot,coa_lot,packing_list_lot\nAtlas,R1,007,007,007")
            reports.write_text("issuer,report_number,lot_id\nAtlas,R1,007")
            dest = Path(folder) / "linked.json"
            self.assertEqual(main(["trace", str(receipts), "--coa", str(reports), "-o", str(dest)]), 0)
            row, = json.loads(dest.read_bytes())
            self.assertEqual((row["code"], row["source"], row["report_source"], row["report_lot"]),
                             ("CONSISTENT", "A - input.csv", "B - input.csv", "007"))

    def test_check_and_trace(self):
        with TemporaryDirectory() as folder:
            for op in ["check", "trace", "compare"]:
                files = [ROOT / ("trace.csv" if op == "trace" else "coa.csv")]
                if op == "compare":
                    files.append(ROOT / "revised.csv")
                out = Path(folder) / (op + ".json")
                rc = main([op, *map(str, files), "-o", str(out), "--fail-on-conflict"])
                data = json.loads(out.read_bytes())
                self.assertTrue(data)
                self.assertEqual(rc, int(any(d["severity"] == "conflict" for d in data)))
                self.assertIn("message", data[0])

    def test_no_overwrite_and_column_map(self):
        with TemporaryDirectory() as folder, redirect_stderr(io.StringIO()):
            src, config, dest = (Path(folder) / n for n in ("input.csv", "map.json", "out.csv"))
            src.write_text("VendorID,article\n0017,A\n")
            config.write_text('{"VendorID":"lot_id"}')
            argv = ["convert", str(src), "--mapping", str(config), "-o"]
            self.assertEqual(main([*argv, str(src)]), 2)
            self.assertTrue(src.read_text().startswith("VendorID"))
            self.assertEqual(main([*argv, str(dest)]), 0)
            with dest.open(encoding="utf-8-sig") as f:
                self.assertEqual(next(csv.DictReader(f))["lot_id"], "0017")
            self.assertEqual(main([*argv, str(dest)]), 2)
