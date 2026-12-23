"""Review structured documents without editing the evidence or certifying a lot."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, ROUND_HALF_UP, localcontext
import json
import re

from .formats import _bad_number, _unique_object


_MAX_TESTS = 256
_MAX_NESTED = 20_000
_EVIDENCE = (
    "test_date", "manufacture_date", "issue_date", "retest_date", "expiry_date",
    "labeled_amount_mg", "net_content_mg", "content_pct", "hplc_peak_area_pct",
    "purity_percent", "reported_result", "report_tests",
)
_GENERIC_ISSUERS = {"manufacturer", "supplier", "laboratory", "lab", "third-party",
                    "independent", "independent laboratory", "unknown", "n/a"}


def _text(value):
    return "" if value is None else str(value).strip()


@dataclass
class _Row:
    data: dict
    index: int
    side: str = ""
    findings: list = field(default_factory=list)

    def __getitem__(self, key):
        return _text(self.data.get(key))

    @property
    def issuer(self):
        for key in ("issuer", "manufacturer", "report_source"):
            name = self[key].casefold()
            if name and name not in _GENERIC_ISSUERS:
                return name
        return ""

    def need_evidence(self, *, comparison=False):
        if self.findings or (comparison and self["revision"]):
            return
        if not any(self[k] for k in _EVIDENCE):
            self.flag("unknown", "INSUFFICIENT_EVIDENCE", "",
                      "Identifiers alone cannot establish consistency. Add dates, quantities or reported results.")

    @property
    def line(self):
        number = self["_row"]
        return int(number) if re.fullmatch(r"[1-9][0-9]{0,8}", number) else self.index

    def flag(self, severity, code, key, message):
        self.findings.append({
            "severity": severity, "code": code, "field": key, "message": message,
            "source": self["_source"] or self.side, "row": self.line,
        })

    def require(self, *keys):
        for key in keys:
            if not self[key]:
                self.flag("unknown", "MISSING_FIELD", key, f"Missing {key.replace('_', ' ')}.")

    def result(self, summary):
        if not self.findings:
            self.flag("ok", "CONSISTENT", "", summary)
        return self.findings


# Bound decimal sizes for predictable parsing and arithmetic on untrusted data.
_NUMBER = r"[+-]?(?:[0-9]{1,12}(?:\.[0-9]{1,10})?|\.[0-9]{1,10})"
_UNIT = r"[%a-zA-Zµμ]+(?:\s*/\s*[%a-zA-Zµμ]+)?"
_LIMIT = re.compile(
    rf"(?:(?P<op>NLT|NMT|<=|>=|≤|≥|<|>|=)\s*)?(?P<a>{_NUMBER})"
    rf"(?:\s*(?P<u1>{_UNIT})?\s*(?P<sep>±|\+/-|–|—|-|to)\s*(?P<b>{_NUMBER}))?"
    rf"\s*(?P<u2>{_UNIT})?", re.I,
)
_RESULT = re.compile(rf"({_NUMBER})\s*({_UNIT})?")
_SUPPORTED = set("% mg g kg µg ng mg/vial µg/vial Da kDa ppm ppb EU/mg EU/mL CFU/mg CFU/g CFU/mL".split())


def _unit(value):
    return re.sub(r"\s+", "", _text(value)).replace("μ", "µ").replace("ug", "µg")


def _evaluate(criterion, result, declared):
    """Return True/False only when a scalar result and its limit are comparable."""
    if max(len(criterion), len(result)) > 256:
        return None
    spec, actual = _LIMIT.fullmatch(criterion), _RESULT.fullmatch(result)
    if not spec or not actual:
        return None
    units = {_unit(u) for u in (spec["u1"], spec["u2"], actual[2], declared) if u}
    if units:
        if len(units) != 1 or not units <= _SUPPORTED:
            return None
        if not declared and not (actual[2] and (spec["u1"] or spec["u2"])):
            return None
    a, value = Decimal(spec["a"]), Decimal(actual[1])
    if spec["sep"]:
        if spec["op"]:
            return None
        b = Decimal(spec["b"])
        if spec["sep"] in {"±", "+/-"}:
            return abs(value - a) <= b if b >= 0 else None
        return a <= value <= b if a <= b else None
    op = (spec["op"] or "=").upper()
    if op in {"NLT", "≥", ">="}:
        return value >= a
    if op in {"NMT", "≤", "<="}:
        return value <= a
    return {"<": value < a, ">": value > a, "=": value == a}[op]


def _test(row, record, prefix=""):
    name, criterion, value, declared, outcome = (
        _text(record.get(k)) for k in
        ("test_item", "acceptance_criteria", "reported_result", "unit", "outcome")
    )
    key = prefix + "reported_result"
    if declared and _unit(declared) not in _SUPPORTED:
        row.flag("review", "UNKNOWN_UNIT", prefix + "unit", f"Check unit ‘{declared}’ against the original.")
    if not (name or criterion or value or outcome):
        if prefix:
            row.flag("unknown", "MISSING_TEST", key, f"Missing test data at {prefix[:-1]}.")
        return
    adverse = outcome.casefold() in {"fail", "failed", "noncompliant", "non-compliant", "not compliant", "不合格"}
    if criterion.casefold() in {"not applicable", "n/a"} and value.casefold() in {"", "not applicable", "n/a"}:
        if adverse:
            row.flag("review", "ADVERSE_OUTCOME", prefix + "outcome",
                     f"{name or 'Test'}: outcome ‘{outcome}’ despite a non-applicable criterion.")
        return
    detail = f"{name or 'Test'}: result ‘{value or 'missing'}’, criterion ‘{criterion or 'missing'}’."
    matched = _evaluate(criterion, value, declared)
    if matched is None:
        if adverse:
            row.flag("review", "ADVERSE_OUTCOME", prefix + "outcome",
                     detail + f" Recorded outcome ‘{outcome}’ requires review.")
        else:
            row.flag("unknown", "NOT_COMPARABLE", key, detail + " Check the original units, method and wording.")
    elif not matched:
        row.flag("conflict", "OUTSIDE_CRITERION", key, detail + " Outside the stated limit.")
    elif adverse:
        row.flag("conflict", "OUTCOME_MISMATCH", prefix + "outcome", detail + f" Outcome states ‘{outcome}’.")


def _tests(row, remaining):
    _test(row, row.data)
    items = row.data.get("report_tests")
    if items is None or items == "":
        return 0
    if isinstance(items, str) and len(items) > 262_144:
        raise ValueError("Split report_tests into entries of at most 262,144 characters.")
    try:
        if isinstance(items, str):
            items = json.loads(items, object_pairs_hook=_unique_object, parse_constant=_bad_number,
                               parse_int=str, parse_float=str)
        if not isinstance(items, list) or not items or any(not isinstance(item, dict) for item in items):
            raise ValueError
    except (ValueError, RecursionError):
        row.flag("unknown", "INVALID_TESTS", "report_tests", "Expected a nonempty JSON array of test records with unique keys.")
        return 0
    if len(items) > _MAX_TESTS or len(items) > remaining:
        raise ValueError("Split report_tests into at most 256 entries per row and 20,000 per file.")
    for i, item in enumerate(items):
        _test(row, item, f"report_tests[{i}].")
    return len(items)


def _dates(row):
    dates = {}
    for key in ("manufacture_date", "test_date", "issue_date", "retest_date", "expiry_date"):
        if row[key]:
            try:
                parsed = date.fromisoformat(row[key])
                if parsed.isoformat() != row[key]:
                    raise ValueError
                dates[key] = parsed
            except ValueError:
                row.flag("review", "INVALID_DATE", key, f"Expected YYYY-MM-DD, found ‘{row[key]}’.")
    for start, end in (("manufacture_date", "test_date"), ("test_date", "issue_date"),
                       ("manufacture_date", "issue_date"), ("manufacture_date", "expiry_date"),
                       ("manufacture_date", "retest_date"), ("test_date", "retest_date"),
                       ("test_date", "expiry_date")):
        if start in dates and end in dates and dates[start] > dates[end]:
            row.flag("conflict", "DATE_ORDER", end, f"{end.replace('_',' ').capitalize()} {dates[end]} precedes the {start.replace('_',' ')} {dates[start]}.")


def _amounts(row):
    numbers = {}
    for key in ("labeled_amount_mg", "net_content_mg", "content_pct", "hplc_peak_area_pct", "purity_percent"):
        if not row[key]:
            continue
        unit = "mg" if key.endswith("_mg") else "%"
        match = re.fullmatch(rf"({_NUMBER})\s*(?:{unit})?", row[key])
        if not match:
            row.flag("unknown", "INVALID_VALUE", key, f"Cannot interpret ‘{row[key]}’ as {unit}.")
            continue
        value = Decimal(match[1])
        if unit == "%" and (value < 0 or (key != "content_pct" and value > 100)):
            row.flag("conflict", "INVALID_PERCENTAGE", key, f"Check {key}: {row[key]} is out of range.")
        elif value < 0 or (key == "labeled_amount_mg" and value == 0):
            row.flag("conflict", "INVALID_AMOUNT", key, f"Check {key}: {row[key]} mg.")
        else:
            numbers[key] = value
    if "purity_percent" in numbers and not row["purity_method"]:
        row.flag("unknown", "METHOD_UNKNOWN", "purity_method", "No analytical method given for the reported purity.")
    ratio = ("labeled_amount_mg", "net_content_mg", "content_pct")
    if row["content_basis"].casefold() == "label":
        row.require(*ratio)
    if all(key in numbers for key in ratio):
        if row["content_basis"].casefold() != "label":
            row.flag("unknown", "CONTENT_BASIS", "content_basis", "Confirm whether content is stated as a percentage of the label.")
            return
        pct = numbers["content_pct"]
        with localcontext() as ctx:
            ctx.prec = 60
            expected = numbers["net_content_mg"] * 100 / numbers["labeled_amount_mg"]
            rounded = expected.quantize(Decimal(1).scaleb(pct.as_tuple().exponent), rounding=ROUND_HALF_UP)
        if rounded != pct:
            row.flag("review", "CONTENT_MISMATCH", "content_pct",
                     f"Reported {pct}% vs {expected:.4f}% from the supplied amounts. Confirm precision and basis.")


def check(rows):
    """Check supplied fields against the document's own claims and limits."""
    entries = [_Row(r, i) for i, r in enumerate(rows, 1)]
    reports, tests = {}, set()
    remaining = _MAX_NESTED
    for row in entries:
        row.require("lot_id", "report_number")
        _dates(row)
        _amounts(row)
        remaining -= _tests(row, remaining)
        if not row["report_number"]:
            continue
        scope = (row.issuer, row["source_type"].casefold(), row["report_number"], row["revision"])
        for key in ("lot_id", "product_name"):
            if not row[key]:
                continue
            prior = reports.setdefault((*scope, key), row[key])
            if not _same(key, prior, row[key]):
                row.flag("conflict" if row.issuer else "review", "REPORT_CONFLICT", key,
                         f"Report {row['report_number']} lists both ‘{prior}’ and ‘{row[key]}’.")
        identity = (*scope, row["lot_id"], row["test_item"].casefold())
        if identity in tests:
            row.flag("review", "DUPLICATE_REPORT", "report_number",
                     f"Repeated report {row['report_number']} and test ‘{row['test_item'] or 'unspecified'}’ in this revision.")
        tests.add(identity)
        row.need_evidence()
    return [f for row in entries for f in row.result("No conflict found in the supplied fields.")]


_RECEIPT_LOTS = ("label_lot", "coa_lot", "packing_list_lot", "independent_lot", "lot_id")
_TRACE_FIELDS = (
    "record_id", "receipt_id", "purchase_order", "issuer", "manufacturer", "product_name",
    "coa_id", "independent_report_id", *_RECEIPT_LOTS,
)


def _report_index(reports):
    """Keep one provenance pointer per report. None marks an ambiguous identity."""
    index = {}
    for i, data in enumerate(reports, 1):
        report = _Row(data, i, "COA")
        key = report.issuer, report["report_number"]
        if not all(key):
            continue
        # Multiple test rows may describe one document, but never choose between
        # competing revisions, products, document types or lots by file order.
        identity = (report["revision"], report["product_name"].casefold(),
                    report["source_type"].casefold(), report["lot_id"])
        prior = index.setdefault(key, (identity, report))
        if prior is not None and identity != prior[0]:
            index[key] = None
    return index


def _link_report(row, index):
    key = row.issuer, row["coa_id"]
    if not all(key):
        hint = ("In the receiving log, add issuer in R7 and coa_id in S7, then copy both "
                "values from each report." if row.data.get("_receiving_log") else
                "Enter the report issuer and coa_id on the receipt. Supplier alone cannot identify the issuer.")
        row.flag("unknown", "MISSING_IDENTITY", "issuer" if not key[0] else "coa_id",
                 f"Cannot link the COA. {hint}")
        return {}
    if key not in index:
        row.flag("unknown", "NO_MATCH", "coa_id",
                 "No report matches this issuer and COA ID.")
        return {}
    if index[key] is None:
        row.flag("unknown", "AMBIGUOUS_MATCH", "coa_id",
                 "The issuer and COA ID refer to different lots, products, revisions or report types.")
        return {}
    report = index[key][1]
    if (row["product_name"] and report["product_name"]
            and not _same("product_name", row["product_name"], report["product_name"])):
        row.flag("conflict", "REPORT_PRODUCT_MISMATCH", "product_name",
                 f"Receipt product ‘{row['product_name']}’ differs from report product ‘{report['product_name']}’.")
    # Each other lot has already been checked against this reading.
    first = next((k for k in _RECEIPT_LOTS if row[k]), None)
    if not report["lot_id"]:
        row.flag("unknown", "MISSING_FIELD", "report_lot", "Missing lot ID on the linked report.")
    elif first and report["lot_id"] != row[first]:
        row.flag("conflict", "REPORT_LOT_MISMATCH", "report_lot",
                 f"Report lot ‘{report['lot_id']}’ differs from {first.replace('_',' ')} ‘{row[first]}’.")
    return {"report_source": report["_source"] or report.side, "report_row": report.line,
            "report_lot": report["lot_id"]}


def trace(rows, reports=None):
    """Check receipts and optionally link a COA table by named issuer and report ID."""
    entries = [_Row(r, i) for i, r in enumerate(rows, 1)]
    index = _report_index(reports) if reports is not None else None
    lots = defaultdict(set)
    groups = {}
    for row in entries:
        supplier = row.issuer if index is not None else row["supplier"].casefold() or row.issuer
        if supplier and row["coa_id"] and row["coa_lot"]:
            scope = (supplier, row["coa_id"])
            lots[scope].add(row["coa_lot"])
            groups[row.index] = scope
        row.require("label_lot", "coa_lot", "packing_list_lot")
        if row["independent_report_id"]:
            row.require("independent_lot")
        first = None
        for key in _RECEIPT_LOTS:
            if not row[key]:
                continue
            if first is None:
                first = key
            elif row[key] != row[first]:
                row.flag("conflict", "LOT_MISMATCH", key,
                         f"{key.replace('_',' ').capitalize()} ‘{row[key]}’ differs from {first.replace('_',' ')} ‘{row[first]}’.")
        # This specific log records direct counts rather than a pack size.
        direct = row.data.get("_receiving_log")
        keys = ("expected_vials", "received_vials") if direct else ("packs", "vials_per_pack", "received_vials")
        if any(row[k] for k in keys):
            row.require(*keys)
            for key in keys:
                if row[key] and not re.fullmatch(r"[0-9]{1,12}", row[key]):
                    row.flag("review", "INVALID_COUNT", key, f"Check {key} ‘{row[key]}’. Expected a whole count.")
            if all(re.fullmatch(r"[0-9]{1,12}", row[k]) for k in keys):
                if direct:
                    if int(row["expected_vials"]) != int(row["received_vials"]):
                        row.flag("conflict", "COUNT_MISMATCH", "received_vials",
                                 f"Received {row['received_vials']} vials. Expected {row['expected_vials']}.")
                    continue
                packs, per, received = (int(row[k]) for k in keys)
                if not packs or not per:
                    row.flag("review", "INVALID_COUNT", "packs", f"Check pack size and count: {packs} × {per}.")
                elif packs * per != received:
                    row.flag("conflict", "COUNT_MISMATCH", "received_vials",
                             f"Received {received} vials. {packs} × {per} gives {packs * per}.")
    findings = []
    for row in entries:
        if row.index in groups and len(lots[groups[row.index]]) > 1:
            row.flag("review", "COA_REUSED", "coa_id",
                     f"COA {row['coa_id']} references several lots for this supplier, including ‘{row['coa_lot']}’.")
        context = {k: row[k] for k in _TRACE_FIELDS if k in row.data}
        summary = "Supplied receipt fields agree."
        if index is not None:
            context.update(_link_report(row, index))
            summary = "Receipt fields and linked report lot agree."
        for finding in row.result(summary):
            finding.update(context)
            findings.append(finding)
    return findings


def _keys(row):
    """Keys are scoped to one issuer and test item, never file position."""
    if not row.issuer:
        return ()
    item = row["test_item"].casefold()
    keys = []
    if row["report_number"]:
        keys.append(("report", row.issuer, row["report_number"], item))
    if row["product_name"] and row["lot_id"]:
        keys.append(("lot", row.issuer, row["product_name"].casefold(), row["lot_id"], item))
    return keys


def _same(key, before, after):
    if key == "product_name":
        return before.casefold() == after.casefold()
    return before == after


def _partial_keys(row):
    """Possible counterparts for an unidentified row, never evidence of a match."""
    if row["report_number"]:
        yield row.issuer, "report", row["report_number"]
    if row["lot_id"]:
        yield row.issuer, "lot", row["lot_id"]
    if not (row["report_number"] or row["lot_id"]):
        yield row.issuer, "", ""


class _ComparisonIndex:
    """Reserve report matches before considering the product/lot fallback."""

    def __init__(self, entries):
        self.unique = {}
        self.items = defaultdict(set)
        self.incomplete = set()
        self.tables = {}
        remaining = _MAX_NESTED
        for row in entries:
            keys = _keys(row)
            if not keys:
                self.incomplete.update(_partial_keys(row))
            for key in keys:
                self.unique[key] = None if key in self.unique else row
                self.items[key[:-1]].add(key[-1])
            table, size = _test_table(row.data.get("report_tests"), remaining)
            self.tables[row.index] = table
            remaining -= size

    def partner(self, row, own):
        """Return a pair only when both rows uniquely select one another."""
        keys = _keys(row)
        if not keys or own.unique[keys[0]] is None:
            return None, ""
        for key in keys:
            if key not in self.unique:
                continue
            partner = self.unique[key]
            if not partner or own.unique[key] is None:
                break
            primary = _keys(partner)[0]
            if self.unique[primary] is None or (primary != key and primary in own.unique):
                break
            return partner, key[0]
        return None, ""

    def unmatched(self, row, own, side):
        keys = _keys(row)
        if not keys:
            row.flag("unknown", "MISSING_IDENTITY", "issuer" if not row.issuer else "report_number",
                     "Need an issuer and either a report number or a product and lot.")
            return
        # A repeated key, missing test name or incomplete potential counterpart
        # cannot establish that a record only occurs in one of the files.
        ambiguous = (
            own.unique[keys[0]] is None or any(key in self.unique for key in keys)
            or any(key[:-1] in self.items and (not key[-1] or "" in self.items[key[:-1]]) for key in keys)
            or any((issuer, kind, value) in self.incomplete
                   for issuer in (row.issuer, "")
                   for kind, value in (("report", row["report_number"]), ("lot", row["lot_id"]), ("", "")))
        )
        field = "report_number" if row["report_number"] else "lot_id"
        if ambiguous:
            row.flag("unknown", "AMBIGUOUS_MATCH", field,
                     "Cannot identify a unique counterpart. Check both files for repeated or incomplete keys.")
        else:
            row.flag("unknown", "NO_MATCH", field,
                     f"This record appears only in the {side} file under the supplied identifiers.")


def _test_table(raw, remaining):
    """Index nested tests by unique name, keeping the supplied array offsets."""
    if raw is None or raw == "":
        return {}, 0
    if isinstance(raw, str) and len(raw) > 262_144:
        raise ValueError("Split report_tests into entries of at most 262,144 characters.")
    if isinstance(raw, str):
        try:
            raw = json.loads(raw, object_pairs_hook=_unique_object, parse_constant=_bad_number,
                             parse_int=str, parse_float=str)
        except (ValueError, RecursionError):
            return None, 0
    if not isinstance(raw, list) or not raw:
        return None, 0
    if len(raw) > _MAX_TESTS or len(raw) > remaining:
        raise ValueError("Split report_tests into at most 256 entries per row and 20,000 per file.")
    table = {}
    for position, item in enumerate(raw):
        if (not isinstance(item, dict) or "report_tests" in item or not isinstance(item.get("test_item"), str)
                or not item["test_item"].strip()
                or any(not isinstance(k, str) or isinstance(v, (dict, list)) for k, v in item.items())):
            return None, len(raw)
        name = item["test_item"].strip().casefold()
        table[name] = None if name in table else (position, item)
    return table, len(raw)


def _value(record, key):
    """Keep the supplied text in exports even when matching trims spaces."""
    value = record.get(key)
    return "" if value is None else str(value)


def _field_changes(row, before, after, prefix="", methods=None):
    name = _text(after.get("test_item"))
    purity = {"hplc_peak_area_pct", "purity_percent"}
    if re.search(r"(?<![a-z])purity(?![a-z])|纯度", name, re.I):
        purity.add("reported_result")
    skip = {"report_tests", "test_item"}
    if not prefix:
        skip.update(("lot_id", "source_type"))
    left, right = methods or (_value(before, "purity_method"), _value(after, "purity_method"))
    method = left.strip().casefold()
    comparable = (method not in {"", "unknown", "n/a", "not stated", "unspecified", "-", "—"}
                  and method == right.strip().casefold())
    if not comparable and any(_text(record.get(key)) for record in (before, after) for key in purity):
        row.flag("unknown", "METHOD_UNKNOWN", prefix + "purity_method",
                 "The purity methods are missing or differ. Review the source documents before comparing values.")
        row.findings[-1].update(before_value=left, after_value=right, test_item=name)
        skip.update(purity | {"purity_method"})
    for key in sorted(before.keys() | after.keys()):
        if key.startswith("_") or key in skip:
            continue
        left, right = _value(before, key), _value(after, key)
        if _same(key, left.strip(), right.strip()):
            continue
        code = "REVISION_CHANGED" if key == "revision" and not prefix else "FIELD_CHANGED"
        label = key.replace("_", " ").capitalize()
        row.flag("review", code, prefix + key, f"{label}: ‘{left or 'missing'}’ → ‘{right or 'missing'}’.")
        row.findings[-1].update(before_value=left, after_value=right, test_item=name)


def _nested_changes(a, b, old, new):
    if old is None or new is None:
        b.flag("unknown", "INVALID_TESTS", "report_tests",
               "Use a nonempty JSON array of flat test records with a test_item name and unique keys.")
        return
    for name in sorted(old.keys() | new.keys()):
        if (name in old and old[name] is None) or (name in new and new[name] is None):
            b.flag("unknown", "AMBIGUOUS_MATCH", "report_tests",
                   f"Repeated test name ‘{name}’. Compare the original test tables manually.")
            b.findings[-1]["test_item"] = name
            continue
        if name not in old or name not in new:
            added = name in new
            pos, test = (new if added else old)[name]
            item = test["test_item"]
            side = "later" if added else "earlier"
            b.flag("review", "TEST_ADDED" if added else "TEST_REMOVED", f"report_tests[{pos}].test_item",
                   f"Test ‘{item}’ appears only in the {side} test table.")
            b.findings[-1].update(test_item=item, before_value="" if added else item, after_value=item if added else "")
            continue
        _, before = old[name]
        pos, after = new[name]
        methods = (_value(before, "purity_method") or a["purity_method"],
                   _value(after, "purity_method") or b["purity_method"])
        _field_changes(b, before, after, f"report_tests[{pos}].", methods)


def _changes(a, b, old, new):
    """Stop before comparing results across conflicting identities or sources."""
    if not a["lot_id"] or not b["lot_id"]:
        b.flag("unknown", "MISSING_FIELD", "lot_id", "Missing lot ID on one or both records.")
    for key in ("lot_id", "product_name"):
        if a[key] and b[key] and not _same(key, a[key], b[key]):
            b.flag("conflict", "IDENTITY_CHANGED", key, f"Report {b['report_number']}: {key} ‘{a[key]}’ vs ‘{b[key]}’.")
    if a["source_type"] != b["source_type"]:
        b.flag("review", "SOURCE_CHANGED", "source_type",
               f"Different report sources: ‘{a['source_type'] or 'missing'}’ vs ‘{b['source_type'] or 'missing'}’. Check the link manually.")
    if any(f["code"] in {"IDENTITY_CHANGED", "SOURCE_CHANGED"} for f in b.findings):
        return
    _field_changes(b, a.data, b.data)
    _nested_changes(a, b, old, new)
    b.need_evidence(comparison=True)


def _comparison_results(a, b, basis):
    """Attach machine-readable direction and both sources to each observation."""
    row = b or a
    side = "later" if b else "earlier"
    before, after = a.data if a else {}, b.data if b else {}
    context = {"match_basis": basis, "side": side}
    if a and b:
        context.update(previous_source=a["_source"] or a.side, previous_row=a.line)
    for field, label in (("revision", "revision"), ("lot_id", "lot"), ("report_number", "report")):
        context["before_" + label] = _value(before, field)
        context["after_" + label] = _value(after, field)
    for finding in row.result("Supplied record fields are unchanged."):
        kind = {"ok": "unchanged", "unknown": "unresolved"}.get(finding["severity"], "changed")
        if finding["code"] == "NO_MATCH":
            kind = side + "_only"
        finding.update(context, change_type=kind)
        finding.setdefault("test_item", row["test_item"])
        # A malformed or ambiguous table has no single comparable field value.
        field = "" if finding["field"] == "report_tests" else finding["field"]
        finding.setdefault("before_value", _value(before, field))
        finding.setdefault("after_value", _value(after, field))
        yield finding


def compare(left, right):
    """Compare earlier and later records without matching by position or inferring quality."""
    old = [_Row(r, i, "A") for i, r in enumerate(left, 1)]
    new = [_Row(r, i, "B") for i, r in enumerate(right, 1)]
    prior, later = _ComparisonIndex(old), _ComparisonIndex(new)
    findings, matched = [], set()
    # A long report ID or revision can be repeated thousands of times by a
    # field-level comparison. Bound the expanded result before serialization.
    text_remaining = 32 * 1024 * 1024

    def collect(a, b, basis=""):
        nonlocal text_remaining
        for finding in _comparison_results(a, b, basis):
            if len(findings) >= 50_000:
                raise ValueError("Over 50,000 findings. Split the input into smaller files.")
            text_remaining -= sum(len(v.encode("utf-8")) for v in finding.values() if isinstance(v, str))
            if text_remaining < 0:
                raise ValueError("Comparison text exceeds 32 MiB. Split the input into smaller files.")
            findings.append(finding)

    for b in new:
        a, basis = prior.partner(b, later)
        if a:
            matched.add(a.index)
            _changes(a, b, prior.tables[a.index], later.tables[b.index])
        else:
            prior.unmatched(b, later, "later")
        collect(a, b, basis)
    for a in old:
        if a.index not in matched:
            later.unmatched(a, prior, "earlier")
            collect(a, None)
    return findings
