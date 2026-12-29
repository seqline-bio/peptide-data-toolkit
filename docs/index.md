---
title: How to Check a Peptide COA in Excel or CSV
description: Check peptide COAs in your browser or with Python. Trace a lot mismatch in Excel, compare report revisions and convert tables between CSV, TSV, XLSX and JSON.
---

# How to Check a Peptide COA in Excel or CSV

Use [Peptide Data Toolkit](https://tools.seqline.bio/) to check a peptide certificate of analysis (COA) against the dates, quantities and limits in your table. This open-source software from [SeqLine Bio](https://seqline.bio/about) processes your files locally. You can use the browser without an account or a Python installation.

## Check a COA table

1. Prepare an Excel (.xlsx), CSV, TSV or JSON table with [one record per report or test](data.md#prepare-records-for-review). Keep the original document.
2. Open the [peptide COA checker](https://tools.seqline.bio/). Select your table to replace the fictional sample and start the check.
3. Open a finding to see the source row. Check the values against the original before acting on a flag.
4. Use **Export** for CSV, TSV, Excel or JSON. The checker exports all findings even when filters are active. See the [output limits](data.md#data-contracts-and-output).

### Can I check a PDF certificate directly?

The checker reads structured tables. Copy the relevant fields from the PDF or scan into a table and verify the transcription against the original before importing. Check [who issued the report and who supplied the sample](https://seqline.bio/quality#report-sources) before treating a result as independent evidence.

## Trace a lot mismatch in a fictional workbook

Open the [batch traceability demo](https://tools.seqline.bio/batch-traceability/), search for `PO-1044` and open the matching record. In this fictional example, the label, receipt COA and packing list in **Receipts** row 5 all say `DEMO-LOT-10`. The report in **COAs** row 2 says `DEMO-LOT-11`. [See how a linked report can have a different lot](rules.md#why-can-a-linked-coa-have-a-different-lot-number).

Download the [Excel template](https://tools.seqline.bio/examples/trace-template.xlsx) for your own records. Preserve the **Receipts** and **COAs** tab names and [required columns](data.md#linked-receipt-workbook). Select **One file** for this workbook or a single receipt table. For **Two files**, choose the receipt table first and the COA table second.

## Choose the right tool

- [Batch traceability](https://tools.seqline.bio/batch-traceability/) compares the readings on a label, packing list and report.
- [COA comparison](https://tools.seqline.bio/coa-comparison/) matches records across revisions and shows the values and source rows side by side.
- [Data conversion](https://tools.seqline.bio/data-converter/) previews column names and exports a table in another format.

### What changed in a revised COA?

Open the [fictional comparison](https://tools.seqline.bio/coa-comparison/) and search for `DEMO-LOT-08`. Birch has two changes. Its revision moves from 1 to 2 and its test date moves from February 12 to February 17, 2025. Open a finding and check the source rows in [earlier.csv](https://tools.seqline.bio/examples/earlier.csv) and [later.csv](https://tools.seqline.bio/examples/later.csv). Use the change filter to isolate records found in only one file. You can export the filtered findings or the full comparison.

Use the same issuer name across both tables. If a match is ambiguous, check the [matching rules](rules.md#report-comparison) before interpreting the revision. An unchanged value can still exceed the report's limit.

### How do I convert a supplier table?

Open the [data converter](https://tools.seqline.bio/data-converter/) and review the [column mappings](data.md#map-headers). In the fictional example, `batch_id` becomes `lot_id`, while `test_id` becomes `report_number`. Check that the first lot still reads `000072`. Edit the output names if needed, or keep the original headers. Export as XLSX for text cells or JSON for normalized strings.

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
peptide-data compare examples/earlier.csv examples/later.csv
peptide-data compare examples/earlier.csv examples/later.csv --changes-only -o differences.tsv
peptide-data convert examples/vendor.csv --show-mapping
peptide-data convert examples/vendor.csv -o normalized.xlsx
peptide-data convert examples/vendor.csv --preserve-headers -o vendor.json
```

| Command | What to look for |
| --- | --- |
| `check` | The fictional Birch record has a test date before manufacture. The fictional Cedar record exceeds its written limit. |
| `trace` | The first fictional receipt has a lot mismatch despite the correct vial count. |
| `compare` | The full comparison includes Cedar. `--changes-only` excludes unchanged records such as Cedar and retains unresolved findings. |
| `convert` | `--show-mapping` lists columns only. The XLSX output uses `lot_id`. The JSON example keeps the original `batch_id` header. |

Choose a **new** filename ending in `.csv`, `.tsv`, `.json` or `.xlsx` for `-o`. The CLI refuses to overwrite existing files. See [Input data](data.md) to map custom headers.

For separate tables use `peptide-data trace receipts.csv --coa reports.xlsx -o findings.json`. The same optional mapping applies to both files. Use a single table in each file when specifying `--coa`.

A successful command exits with status `0` even if findings need attention. Add `--fail-on-conflict` to `check`, `trace` or `compare` to return `1` when there is a conflict. Warnings and insufficient evidence still require human review. Input or output errors return `2`.

## Python API

```python
from pathlib import Path
from peptide_data_toolkit import (
    check, compare, convert_records, export_records, load_records, load_trace_records, trace,
)


def read_example(name):
    path = Path("examples") / name
    return load_records(path.read_bytes(), path.name)


original = read_example("coa.csv")
checks = check(original)
receipts = trace(read_example("trace.csv"))
book = Path("examples/trace-demo.xlsx")
receipt_rows, report_rows = load_trace_records(book.read_bytes(), book.name)
linked = trace(receipt_rows, reports=report_rows)
changes = compare(read_example("earlier.csv"), read_example("later.csv"))

for item in checks + receipts + linked + changes:
    if item["severity"] != "ok":
        print(item["source"], item["row"], item["code"], item["message"])

supplier = Path("examples/vendor.csv")
normalized, fields = convert_records(supplier.read_bytes(), supplier.name)
for field in fields:
    print(field["original"], field["output"], field["status"])
workbook_bytes = export_records(normalized, "xlsx")
findings_json = export_records(checks, "json")
```

Each review function accepts lists of records and returns a list of findings. One record may produce several findings. `convert_records` returns the converted records and a separate list of column mappings. Pass either list to `export_records` to obtain bytes. See [Review rules](rules.md) for the meaning of each status and the limits of the checks.

**Scope.** The toolkit checks the supplied documentation. It cannot authenticate documents, confirm a sample's identity, verify independent testing, or authorize product use or acceptance.

## Cite this software

[SeqLine Bio](https://seqline.bio/). (2026). *Peptide Data Toolkit* ([v0.3.0](https://github.com/seqline-bio/peptide-data-toolkit/releases/tag/v0.3.0), pre-release) [Computer software]. Zenodo. [https://doi.org/10.5281/zenodo.25735829](https://doi.org/10.5281/zenodo.25735829)

Source revision [1009ec0](https://github.com/seqline-bio/peptide-data-toolkit/commit/1009ec018a20c9c6626377b5df9b3d0a538fb544) · [All versions on Zenodo](https://doi.org/10.5281/zenodo.25735828)

Cite the [release](https://github.com/seqline-bio/peptide-data-toolkit/releases) you ran. [View the bio.tools entry](https://bio.tools/peptide_data_toolkit).
