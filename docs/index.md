# Peptide Data Toolkit

Review structured certificates of analysis (COAs), reconcile lots on receipt, compare document revisions, or convert a supplier table. Anyone can use the toolkit without an account. All examples are fictional.

## Try a receipt check

Open **Batch traceability** to load the fictional Excel example. Four receipt lines link to four reports. The first line has a packing list discrepancy. The second is missing that reading. The third agrees across all sources. Search for `PO-1044` and select the fourth line. The label, receipt COA and packing list agree, but the linked COA shows a different lot. Open the receipt and report sections for their original file names, rows and fields.

Select **Excel template** for a blank workbook. Keep the **Receipts** and **COAs** tab names and use the [specified columns](data.md). Select **One file** for this workbook or a single receipt table. If you already have two separate tables, select **Two files** and choose the receipt file first and the COA file second. The app clears sample inputs as soon as you select your own file.

The four tools each provide sample data. To use your own records, select a local file, or both files for a comparison. The browser runs the selected tool automatically once the inputs are available. Search the results and filter findings by status. **Export** saves all result rows as CSV, Excel or JSON, including rows hidden by filters.

The web app loads its code and example files from its host. Your selected files are processed locally. Review findings before sharing them, because they may contain filenames, batch identifiers and source values. For a fully offline review, use an installed copy of the Python package.

## Install from source

Use Python 3.10 or later. From the source directory containing `pyproject.toml`, create and activate an environment, then install the package.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
peptide-data --version
```

On Windows, use `py -m venv .venv` and `.venv\Scripts\Activate.ps1` in PowerShell. Installation may access the package registry to fetch dependencies. The review commands work locally.

## Command line

Try the examples from the source directory. Default output is JSON on standard output.

```sh
peptide-data check examples/coa.csv
peptide-data trace examples/trace.csv
peptide-data trace examples/trace-demo.xlsx -o findings.xlsx
peptide-data compare examples/coa.csv examples/revised.csv
peptide-data convert examples/vendor.csv -o normalized.xlsx
```

| Command | What to look for |
| --- | --- |
| `check` | The Birch test date precedes manufacture. Cedar exceeds the written limit. |
| `trace` | The first row has a lot mismatch despite the correct vial count. |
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
