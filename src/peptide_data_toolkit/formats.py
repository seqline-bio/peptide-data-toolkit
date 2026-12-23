"""Bounded local record I/O. Values are preserved as text, never evaluated."""

from __future__ import annotations

import csv
import io
import json
import re
import zipfile
from datetime import date, datetime, time
from decimal import Decimal
from itertools import chain
from typing import Iterable

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 10_000
MAX_COLUMNS = 256
MAX_WORKBOOK = 32 * 1024 * 1024
MAX_XLSX_CELLS = 250_000
MAX_XLSX_TEXT = 8 * 1024 * 1024
_PERCENT_FIELDS = {"hplc_peak_area_pct", "purity_percent", "content_pct"}
_PLAIN_NUMBER = re.compile(r"(?:#+,)*(?:#+0?|0)(?:\.[#0]+)?(?:[Ee][+-]?0+)?")

# Map only known equivalents. A purity value with an unspecified method must
# never become an HPLC peak area, nor is a report identifier a batch number.
_NAMES = {
    "product_name": ("product", "compound", "peptide name", "产品名称", "品名", "产品"),
    "lot_id": ("batch_id", "lot", "batch", "batch no", "batch #", "lot no", "lot #",
               "lot number", "batch number", "批号", "生产批号", "批次号"),
    "report_number": ("test_id", "report no", "report id", "coa no", "certificate no",
                      "报告编号", "报告号", "证书编号"),
    "issuer": ("report issuer", "签发机构"),
    "manufacturer": ("manufacturer name", "生产厂家", "生产商", "厂家"),
    "source_type": ("report type", "报告类型", "来源类型"),
    "revision": ("presentation_revision", "version", "版本", "修订号"),
    "labeled_amount_mg": ("claimed_dose_mg", "label claim (mg)", "nominal amount (mg)",
                          "labeled amount (mg)", "标称量(mg)", "标称规格(mg)"),
    "net_content_mg": ("measured_dose_mg", "actual content (mg)", "net content (mg)",
                       "实测含量(mg)", "实际含量(mg)", "装量(mg)"),
    "content_pct": ("content (%)", "content (% of label)", "含量(%)", "标示量百分比"),
    "content_basis": ("含量基准",),
    "hplc_peak_area_pct": ("hplc peak area (%)", "HPLC峰面积(%)"),
    "purity_percent": ("purity (%)", "纯度(%)"),
    "purity_method": ("purity test method", "纯度检测方法"),
    "manufacture_date": ("manufacturing date", "mfg date", "production date", "生产日期"),
    "test_date": ("tested on", "testing date", "date tested", "检测日期", "检验日期"),
    "issue_date": ("issued on", "date issued", "签发日期", "出具日期"),
    "retest_date": ("retest on", "复验日期", "复检日期"),
    "expiry_date": ("expiration date", "exp date", "expires on", "有效期至", "失效日期"),
    "test_item": ("test name", "检测项目", "检验项目"),
    "acceptance_criteria": ("acceptance criterion", "接受标准", "判定标准"),
    "reported_result": ("test result", "result", "检测结果", "检验结果"),
    "report_tests": ("检测明细",),
    "outcome": ("结论",),
    "unit": ("units", "单位"),
    "record_id": ("记录编号",),
    "purchase_order": ("po number", "po no", "采购订单号"),
    "receipt_id": ("收货编号",),
    "label_lot": ("vial lot", "label batch", "瓶签批号", "标签批号"),
    "coa_lot": ("coa batch", "COA批号", "报告批号"),
    "packing_list_lot": ("packing lot", "packing list batch", "装箱单批号"),
    "independent_lot": ("independent report lot", "第三方批号"),
    "packs": ("pack count", "盒数"),
    "vials_per_pack": ("每盒瓶数",),
    "received_vials": ("vials received", "实收瓶数"),
    "coa_id": ("COA编号",),
}


def _key(name: str) -> str:
    return re.sub(r"[\s._-]+", "", name.casefold().replace("（", "(").replace("）", ")"))


_ALIASES = {_key(name): field for field, names in _NAMES.items() for name in (field, *names)}


class _Headers:
    """Resolve each table's headers and optionally collect a conversion preview."""

    def __init__(self, mapping=None, *, preserve=False, preview=False):
        if preserve and mapping:
            raise ValueError("Choose either preserve_headers or a custom mapping.")
        if mapping is not None and (not isinstance(mapping, dict) or not all(
            isinstance(k, str) and k.strip() and isinstance(v, str) and v.strip()
            and not v.strip().startswith("_") for k, v in mapping.items()
        )):
            raise ValueError("Map source headers to nonempty names without a leading underscore.")
        self.overrides = mapping or {}
        self.preserve = preserve
        self.fields = {} if preview else None

    def resolve(self, headers):
        outputs = {}
        for original in headers:
            name = original.strip()
            if self.preserve:
                output, status = original, "unchanged"
            elif original in self.overrides or name in self.overrides:
                key = original if original in self.overrides else name
                # An identity override keeps an untouched original header when
                # the user renames a different column in the editor.
                target = self.overrides[key]
                output = original if target == original else target.strip()
                status = "custom"
            else:
                field = _ALIASES.get(_key(name))
                output = field or name
                status = "unrecognized"
                if field:
                    status = "unchanged" if output == original else "mapped"
            if not name or output.strip().startswith("_"):
                raise ValueError("Column names must be nonempty and cannot start with '_'.")
            if output in outputs:
                raise ValueError(f"Multiple columns map to '{output}' ({outputs[output]!r} and {original!r}). "
                                 "Rename them or provide a mapping.")
            outputs[output] = original
            # JSON rows may have different aliases for the same field. Check
            # collisions per record but show every distinct original name.
            if self.fields is not None and original not in self.fields:
                self.fields[original] = {"original": original, "output": output, "status": status}
            if len(outputs) > MAX_COLUMNS or (self.fields is not None and len(self.fields) > MAX_COLUMNS):
                raise ValueError(f"At most {MAX_COLUMNS} columns are supported.")
        return list(outputs)


def _text(value):
    if value is None:
        return ""
    if isinstance(value, (list, dict, bool)):
        return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    return str(value)


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key '{key}'.")
        result[key] = value
    return result


def _bad_number(value):
    raise ValueError(f"Invalid JSON number '{value}'.")


def _json_rows(text, mapping):
    raw = json.loads(text, object_pairs_hook=_unique_object, parse_constant=_bad_number,
                     parse_float=str, parse_int=str)
    if isinstance(raw, dict):
        arrays = [raw[k] for k in ("records", "rows", "data", "items", "results")
                  if isinstance(raw.get(k), list)]
        if len(arrays) == 1:
            raw = arrays[0]
    if not isinstance(raw, list):
        raise ValueError("Expected a JSON array of records or a single records/data array.")
    for pos, row in enumerate(raw, 1):
        if not isinstance(row, dict) or not row:
            raise ValueError(f"JSON record {pos} must be a nonempty object.")
        yield pos, dict(zip(mapping.resolve(row), map(_text, row.values())))


def _csv_rows(text, fmt):
    lines = io.StringIO(text, newline="")
    reader = csv.reader(lines, delimiter="\t" if fmt == "tsv" else ",", strict=True)
    try:
        while True:
            start = reader.line_num + 1
            row = next(reader, None)
            if row is None:
                return
            if row:
                yield start, row
    except csv.Error as exc:
        raise ValueError(f"Invalid delimited text near line {reader.line_num}: {exc}") from exc


def _openpyxl():
    try:
        import openpyxl
    except ImportError as exc:
        raise ValueError("XLSX requires the optional openpyxl package.") from exc
    return openpyxl


def _preflight(stream):
    with zipfile.ZipFile(stream) as archive:
        files = archive.infolist()
        if len(files) > 256 or sum(f.file_size for f in files) > MAX_WORKBOOK:
            raise ValueError("Workbook exceeds 256 entries or 32 MiB uncompressed.")
        if len(set(archive.namelist())) != len(files):
            raise ValueError("Duplicate workbook entries are not supported.")
        for entry in files:
            name = entry.filename.lower()
            if entry.flag_bits & 1 or name.endswith(".bin") or name.startswith("xl/externallinks/"):
                raise ValueError("Encrypted files, macros and external workbook links are unsupported.")
            if name.endswith((".xml", ".rels")):
                xml = archive.read(entry)
                if b"\x00" in xml or re.search(rb"<!\s*(DOCTYPE|ENTITY)\b", xml, re.I):
                    raise ValueError("Unsafe XML in workbook.")
                if name.startswith("xl/worksheets/"):
                    # Bound sparse references before openpyxl fills the intervening cells.
                    for ref in re.finditer(rb"""\br\s*=\s*["']([A-Za-z]*)(\d+)["']""", xml):
                        col, row = ref.groups()
                        if len(col) > 2 or (len(col) == 2 and col.upper() > b"IV") or int(row) > MAX_ROWS + 1:
                            raise ValueError("Worksheet exceeds 10,000 rows or 256 columns.")


def _cell_text(cell, field=""):
    value = cell.value
    if cell.data_type in ("f", "e"):
        raise ValueError(f"Formula or error at {cell.coordinate}. Export values only.")
    # A custom mask can supply the only visible lot prefix, unit or limit.
    # Some malformed numeric masks containing "m" are even read as dates.
    numeric = type(value) in (int, float)
    mask = cell.number_format or ""
    if numeric or (cell.data_type == "d" and mask.lstrip().startswith(("0", "#"))):
        if numeric and re.fullmatch(r"0{2,64}", mask) and int(value) == value:
            return ("-" if value < 0 else "") + str(abs(int(value))).zfill(len(mask))
        if "%" in mask:
            if not numeric or not re.fullmatch(r"[#0]+(?:\.[#0]+)?%", mask):
                raise ValueError(
                    f"Unsupported percentage format at {cell.coordinate}. "
                    "Use a simple percentage format such as 0.00% or export text."
                )
            # A generic result such as "99.2%" must keep its unit. Only a
            # column already defined in percentage points can omit the sign.
            points = format((Decimal(str(value)) * 100).normalize(), "f")
            return points if _ALIASES.get(_key(field)) in _PERCENT_FIELDS else points + "%"
        if not numeric or (mask.lower() not in ("", "general", "@") and not _PLAIN_NUMBER.fullmatch(mask)):
            raise ValueError(
                f"Unsupported number format at {cell.coordinate}. "
                "Save the displayed value as text to preserve any prefix, padding, unit or limit."
            )
    if isinstance(value, datetime):
        return value.date().isoformat() if value.time() == time.min else value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return _text(value)


def _sheet_rows(sheet):
    sheet.reset_dimensions()
    for line, cells in enumerate(sheet.iter_rows(), 1):
        if any(c.value is not None for c in cells):
            yield line, cells


def _single_sheet_rows(sheets):
    used = False
    for sheet in sheets:
        rows = _sheet_rows(sheet)
        first = next(rows, None)
        if first is None:
            continue
        if used:
            raise ValueError("Use a workbook with one nonempty worksheet.")
        used = True
        yield first
        yield from rows


def _trace_sheet(sheet, filename, mapping, required, limit):
    source = f"{filename}#{sheet.title}"
    try:
        rows = _collect(_table_rows(_sheet_rows(sheet), mapping, True), source, limit)
    except ValueError as exc:
        raise ValueError(f"{sheet.title}: {exc}") from exc
    missing = [field for field in required if field not in rows[0]]
    if not {"issuer", "manufacturer", "report_source"}.intersection(rows[0]):
        missing.append("issuer")
    if missing:
        raise ValueError(f"{sheet.title}: missing columns {', '.join(missing)}.")
    return rows


_RECEIVING_HEADERS = (
    "Receipt ID", "Purchase order", "Received", "Item", "Spec.", "Label lot", "COA lot",
    "Packing list lot", "Lot check", "Expected vials", "Received vials", "Variance (vials)",
    "Packaging", "Decision", "Issue ID", "Receiver",
)


def _receiving_rows(rows, mapping):
    """Trace the published Goods receiving log. Never use cached formula results."""
    fields = None
    for line, cells in rows:
        # Only the two original, row-specific helper formulas may be skipped.
        # Check even unused template rows and the preamble for formulas/errors.
        helpers = {
            10: (f'=IF(COUNTA(B{line}:I{line})=0,"",IF(COUNTBLANK(G{line}:I{line})>0,'
                 f'"Missing lot",IF(AND(EXACT(G{line},H{line}),EXACT(G{line},I{line})),"Match","Mismatch")))'),
            13: f'=IF(COUNT(K{line}:L{line})=2,L{line}-K{line},"")',
        }
        values = [
            "" if line >= 8 and col in helpers and cell.data_type == "f" and cell.value == helpers[col]
            else _cell_text(cell)
            for col, cell in enumerate(cells, 1)
        ]
        while values and not values[-1]:
            values.pop()
        if not values:
            continue
        if values.pop(0):
            raise ValueError(f"Receiving: unexpected data in A{line}. Keep column A empty.")
        if line < 7:
            if line not in (2, 3, 5) or len(values) > (2 if line == 3 else 1):
                raise ValueError(f"Receiving: unexpected data before the header in row {line}.")
            continue
        if line == 7:
            headers = tuple(" ".join(v.split()) for v in values)
            if headers not in (_RECEIVING_HEADERS, _RECEIVING_HEADERS + ("issuer", "coa_id")):
                raise ValueError("Receiving: keep the original B7:Q7 headers. For report linking, "
                                 "append issuer in R7 and coa_id in S7.")
            fields = _Headers({"Received": "received_date", "Item": "product_name",
                               "Spec.": "specification", "Expected vials": "expected_vials",
                               **mapping.overrides}).resolve(headers)
            continue
        if fields is None:
            raise ValueError("Receiving: missing Goods receiving log headers in row 7.")
        if len(values) > len(fields):
            raise ValueError(f"Receiving: unexpected data beyond the columns in row {line}.")
        if any(v.strip() for v in values):
            values.extend([""] * (len(fields) - len(values)))
            record = dict(zip(fields, values))
            record["_receiving_log"] = True
            yield line, record


def _read_xlsx(data, filename, mapping, trace):
    lib = _openpyxl()
    try:
        stream = io.BytesIO(data)
        _preflight(stream)
        book = lib.load_workbook(stream, read_only=True, data_only=False, keep_links=False)
        try:
            sheets = {s.title.casefold(): s for s in book.worksheets}
            if len(sheets) != len(book.worksheets):
                raise ValueError("Worksheet names must be unique.")
            # Decide from the names before checking for empty sheets. A blank
            # COAs tab must never disable the requested cross-check silently.
            if trace and "receipts" in sheets and "coas" in sheets:
                for name, sheet in sheets.items():
                    if name not in ("receipts", "coas") and next(_sheet_rows(sheet), None):
                        raise ValueError(f"Unexpected nonempty worksheet '{sheet.title}'. "
                                         "Use only Receipts and COAs.")
                receipts = _trace_sheet(sheets["receipts"], filename, mapping,
                                        ("coa_id", "label_lot", "coa_lot", "packing_list_lot"), MAX_ROWS)
                reports = _trace_sheet(sheets["coas"], filename, mapping, ("report_number", "lot_id"),
                                       MAX_ROWS - len(receipts))
                return receipts, reports
            if trace and len(sheets) == 1 and "receiving" in sheets:
                sheet = sheets["receiving"]
                rows = _sheet_rows(sheet)
                first = next(rows, None)
                if (first and first[0] == 2 and len(first[1]) > 1
                        and first[1][1].value == "Goods receiving log"):
                    records = _receiving_rows(chain([first], rows), mapping)
                    return _collect(records, f"{filename}#{sheet.title}"), None
            records = _table_rows(_single_sheet_rows(book.worksheets), mapping, True)
            return _collect(records, filename), None
        finally:
            book.close()
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Unable to read XLSX. Check that the workbook is valid.") from exc


_TRACE_CSV_HEADERS = frozenset({
    "record_id", "purchase_order", "receipt_id", "received_date", "supplier", "item", "specification",
    "packs", "vials_per_pack", "received_vials", "label_lot", "coa_id", "coa_lot", "packing_list_id",
    "packing_list_revision", "packing_list_lot", "independent_report_id", "discrepancy_id",
    "decision", "follow_up",
})


def _table_rows(rows, mapping, xlsx, *, trace_csv=False):
    fields = None
    for line, values in rows:
        if xlsx:
            values = [_cell_text(cell, fields[i] if fields and i < len(fields) else "")
                      for i, cell in enumerate(values)]
            while values and not values[-1]:
                values.pop()
            if not values:
                continue
        if fields is None:
            fields = mapping.resolve(values)
            # Only the published receipt CSV defines "item" as the product.
            # Respect explicit mappings and any existing product column.
            if (trace_csv and "item" not in mapping.overrides and "product_name" not in fields
                    and _TRACE_CSV_HEADERS.issubset(v.strip() for v in values)):
                fields[fields.index("item")] = "product_name"
            continue
        if xlsx and len(values) < len(fields):
            values.extend([""] * (len(fields) - len(values)))
        if len(values) != len(fields):
            raise ValueError(f"Row {line} has {len(values)} cells, expected {len(fields)}.")
        if any(v.strip() for v in values):
            yield line, dict(zip(fields, values))


def load_records(data: bytes, filename: str, mapping: dict[str, str] | None = None) -> list[dict]:
    """Load CSV, TSV, JSON, or one XLSX sheet. Override aliases by exact source header."""
    return _load(data, filename, _Headers(mapping), trace=False)[0]


def convert_records(
    data: bytes, filename: str, mapping: dict[str, str] | None = None, *, preserve_headers: bool = False
) -> tuple[list[dict], list[dict[str, str]]]:
    """Return text records and a first-seen list of original, output and status fields.

    Preserve original column names or apply custom overrides before the standard
    aliases. Identical output names in the same record are always rejected.
    """
    headers = _Headers(mapping, preserve=preserve_headers, preview=True)
    records, _ = _load(data, filename, headers, trace=False)
    return records, list(headers.fields.values())


def load_trace_records(
    data: bytes, filename: str, mapping: dict[str, str] | None = None
) -> tuple[list[dict], list[dict] | None]:
    """Return receipt rows and optional COAs from a named two-sheet workbook."""
    return _load(data, filename, _Headers(mapping), trace=True)


def distinguish_sources(first, second):
    """Make row references unambiguous after normalizing both source basenames."""
    if first and second and first[0]["_source"] == second[0]["_source"]:
        for prefix, group in (("A", first), ("B", second)):
            for row in group:
                row["_source"] = prefix + " - " + row["_source"]


def _load(data, filename, mapping, *, trace):
    if len(data) > MAX_BYTES:
        raise ValueError("Input exceeds 5 MiB.")
    filename = str(filename).replace("\\", "/").split("/")[-1].strip()
    fmt = filename.rsplit(".", 1)[-1].lower()
    if fmt == "xlsx":
        return _read_xlsx(data, filename, mapping, trace)
    if fmt in ("csv", "tsv", "json"):
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("Please save delimited text and JSON as UTF-8.") from exc
        if "\x00" in text:
            raise ValueError("Unexpected null byte in text input.")
        records = (_json_rows(text, mapping) if fmt == "json"
                   else _table_rows(_csv_rows(text, fmt), mapping, False, trace_csv=trace and fmt == "csv"))
    else:
        raise ValueError("Choose a CSV, TSV, JSON, or XLSX file.")
    return _collect(records, filename), None


def _collect(records, filename, limit=MAX_ROWS):
    result = []
    fields = set()
    try:
        for pos, row in records:
            fields.update(row)
            if len(fields) > MAX_COLUMNS or len(result) >= limit:
                raise ValueError("Input exceeds 10,000 records or 256 columns.")
            row.update(_source=filename, _row=pos)
            result.append(row)
    except RecursionError as exc:
        raise ValueError("JSON structure is too deeply nested.") from exc
    if not result:
        raise ValueError("The file contains no data records.")
    return result


def _csv_safe(value):
    text = _text(value)
    if "\x00" in text:
        raise ValueError("CSV and TSV cannot preserve a null byte on import. Use JSON instead.")
    if text.startswith(("\t", "\n", "\r")):
        return "'" + text
    if re.match(r"^[\s\ufeff]*[=+\-@＝＋－＠]", text):
        if not re.fullmatch(r"[+-]?[0-9]+(?:\.[0-9]+)?", text):
            return "'" + text
    return text


def _write_xlsx(rows):
    lib = _openpyxl()
    book = lib.Workbook()
    sheet = book.active
    header_fill = lib.styles.PatternFill("solid", fgColor="122441")
    header_font = lib.styles.Font(bold=True, color="FFFFFF")
    wrapped = lib.styles.Alignment(wrap_text=True, vertical="top")
    widths = {}
    text_bytes = 0
    for i, row in enumerate(rows, 1):
        for j, value in enumerate(row, 1):
            text = _text(value)
            if not text:
                continue  # Avoid allocating an openpyxl Cell for each empty intersection.
            text_bytes += len(text.encode("utf-8"))
            if text_bytes > MAX_XLSX_TEXT:
                raise ValueError("XLSX text exceeds 8 MiB. Use CSV or JSON instead.")
            if len(text) > 32767:
                raise ValueError("A cell exceeds Excel's 32,767 character limit. Use JSON instead.")
            if re.search(r"[\x00-\x08\x0b-\x0c\x0e-\x1f\ufffe\uffff]", text):
                raise ValueError("Unsupported XML control character. Use JSON instead.")
            cell = sheet.cell(i, j, text)
            cell.data_type = "s"  # Literal strings, even for values beginning with '='.
            widths[j] = max(widths.get(j, 14), min(60, len(text) + (6 if i == 1 else 3)))
            if i == 1:
                cell.fill = header_fill
                cell.font = header_font
            if len(text) > 57 or "\n" in text:
                cell.alignment = wrapped
    if widths:
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        sheet.row_dimensions[1].height = 24
        for index, width in widths.items():
            sheet.column_dimensions[lib.utils.get_column_letter(index)].width = width
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def export_records(rows: Iterable[dict], fmt: str) -> bytes:
    """Export records or findings. Metadata beginning with '_' stays private."""
    fmt = fmt.lower().lstrip(".")
    records, headers = [], {}
    for row in rows:
        public = {k: v for k, v in row.items() if not k.startswith("_")}
        records.append(public)
        if fmt != "json":
            headers.update(dict.fromkeys(public))
        if fmt == "xlsx" and (len(records) > MAX_ROWS or len(headers) > MAX_COLUMNS
                              or len(records) * len(headers) > MAX_XLSX_CELLS):
            raise ValueError(
                "XLSX exceeds 10,000 rows, 256 columns or 250,000 cells. "
                "Split the export or use CSV or JSON instead."
            )
    if fmt == "json":
        return (json.dumps(records, ensure_ascii=False, allow_nan=False, indent=2) + "\n").encode()
    columns = list(headers)

    def matrix():
        yield columns
        for position, record in enumerate(records, 1):
            # A JSON object can represent an entirely blank record. Table
            # readers skip blank lines and Excel omits empty trailing rows.
            if not any(_text(value).strip() for value in record.values()):
                raise ValueError(
                    f"Record {position} has only blank values and could disappear when reimported. "
                    "Use JSON or add a record ID."
                )
            yield [record.get(k, "") for k in columns]

    if fmt == "xlsx":
        return _write_xlsx(matrix())
    if fmt in ("csv", "tsv"):
        if len(set(map(_csv_safe, columns))) != len(columns):
            raise ValueError("Spreadsheet safety prefixes create duplicate headers. "
                             "Rename them or use JSON or XLSX.")
        stream = io.StringIO(newline="")
        writer = csv.writer(stream, delimiter="\t" if fmt == "tsv" else ",")
        writer.writerows([_csv_safe(v) for v in row] for row in matrix())
        return stream.getvalue().encode("utf-8-sig")
    raise ValueError("Choose CSV, TSV, JSON, or XLSX for export.")
