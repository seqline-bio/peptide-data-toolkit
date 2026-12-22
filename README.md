# Peptide Data Toolkit

Peptide Data Toolkit is open-source software maintained by [SeqLine Bio](https://seqline.bio/about). It helps research buyers check peptide certificates of analysis (COAs), match receipts to reports and compare revisions. Run it in your browser or locally with Python. No account or document upload is required.

[Try the live demo](https://tools.seqline.bio/batch-traceability/) · [Download the Excel template](https://tools.seqline.bio/examples/trace-template.xlsx) · [Read the review rules](https://tools.seqline.bio/docs/rules/) · [Download a release](https://github.com/seqline-bio/peptide-data-toolkit/releases)

Use structured Excel (.xlsx), CSV, TSV or JSON tables. Transcribe PDFs and scans first. The toolkit checks the records you provide. It cannot authenticate a report or establish a sample's identity, purity or fitness for use.

Each browser tool has a short fictional example you can read without JavaScript. Compare a [date conflict](https://tools.seqline.bio/#example), a [lot mismatch](https://tools.seqline.bio/batch-traceability/#example), an [unchanged result above its limit](https://tools.seqline.bio/coa-comparison/#example) or a [batch ID with leading zeros](https://tools.seqline.bio/data-converter/#example).

## Try a fictional batch trace

1. Open [Batch traceability](https://tools.seqline.bio/batch-traceability/), search for `PO-1044` and open the matching record.
2. Compare row 5 of **Receipts** (`DEMO-LOT-10`) with row 2 of **COAs** (`DEMO-LOT-11`).
3. Inspect the source fields. The issuer and report number match, but the lot numbers differ. In a real review, check the original documents with the issuer.

Use **One file** for the [fictional workbook](examples/trace-demo.xlsx), a completed copy of the [blank Excel template](examples/trace-template.xlsx) or a single receipt table. Use **Two files** when the receipt and COA tables are separate. The [field guide](https://tools.seqline.bio/docs/data/#linked-receipt-workbook) explains how to preserve identifiers and record missing evidence.

## Python quick start

Python 3.10 or later is required. From this directory:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
peptide-data check examples/coa.csv
peptide-data trace examples/trace.csv
peptide-data trace examples/trace-demo.xlsx -o findings.xlsx
peptide-data compare examples/coa.csv examples/revised.csv
peptide-data convert examples/vendor.csv -o converted.xlsx
```

The fictional receipt for `DEMO-LOT-07` has a packing list that says `DEMO-LOT-70`. The checker keeps both readings and reports the discrepancy. A missing lot field produces a separate finding. The command line refuses to overwrite an existing file.

| Operation | Use it for |
| --- | --- |
| [`check`](https://tools.seqline.bio/) | Identifier conflicts, chronology, stated limits and quantities |
| [`trace`](https://tools.seqline.bio/batch-traceability/) | Reconciling receipt lots and counts, optionally with a linked COA table in Excel or a separate `--coa` file |
| [`compare`](https://tools.seqline.bio/coa-comparison/) | Changes between earlier and later records, with issuer-scoped matching |
| [`convert`](https://tools.seqline.bio/data-converter/) | Normalizing headers and converting CSV, TSV, XLSX or JSON into CSV, JSON or XLSX |

Read the [guide](docs/index.md), [data dictionary](docs/data.md) and [review rules](docs/rules.md). Keep the originals. Protect exports as carefully as the input files.

## Build the web app

With the virtual environment active and Node.js 22 or later:

```sh
python -m pip install -e '.[dev]'
npm ci
npm run build
python -m http.server 8765 --bind 127.0.0.1 -d site
```

Open http://127.0.0.1:8765/ in a modern browser. Serve the entire `site/` folder on localhost or HTTPS. The site bundles its own Python runtime via Pyodide. The demo starts with fictional data. Select your own files to replace the examples. File processing runs in a dedicated browser worker using the same Python rules as the CLI. No cloud service is required. Static assets can be cached locally for offline use. The first load requires a connection to the host.

## Reproducibility

```sh
python -m unittest discover -s tests
npx playwright install chromium
npm test
python -m build
```

The [benchmark](benchmarks/cases.py) contains 144 fictional regression cases across four formats. These check expected software behavior and do not establish laboratory accuracy. Report rule issues with fictional examples only. See [contributing](CONTRIBUTING.md) and [security](SECURITY.md).

When citing this software, include the version and source revision from your review. See [CITATION.cff](CITATION.cff).

[MIT](LICENSE) covers the original code and examples. The web bundle includes separately licensed dependencies. See `site/licenses.txt` after building.
