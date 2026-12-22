---
title: How to Check a Peptide COA in Excel or CSV
description: Check peptide COA tables in your browser or with Python. Try a fictional Excel example, trace a lot mismatch to its source rows and export the findings.
---

# How to Check a Peptide COA in Excel or CSV

Use [Peptide Data Toolkit](https://tools.seqline.bio/) to check a peptide certificate of analysis (COA) against the dates, quantities and limits in your table. This open-source software from [SeqLine Bio](https://seqline.bio/about) processes your files locally. You can use the browser without an account or a Python installation.

## Check a COA table

1. Prepare an Excel (.xlsx), CSV, TSV or JSON table with [one record per report or test](data.md#prepare-records-for-review). Keep the original document.
2. Open the [peptide COA checker](https://tools.seqline.bio/). Select your table to replace the fictional sample and start the check.
3. Open a finding to see the source row. Check the values against the original before acting on a flag.
4. Use **Export** for CSV, Excel or JSON. Filters change the view. Exports include every result row, subject to the [output limits](data.md#data-contracts-and-output).

### Can I check a PDF certificate directly?

The checker reads structured tables. Copy the relevant fields from the PDF or scan into a table and verify the transcription against the original before importing. Check [who issued the report and who supplied the sample](https://seqline.bio/quality#report-sources) before treating a result as independent evidence.

## Trace a lot mismatch in a fictional workbook

Open the [batch traceability demo](https://tools.seqline.bio/batch-traceability/), search for `PO-1044` and open the matching record. In this fictional example, the label, receipt COA and packing list in **Receipts** row 5 all say `DEMO-LOT-10`. The report in **COAs** row 2 says `DEMO-LOT-11`. [See how a linked report can have a different lot](rules.md#why-can-a-linked-coa-have-a-different-lot-number).

Download the [Excel template](https://tools.seqline.bio/examples/trace-template.xlsx) for your own records. Preserve the **Receipts** and **COAs** tab names and [required columns](data.md#linked-receipt-workbook). Select **One file** for this workbook or a single receipt table. For **Two files**, choose the receipt table first and the COA table second.

## Choose the right tool

- [Batch traceability](https://tools.seqline.bio/batch-traceability/) compares the readings on a label, packing list and report.
- [COA comparison](https://tools.seqline.bio/coa-comparison/) shows what changed between two sets of records from the same issuer.
- [Data conversion](https://tools.seqline.bio/data-converter/) standardizes headers and exports supplier tables in a new format.

## Where do my files go?

Your browser downloads the app and fictional examples on first use. Once cached, the app can work offline. Selected files stay in your browser. Exports may contain filenames, batch IDs and source values. Review them before sharing. An installed copy of the Python package also runs offline.

## Install from source

Download the [source ZIP](https://tools.seqline.bio/source.zip) or clone the [GitHub repository](https://github.com/seqline-bio/peptide-data-toolkit). Use Python 3.10 or later. From the source directory containing `pyproject.toml`, create and activate an environment, then install the package.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
peptide-data --version
```

On Windows, use `py -m venv .venv` and `.venv\Scripts\Activate.ps1` in PowerShell. Installation may access the package registry to fetch dependencies. The review commands work locally.

## Command line

Try the fictional examples from the source directory. Default output is JSON on standard output.

```sh
peptide-data check examples/coa.csv
peptide-data trace examples/trace.csv
peptide-data trace examples/trace-demo.xlsx -o findings.xlsx
peptide-data compare examples/coa.csv examples/revised.csv
peptide-data convert examples/vendor.csv -o normalized.xlsx
```

| Command | What to look for |
| --- | --- |
| `check` | The fictional Birch record has a test date before manufacture. The fictional Cedar record exceeds its written limit. |
| `trace` | The first fictional receipt has a lot mismatch despite the correct vial count. |
| `compare` | Birch has a new revision and test date. Cedar is unchanged, so its existing discrepancy requires a separate `check`. |
| `convert` | The normalized rows retain zero-padded batch identifiers. Generic purity remains separate from HPLC peak area. |

Choose a **new** filename ending in `.csv`, `.json` or `.xlsx` for `-o`. The CLI refuses to overwrite existing files. See [Input data](data.md) to map custom headers.

For separate tables use `peptide-data trace receipts.csv --coa reports.xlsx -o findings.json`. The same optional mapping applies to both files. Use a single table in each file when specifying `--coa`.

A successful command exits with status `0` even if findings need attention. Add `--fail-on-conflict` to `check`, `trace` or `compare` to return `1` when there is a conflict. Warnings and insufficient evidence still require human review. Input or output errors return `2`.

## Python API

```python
from pathlib import Path
from peptide_data_toolkit import check, compare, export_records, load_records, load_trace_records, trace


def read_example(name):
    path = Path("examples") / name
    return load_records(path.read_bytes(), path.name)


original = read_example("coa.csv")
checks = check(original)
receipts = trace(read_example("trace.csv"))
book = Path("examples/trace-demo.xlsx")
receipt_rows, report_rows = load_trace_records(book.read_bytes(), book.name)
linked = trace(receipt_rows, reports=report_rows)
changes = compare(original, read_example("revised.csv"))

for item in checks + receipts + linked + changes:
    if item["severity"] != "ok":
        print(item["source"], item["row"], item["code"], item["message"])

normalized = read_example("vendor.csv")
workbook_bytes = export_records(normalized, "xlsx")
findings_json = export_records(checks, "json")
```

Each review function accepts lists of records and returns a list of findings. One record may produce several findings. Conversion uses `load_records` followed by `export_records`. See [Review rules](rules.md) for the meaning of each status and the limits of the checks.

**Scope.** The toolkit checks the supplied documentation. It cannot authenticate documents, confirm a sample's identity, verify independent testing, or authorize product use or acceptance.
