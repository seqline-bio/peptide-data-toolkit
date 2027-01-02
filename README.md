# Peptide Data Toolkit

Peptide Data Toolkit helps research buyers check peptide certificates of analysis (COAs), match receipts to reports, compare revisions and convert supplier tables. [SeqLine Bio](https://seqline.bio/about) maintains this open-source project. Run it in your browser or locally with Python. No account or document upload is required.

[Compare two COAs](https://tools.seqline.bio/coa-comparison/) · [Convert a table](https://tools.seqline.bio/data-converter/) · [Download the Excel template](https://tools.seqline.bio/examples/trace-template.xlsx) · [Read the review rules](https://tools.seqline.bio/docs/rules/) · [Download a release](https://github.com/seqline-bio/peptide-data-toolkit/releases)

Use structured Excel (.xlsx), CSV, TSV or JSON tables. Transcribe PDFs and scans first. The toolkit checks the records you provide. It cannot authenticate a report or establish a sample's identity, purity or fitness for use.

Each browser tool has a short fictional example you can read without JavaScript. Compare a [date conflict](https://tools.seqline.bio/#example), a [lot mismatch](https://tools.seqline.bio/batch-traceability/#example), an [unchanged result above its limit](https://tools.seqline.bio/coa-comparison/#example) or a [batch ID with leading zeros](https://tools.seqline.bio/data-converter/#example).

## Review a revised report

Open [Report comparison](https://tools.seqline.bio/coa-comparison/) with the fictional [earlier](examples/earlier.csv) and [later](examples/later.csv) tables. Birch moves from revision 1 to 2 and its test date changes from `2025-02-12` to `2025-02-17`. Inspect both source rows, check how the tool matched them and export the findings you need. A record present in only one file may reflect a different selection of rows. Confirm any withdrawal with the issuer.

If the two files use different column names, review each in [Data converter](https://tools.seqline.bio/data-converter/) first. You can edit suggested names or keep the original headers. Use text cells for identifiers such as `000072`.

## Try a fictional batch trace

1. Open [Batch traceability](https://tools.seqline.bio/batch-traceability/), search for `PO-1044` and open the matching record.
2. Compare row 5 of **Receipts** (`DEMO-LOT-10`) with row 2 of **COAs** (`DEMO-LOT-11`).
3. Inspect the source fields. The issuer and report number match, but the lot numbers differ. In a real review, check the original documents with the issuer.

SeqLine Bio’s [COA field guide](https://seqline.bio/peptide-coa-hplc-ms-explained#coa-field-guide) distinguishes a lot number from a report number. The [worked example](https://seqline.bio/current-batch-coa-before-payment#lot-mismatch) shows how to follow up when a packing list and a COA disagree.

Use **One file** for the [fictional workbook](examples/trace-demo.xlsx), a completed copy of the [blank Excel template](examples/trace-template.xlsx) or a single receipt table. Use **Two files** when the receipt and COA tables are separate. The [field guide](https://tools.seqline.bio/docs/data/#linked-receipt-workbook) explains how to preserve identifiers and record missing evidence.

## Python quick start

Run these commands from the project directory with Python 3.10 or later.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
peptide-data check examples/coa.csv
peptide-data trace examples/trace.csv
peptide-data trace examples/trace-demo.xlsx -o findings.xlsx
peptide-data compare examples/earlier.csv examples/later.csv --changes-only -o changes.xlsx
peptide-data convert examples/vendor.csv --show-mapping
peptide-data convert examples/vendor.csv -o normalized.tsv
peptide-data convert examples/vendor.csv --preserve-headers -o original-headers.xlsx
```

The fictional receipt for `DEMO-LOT-07` has a packing list that says `DEMO-LOT-70`. The checker keeps both readings and reports the discrepancy. A missing lot field produces a separate finding. The command line refuses to overwrite an existing file.

| Operation | Use it for |
| --- | --- |
| [`check`](https://tools.seqline.bio/) | Identifier conflicts, chronology, stated limits and quantities |
| [`trace`](https://tools.seqline.bio/batch-traceability/) | Reconciling receipt lots and counts, optionally with a linked COA table in Excel or a separate `--coa` file |
| [`compare`](https://tools.seqline.bio/coa-comparison/) | Field changes, one-sided records and unresolved matches. `--changes-only` omits unchanged rows and keeps unresolved findings. |
| [`convert`](https://tools.seqline.bio/data-converter/) | Previewing column mappings, keeping or renaming headers and converting between CSV, TSV, XLSX and JSON |

Read the [guide](docs/index.md), [data dictionary](docs/data.md) and [review rules](docs/rules.md). Keep the originals. Protect exports as carefully as the input files.

## Build the web app

Use the active virtual environment and Node.js 22 or later.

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

## Cite this software

[SeqLine Bio](https://seqline.bio/). (2026). *Peptide Data Toolkit* ([v0.3.0](https://github.com/seqline-bio/peptide-data-toolkit/releases/tag/v0.3.0), pre-release) [Computer software]. Zenodo. [https://doi.org/10.5281/zenodo.25735829](https://doi.org/10.5281/zenodo.25735829)

Source revision [1009ec0](https://github.com/seqline-bio/peptide-data-toolkit/commit/1009ec018a20c9c6626377b5df9b3d0a538fb544) · [All versions on Zenodo](https://doi.org/10.5281/zenodo.25735828)

Use the version and revision you ran. [Citation metadata](CITATION.cff) · [bio.tools entry](https://bio.tools/peptide_data_toolkit)

## License

[MIT](LICENSE) covers the original code and examples. The web bundle includes separately licensed dependencies. See `site/licenses.txt` after building.
