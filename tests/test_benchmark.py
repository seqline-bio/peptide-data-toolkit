"""End-to-end cases exercise header mapping, parsing, rules and finding schemas."""

import csv
import io
import json
from pathlib import Path
import unittest

import openpyxl
from jsonschema import Draft202012Validator, FormatChecker
from benchmarks.cases import cases
from peptide_data_toolkit import check, compare, load_records, load_trace_records, trace

ROOT = Path(__file__).resolve().parents[1]
HEADERS = (
    {},
    {"product_name": "compound", "lot_id": "batch_id", "report_number": "test_id",
     "label_lot": "Vial Lot", "packing_list_lot": "Packing Lot", "coa_lot": "COA batch"},
    {"product_name": "产品名称", "lot_id": "批号", "report_number": "报告编号",
     "label_lot": "瓶签批号", "packing_list_lot": "装箱单批号", "coa_lot": "报告批号"},
)


def encode(fields, fmt):
    """Use independent writers, including text cells for zero-padded IDs."""
    if fmt == "json":
        return json.dumps([fields], ensure_ascii=False).encode()
    if fmt == "xlsx":
        buf = io.BytesIO()
        wb = openpyxl.Workbook()
        wb.active.append(list(fields))
        wb.active.append(list(fields.values()))
        wb.save(buf)
        return buf.getvalue()
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, delimiter="\t" if fmt == "tsv" else ",")
    writer.writerows([fields.keys(), fields.values()])
    return buf.getvalue().encode()


def validator(name):
    path = ROOT / "schemas" / f"{name}.schema.json"
    schema = json.loads(path.read_text(encoding="utf8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker())


def example(name):
    path = ROOT / "examples" / name
    return load_records(path.read_bytes(), path.name)


class BenchmarkTests(unittest.TestCase):
    def test_cases(self):
        schema = validator("finding")
        fixtures = list(cases())
        self.assertGreaterEqual(len(fixtures), 100)
        self.assertEqual(len({c["id"] for c in fixtures}), len(fixtures))
        for n, case in enumerate(fixtures):
            fmt = case["format"]
            aliases = HEADERS[n % len(HEADERS)]
            with self.subTest(case=case["id"], fmt=fmt):
                args = []
                for side in ("record", "right"):
                    record = case[side]
                    if record is None:
                        continue
                    fields = {aliases.get(k, k): v for k, v in record.items()}
                    rows = load_records(encode(fields, fmt), f"{side}.{fmt}")
                    self.assertEqual({k: v for k, v in rows[0].items() if not k.startswith("_")}, record)
                    args.append(rows)
                result = {"check": check, "trace": trace, "compare": compare}[case["task"]](*args)
                self.assertEqual(len(result), 1, result)
                schema.validate(result[0])
                for key, expected in case["expected"].items():
                    self.assertEqual(result[0][key], expected, result)
                self.assertEqual(result[0]["row"], 1 if fmt == "json" else 2)
                source = "right" if case["task"] == "compare" else "record"
                self.assertEqual(result[0]["source"], f"{source}.{fmt}")

    def test_examples(self):
        coa_schema, trace_schema = validator("coa"), validator("trace")
        original, updated = example("coa.csv"), example("revised.csv")
        vendor, receipt = example("vendor.csv"), example("trace.csv")
        for row in original + updated + vendor:
            coa_schema.validate(row)
        for row in receipt:
            trace_schema.validate(row)
        self.assertEqual(vendor[0]["lot_id"], "000072")
        self.assertNotIn("hplc_peak_area_pct", vendor[0])
        self.assertEqual([f["code"] for f in check(original)],
                         ["CONSISTENT", "DATE_ORDER", "OUTSIDE_CRITERION"])
        self.assertEqual([f["code"] for f in trace(receipt)],
                         ["LOT_MISMATCH", "MISSING_FIELD", "CONSISTENT"])
        changes = compare(original, updated)
        self.assertEqual({f["field"] for f in changes if f["severity"] != "ok"},
                         {"revision", "test_date"})

    def test_revision_examples_cover_the_five_export_categories(self):
        earlier, later = example("earlier.csv"), example("later.csv")
        schema, finding = validator("coa"), validator("finding")
        for item in earlier + later:
            schema.validate(item)
        results = compare(earlier, later)
        for item in results:
            finding.validate(item)
        self.assertEqual({r["change_type"] for r in results},
                         {"changed", "unchanged", "earlier_only", "later_only", "unresolved"})
        self.assertEqual([r["match_basis"] for r in results[:3]], ["report", "report", "lot"])
        self.assertFalse(finding.is_valid({**results[0], "change_type": "approved"}))
        self.assertFalse(finding.is_valid({k: v for k, v in results[0].items() if k != "previous_source"}))

    def test_linked_workbook_and_finding_schemas(self):
        path = ROOT / "examples" / "trace-demo.xlsx"
        receipts, reports = load_trace_records(path.read_bytes(), path.name)
        for schema, rows in [("trace", receipts), ("coa", reports), ("finding", trace(receipts, reports))]:
            checker = validator(schema)
            self.assertEqual(len(rows), 4)
            for row in rows:
                checker.validate(row)

    def test_schema_negative_controls(self):
        coa, trace_row = example("coa.csv")[0], example("trace.csv")[0]
        self.assertFalse(validator("coa").is_valid({**coa, "lot_id": 7}))
        self.assertFalse(validator("coa").is_valid({**coa, "expiry_date": "2025-02-29"}))
        self.assertFalse(validator("trace").is_valid({**trace_row, "packs": "2.5"}))
        self.assertFalse(validator("finding").is_valid({**check([coa])[0], "severity": "certified"}))
