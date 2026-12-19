"""Executed in a dedicated Pyodide worker. Inputs and results stay in memory."""
import json
from pathlib import Path
from peptide_data_toolkit import check, trace, compare, load_records, load_trace_records, export_records

results = []


def dispatch(payload):
    global results
    sources.clear()
    results = []
    opts = json.loads(payload)
    mode = opts["mode"]
    docs = []
    files = [Path(f"/tmp/input{index}") for index in range(len(opts["inputs"]))]
    try:
        for index, (file, name) in enumerate(zip(files, opts["inputs"])):
            if mode == "trace" and index == 0:
                receipts, reports = load_trace_records(file.read_bytes(), name)
                docs.append(receipts)
                if reports is not None:
                    if len(opts["inputs"]) > 1:
                        raise ValueError("Use a receipt-only file with a separate COA table.")
                    docs.append(reports)
            else:
                docs.append(load_records(file.read_bytes(), name))
    finally:
        for file in files:
            file.unlink(missing_ok=True)
    if mode == "compare":
        results = compare(*docs)
    elif mode == "convert":
        results = docs[0]
    elif mode == "trace":
        results = trace(*docs)
    else:
        results = check(docs[0])
    if len(results) > 50000:
        results = []
        raise ValueError("Over 50,000 findings. Split the input into smaller files.")
    columns = list(dict.fromkeys(key for r in docs[0] for key in r if not key.startswith("_")))
    # Keep the full records in Python for export and on-demand detail views.
    for doc in docs:
        for row in doc:
            sources[(row["_source"], row["_row"])] = row
    if mode == "convert":
        table = [{k: str(v)[:200] for k, v in r.items()} for r in results]
    else:
        table = []
        for r in results:
            record = sources.get((r["source"], r["row"]), {})
            reference = next((record[k] for k in ("label_lot", "lot_id", "report_number", "record_id")
                              if record.get(k)), "")
            table.append({**r, "reference": str(reference)[:180], "message": r["message"][:1200]})
    return json.dumps({"rows":table, "columns":columns, "counts":[len(doc) for doc in docs]}, ensure_ascii=False)


sources = {}


def details(index):
    entry = results[index]
    row = sources[(entry.get("_source", entry.get("source")), entry.get("_row", entry.get("row")))]
    def clean(r):
        return {k: v for k, v in r.items() if not k.startswith("_")}
    prior = sources.get((entry.get("previous_source"), entry.get("previous_row")))
    report = sources.get((entry.get("report_source"), entry.get("report_row")))
    return json.dumps({"record":clean(row), "before":clean(prior) if prior else None,
                       "source":row["_source"], "line":row["_row"],
                       "finding":entry.get("message", "")[:1200] if "code" in entry else "",
                       "reportSource":entry.get("report_source"), "reportLine":entry.get("report_row"),
                       "report":clean(report) if report else None}, ensure_ascii=False)


def export(fmt):
    Path("/tmp/output").write_bytes(export_records(results, fmt))
