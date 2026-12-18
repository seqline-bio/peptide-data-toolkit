# Peptide Data Toolkit

Check batch records and structured certificate of analysis (COA) tables on your own device. Compare report revisions, reconcile receipts and convert supplier exports. No registration or document upload. Maintained by SeqLine Bio.

**Scope**  This tool checks the supplied text and numbers. It cannot establish a sample's identity, purity, authenticity or fitness for use. A consistent document can still contain incorrect information. Review the original report with its issuer.

## Quick start

Python 3.10 or later is required. From this directory:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
peptide-data check examples/coa.csv
peptide-data trace examples/trace.csv
peptide-data compare examples/coa.csv examples/revised.csv
peptide-data convert examples/vendor.csv -o converted.xlsx
```

The fictional receipt for `DEMO-LOT-07` has a packing list that says `DEMO-LOT-70`. The checker keeps both readings and reports the discrepancy. A missing lot field produces a separate finding. The command line refuses to overwrite an existing file.

| Operation | Use it for |
| --- | --- |
| `check` | Identifier conflicts, chronology, stated limits and quantities |
| `trace` | Comparing lot references and counts transcribed into one receipt table |
| `compare` | Changes between earlier and later records, with issuer-scoped matching |
| `convert` | Normalizing headers and converting CSV, TSV, XLSX or JSON into CSV, JSON or XLSX |

Read the [guide](docs/index.md), [data dictionary](docs/data.md) and [review rules](docs/rules.md). Input consists of structured tables. Transcribe scans and PDF documents first. Keep the originals. Protect exports as carefully as the input files.

## Web app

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

MIT covers the original code and examples. The web bundle includes separately licensed dependencies. See `site/licenses.txt` after building.
