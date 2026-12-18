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
