"""Executed in a dedicated Pyodide worker. Inputs and results stay in memory."""
import json
from pathlib import Path
from peptide_data_toolkit import (
    check, trace, compare, convert_records, load_records, load_trace_records, export_records,
)
from peptide_data_toolkit.formats import distinguish_sources

results = []
sources = {}
operation = ""


def dispatch(payload):
    global results, sources, operation
    opts = json.loads(payload)
    mode = opts["mode"]
    docs = []
    fields, warning = [], ""
    preserve = opts.get("preserve", False)
    files = [Path(f"/tmp/input{index}") for index in range(len(opts["inputs"]))]
    try:
        for index, (file, name) in enumerate(zip(files, opts["inputs"])):
            data = file.read_bytes()
            if mode == "convert":
                try:
                    records, fields = convert_records(data, name, opts.get("mapping"), preserve_headers=preserve)
                except ValueError as error:
                    # Two different input headers can share a suggested name.
                    # Show the original columns intact so the user can disambiguate them.
                    if (not opts.get("initial") or not str(error).startswith("Multiple columns map to")):
                        raise
                    records, fields = convert_records(data, name, preserve_headers=True)
                    preserve = True
                    warning = "Two columns share a suggested name. We kept the original headers. Edit the names to separate them."
                docs.append(records)
            elif mode == "trace" and index == 0:
                receipts, reports = load_trace_records(data, name)
                docs.append(receipts)
                if reports is not None:
                    if len(opts["inputs"]) > 1:
                        raise ValueError("Use a receipt-only file with a separate COA table.")
                    docs.append(reports)
            else:
                docs.append(load_records(data, name))
    finally:
        for file in files:
            file.unlink(missing_ok=True)

    if len(docs) == 2:
        distinguish_sources(*docs)
    if mode == "compare":
        findings = compare(*docs)
    elif mode == "convert":
        findings = docs[0]
    elif mode == "trace":
        findings = trace(*docs)
    else:
        findings = check(docs[0])
    if len(findings) > 50000:
        raise ValueError("Over 50,000 findings. Split the input into smaller files.")
    columns = list(dict.fromkeys(key for r in docs[0] for key in r if not key.startswith("_")))
    by_source = {(r["_source"], r["_row"]): r for doc in docs for r in doc}
    # Keep complete values in Python. Truncation is for the table preview only.
    if mode == "convert":
        table = [{k: preview(v) for k, v in r.items()} for r in findings]
    else:
        table = []
        for r in findings:
            record = by_source[(r["source"], r["row"])]
            reference = next((record[k] for k in ("label_lot", "lot_id", "report_number", "record_id")
                              if record.get(k)), "")
            item = {**r, "reference": preview(reference), "message": preview(r["message"], 1200)}
            if mode == "compare":
                item["reference"] = preview(item["after_lot"] or item["before_lot"])
                item["product"] = preview(record.get("product_name", ""))
                item["issuer"] = preview(record.get("issuer") or record.get("manufacturer") or record.get("report_source", ""))
                for key in ("before_value", "after_value", "before_report", "after_report", "before_lot",
                            "after_lot", "test_item", "field"):
                    item[key] = preview(item[key])
            table.append(item)
    response = json.dumps({"rows": table, "columns": columns, "counts": [len(doc) for doc in docs],
                           "fields": fields, "preserve": preserve, "warning": warning}, ensure_ascii=False)
    # Only replace the prior preview/export after a new mapping succeeds.
    results, sources, operation = findings, by_source, mode
    return response


def preview(value, limit=200):
    value = str(value)
    return value if len(value) <= limit else value[:limit] + "…"


def details(index):
    entry = results[index]
    row = sources[(entry.get("_source", entry.get("source")), entry.get("_row", entry.get("row")))]

    def clean(r):
        return {k: v for k, v in r.items() if not k.startswith("_")}

    if operation == "convert":
        return json.dumps({"record": clean(row)}, ensure_ascii=False)
    prior = sources.get((entry.get("previous_source"), entry.get("previous_row")))
    report = sources.get((entry.get("report_source"), entry.get("report_row")))
    related = []
    if operation == "compare":
        related = [{k: f[k] for k in ("field", "code", "change_type", "message", "test_item",
                                       "before_value", "after_value")}
                   for f in results if (f["source"], f["row"]) == (entry["source"], entry["row"])]
    return json.dumps({"record": clean(row), "before": clean(prior) if prior else None,
                       "source": row["_source"], "line": row["_row"], "changes": related,
                       "finding": entry["message"][:1200],
                       "reportSource": entry.get("report_source"), "reportLine": entry.get("report_row"),
                       "report": clean(report) if report else None}, ensure_ascii=False)


def export(fmt, selection):
    indices = json.loads(selection)
    selected = results if indices is None else [results[i] for i in indices]
    Path("/tmp/output").write_bytes(export_records(selected, fmt))
