# Changelog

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
