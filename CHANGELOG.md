# Changelog

## 0.3.0

- Compare earlier and later COA tables side by side. Trace each matched finding to both source rows, the matching key, report numbers, lots and revisions.
- Distinguish changed and unchanged records from those found in only one file or requiring manual review. Match nested test rows by unique test name even when their order changes.
- Filter the browser comparison and choose whether to export all findings or just the filtered set. On the command line, `compare --changes-only` keeps unresolved findings and omits unchanged rows.
- Preview and edit column mappings in the browser or keep the source headers. Inspect mappings with `convert --show-mapping`, preserve names with `--preserve-headers` or use the Python `convert_records` function.
- Export TSV alongside CSV, XLSX and JSON. Try both workflows with the fictional comparison and supplier tables.

## 0.2.1

- Open each tool at a dedicated URL. Existing demo links still work. Read the instructions, fictional examples, document limits and source links before the browser engine finishes loading.
- Trace the original Goods receiving log without evaluating its helper formulas. Keep source row references and supply the actual report issuer and COA ID for linked checks.
- Compare the product name in the original Batch traceability CSV with the linked COA when both names are provided.
- Distinguish report links from lot agreement and show when a result needs manual comparison. Mark fictional result rows and keep the interactive table out of Google snippets.
- Add canonical pages, share metadata, software and documentation attribution, static navigation, sitemaps and a plain-text guide.

## 0.2.0

- Link receipt lines to COA rows by named issuer and report number. Review mismatched lots and products, missing evidence and ambiguous reports separately.
- Load an Excel workbook with Receipts and COAs sheets, or supply separate receipt and COA files. Single-table reviews still work.
- Inspect source rows, search by receipt, PO or COA ID and export trace fields with their source references. Excel exports add frozen headers, filters and fitted widths.
- Try the fictional linked workbook and two-file demo offline after caching the app. Download a blank workbook for real records. Validation examples now carry a prominent demo notice.

## 0.1.0

- Added a Python API, CLI and static browser app with a shared local engine.
- Added COA checks, single-table receipt reconciliation, issuer-scoped comparison and file conversion.
- Added English and Chinese header aliases, JSON Schemas and a fictional cross-format benchmark.
- Added local-only processing, source-row references, offline asset caching and review guidance.
