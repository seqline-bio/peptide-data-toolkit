"""Deterministic, fictional regression cases. Run directly to emit a JSON array."""

import json


COA = {
    "manufacturer": "Example Issuer", "source_type": "manufacturer",
    "product_name": "Sample A", "lot_id": "0007", "report_number": "REF-101",
    "revision": "1",
}
RECEIPT = {
    "record_id": "REC-01", "label_lot": "LOT-07", "coa_lot": "LOT-07",
    "packing_list_lot": "LOT-07", "coa_id": "REF-101",
}
OK = ("ok", "CONSISTENT", "")
OUTSIDE = ("conflict", "OUTSIDE_CRITERION", "reported_result")
UNKNOWN = ("unknown", "NOT_COMPARABLE", "reported_result")


def check_cases():
    # Each triplet defines a written limit, an in-range value and a conflicting value.
    limits = [
        ("NMT 3%", "3%", "3.01%"),
        ("NLT 98.0 %", "98%", "97.99%"),
        ("<= 1 ppm", "1 ppm", "1.1 ppm"),
        ("< 1 ppm", "0.99 ppm", "1 ppm"),
        ("≥ 25 mg", "25 mg", "24.8 mg"),
        ("> 25 mg", "25.01 mg", "25 mg"),
        ("≤ 9.1%", "9.1%", "9.11%"),
        (">= 80%", "80%", "79.99%"),
        ("5 ± 0.1 mg", "4.9 mg", "4.89 mg"),
        ("10 +/- 0.2 mg", "10.2 mg", "10.21 mg"),
        ("10–12 mg", "10 mg", "9.999 mg"),
        ("1.5% to 3%", "3%", "3.1%"),
        ("0.5-0.8 mg/vial", "0.5 mg/vial", "0.49 mg/vial"),
        ("2 ± 0.01 Da", "2.01 Da", "2.02 Da"),
        ("NLT 0.25 µg", "0.25 μg", "0.24 µg"),
        ("NMT 2 CFU/g", "0 CFU/g", "3 CFU/g"),
    ]
    for n, (criterion, within, outside) in enumerate(limits):
        for value, expected in ((within, OK), (outside, OUTSIDE)):
            yield f"limit-{n}-{expected[0]}", {
                "test_item": "Example measure", "acceptance_criteria": criterion,
                "reported_result": value,
            }, expected

    for n, (criterion, result) in enumerate([
        ("NMT 10 ppm", "8 ppb"), ("3 mg", "3"), ("NMT 3%", "ND"),
        ("≤ 3 mg", "not tested"), ("NLT 2", ""), ("NMT 0.5%", "<0.01%"),
        ("See attachment", "2.3 mg"), ("NMT 20 ppm", "5 pm"),
        ("1.1–1.3 mg", "1.2 mg/vial"), ("2 Da", "2 m/z"),
    ]):
        yield f"incomparable-{n}", {
            "test_item": "Example measure", "acceptance_criteria": criterion,
            "reported_result": result,
        }, UNKNOWN

    for field in ("lot_id", "report_number"):
        yield "missing-" + field, {field: ""}, ("unknown", "MISSING_FIELD", field)
    for start, end in [
        ("manufacture_date", "test_date"), ("manufacture_date", "expiry_date"),
        ("manufacture_date", "issue_date"), ("test_date", "issue_date"),
        ("test_date", "expiry_date"), ("manufacture_date", "retest_date"),
        ("test_date", "retest_date"),
    ]:
        identifier = f"{start}-{end}"
        yield identifier + "-early", {start: "2024-02-29", end: "2024-02-28"}, (
            "conflict", "DATE_ORDER", end)
        yield identifier + "-later", {start: "2024-02-29", end: "2024-03-01"}, OK
    for field, value in [
        ("issue_date", "2025-02-29"), ("expiry_date", "2025-04-31"),
        ("test_date", "07/12/2025"), ("retest_date", "2025-02-00"),
        ("manufacture_date", "2025-13-01"),
    ]:
        yield f"invalid-{field}", {field: value}, ("review", "INVALID_DATE", field)

    for value in ["100.01", "-0.1", "250%", "0", "99.98", "100%"]:
        yield f"peak-area-{value}", {"hplc_peak_area_pct": value}, (
            OK if value in {"0", "99.98", "100%"} else
            ("conflict", "INVALID_PERCENTAGE", "hplc_peak_area_pct"))
    for n, (mass, stated, basis, expected) in enumerate([
        ("5", "100%", "label", OK), ("5.2", "104.0", "label", OK),
        ("4.98", "99.6", "label", OK), ("5.001", "100.0%", "label", OK),
        ("4.99", "99.9", "label", ("review", "CONTENT_MISMATCH", "content_pct")),
        ("5.2", "99%", "label", ("review", "CONTENT_MISMATCH", "content_pct")),
        ("5", "100", "", ("unknown", "CONTENT_BASIS", "content_basis")),
        ("5", "100", "dry", ("unknown", "CONTENT_BASIS", "content_basis")),
    ]):
        yield f"content-{n}", {
            "labeled_amount_mg": "5", "net_content_mg": mass,
            "content_pct": stated, "content_basis": basis,
        }, expected


def trace_cases():
    for field in ("coa_lot", "packing_list_lot", "independent_lot", "lot_id"):
        for n, other in enumerate(["LOT-70", "LOT-7", "LOT-007", "LO7-07", "LOT-07A"]):
            yield f"{field}-{n}", {field: other}, ("conflict", "LOT_MISMATCH", field)

    for field in ("coa_lot", "packing_list_lot", "label_lot", "independent_lot"):
        yield "missing-" + field, {field: "", "independent_report_id": "IND-01",
                                  **({"independent_lot": "LOT-07"} if field != "independent_lot" else {})}, (
            "unknown", "MISSING_FIELD", field)
    for packs, per_pack, counted in [(3, 8, 23), (2, 10, 0), (1, 1, 2), (12, 6, 74), (4, 5, 10)]:
        for actual in (counted, packs * per_pack):
            yield f"count-{packs}x{per_pack}-{actual}", {
                "packs": str(packs), "vials_per_pack": str(per_pack), "received_vials": str(actual)
            }, (OK if actual == packs * per_pack else
                ("conflict", "COUNT_MISMATCH", "received_vials"))
    counts = {"packs": "2", "vials_per_pack": "10", "received_vials": "20"}
    for key in counts:
        for value in ["", "1.5", "unknown"]:
            expected = ("review", "INVALID_COUNT", key) if value else ("unknown", "MISSING_FIELD", key)
            yield f"count-{key}-{value or 'missing'}", {**counts, key: value}, expected
    for lot in ["0001", "001-002", "LOT/24", "BC-100", "DEMO-LOT-07", "0025-A"]:
        yield "match-" + lot, {k: lot for k in ("label_lot", "coa_lot", "packing_list_lot")}, OK


def compare_cases():
    for field, before, after in [
        ("revision", "1", "2"), ("revision", "2024a", "2024b"),
        ("test_date", "2025-09-01", "2025-09-02"),
        ("issue_date", "2025-09-30", "2025-10-01"),
        ("expiry_date", "2026-09-01", "2026-10-01"),
        ("retest_date", "2025-12-31", "2026-01-01"),
        ("manufacture_date", "2024-05-02", "2024-05-01"),
        ("labeled_amount_mg", "2", "3"),
        ("net_content_mg", "1.75", "1.88"),
    ]:
        left = {**COA, field: before}
        code = "REVISION_CHANGED" if field == "revision" else "FIELD_CHANGED"
        yield f"changed-{field}-{before}", left, {**COA, field: after}, ("review", code, field)
        yield f"identical-{field}-{before}", left, left.copy(), OK


def cases():
    """Return serializable fixtures, independent of the implementation being tested."""
    items = []
    for task, examples, base in [("check", check_cases(), COA), ("trace", trace_cases(), RECEIPT)]:
        for name, fields, expected in examples:
            items.append((task, name, {**base, **fields}, None, expected))
    items.extend(("compare", *case) for case in compare_cases())
    for i, (task, name, record, right, expected) in enumerate(items):
        yield {
            "id": f"{task}/{name}", "task": task,
            "format": ("csv", "json", "tsv", "xlsx")[i % 4],
            "record": record, "right": right,
            "expected": dict(zip(("severity", "code", "field"), expected)),
        }


if __name__ == "__main__":
    print(json.dumps(list(cases()), ensure_ascii=False, indent=2))
