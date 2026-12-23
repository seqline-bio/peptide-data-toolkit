---
title: Peptide COA Fields and Excel Batch Traceability Template
description: Download a two-sheet Excel template for matching receipts to peptide COAs. Map lot numbers, report IDs and issuer names, and check file and export limits.
---

# Peptide COA Fields and Excel Batch Traceability Template

For a receipt linked to a certificate of analysis (COA), use the [Excel template](https://tools.seqline.bio/examples/trace-template.xlsx). Enter the issuing organization and report number on both sheets. Copy the label, packing list and report lot numbers separately so you can check for differences.

Use a working copy of the source records. Preserve identifiers as text, including leading zeros and punctuation. Keep one value per cell and use ISO dates such as `2025-02-17`. Leave unavailable evidence blank.

## Files

| Format | Preparation |
| --- | --- |
| CSV or TSV | UTF-8, with or without a byte order mark. Use one header row and a consistent number of columns. Quote text containing the delimiter. |
| JSON | An array of objects, or an object containing one array named `records`, `rows`, `data`, `items` or `results`. Supply IDs and precision-sensitive decimals as strings. |
| XLSX | Use one nonempty sheet per file or the linked two-sheet layout for receipt tracing. Put headers first and use literal values in place of formulas. The [goods receiving log](#existing-receipt-templates) has a specific exception. Cell errors, macros, encrypted files and external workbook links are unsupported. |
| PDF or scan | Transcribe the relevant fields to a table and verify them against the original before importing. |

For JSON wrappers, only fields inside the selected array are imported. Include shared metadata such as the issuer in each record. To preserve an entirely blank JSON record, add a record ID or export JSON. The converter blocks CSV, TSV and XLSX exports that would lose that record on reimport.

Excel numbers use the underlying value. A simple zero mask such as `000000` keeps the displayed padding on integers. If a custom format supplies a prefix, unit or comparison sign, save the displayed text in the source sheet first. The importer stops at unsupported numeric formats and reports the cell location.

Each input is limited to 5 MiB, 10,000 records and 256 columns. XLSX archives also have a 32 MiB expanded-size limit and a 256-entry limit. Split large files by complete reports to keep related rows together.

## Map headers

The reader recognizes common aliases. The [conversion example](https://tools.seqline.bio/data-converter/#example) shows how the fictional `examples/vendor.csv` preserves the leading zeros in `000072`. The table below lists all eight fields.

| Source | Normalized | Meaning |
| --- | --- | --- |
| `compound` | `product_name` | Product name as supplied |
| `batch_id` | `lot_id` | Manufacturer or vendor batch identifier |
| `test_id` | `report_number` | Document identifier assigned by its issuer |
| `claimed_dose_mg` | `labeled_amount_mg` | Nominal mass in milligrams |
| `measured_dose_mg` | `net_content_mg` | Reported mass in milligrams on the stated basis |
| `purity_percent` | `purity_percent` | Generic purity reading |
| `purity_method` | `purity_method` | Method text, when available |
| `test_date` | `test_date` | Date of testing |

Other recognized names include `Lot #`, `Batch No.`, `批号` and `报告编号`. Unknown columns keep their names after trimming surrounding whitespace. Each output name must be nonempty and unique within a row. An initial underscore is reserved for internal metadata.

### Which headers will change?

Review the suggested names in [Data converter](https://tools.seqline.bio/data-converter/). You can edit output names or keep all original headers. On the command line, `--show-mapping` returns just the mapping list. Use `-o` to save it for review.

```sh
peptide-data convert examples/vendor.csv --show-mapping -o header-review.tsv
peptide-data convert examples/vendor.csv --preserve-headers -o vendor.xlsx
```

Each entry has `original`, `output` and `status`. Entries follow the order in which the reader encounters each source header.

| Status | Meaning |
| --- | --- |
| `mapped` | A recognized alias received its standard name. |
| `unchanged` | The column already has the standard name, or original headers were requested. |
| `custom` | An explicit mapping chose the output name. |
| `unrecognized` | No known alias matched. Review the retained column name. |

### What if two headers map to the same name?

For example, `Lot` and `Batch` both map to `lot_id`. When both occur in the same record, use distinct names after checking their meaning, or keep both original headers. The converter rejects a collision within a row. If different JSON records use different aliases, each alias can map to the same field across those records. Each appears separately in the mapping list.

The `--show-mapping` list is a review aid. To apply a mapping with `--mapping`, save a JSON object like the one below in `columns.json`. Use exact source headers as keys and your desired output names as values. Renaming a field does not convert measurement units.

```json
{
  "Material reference": "product_name",
  "Production code": "lot_id",
  "Certificate reference": "report_number"
}
```

```sh
peptide-data convert supplier.csv --mapping columns.json --show-mapping
peptide-data convert supplier.csv --mapping columns.json -o normalized.json
```

Use either `--mapping` or `--preserve-headers`. In Python, pass the dictionary as `mapping=` to `convert_records` or `load_records`. To keep source headers, use `convert_records(data, filename, preserve_headers=True)`. The CLI applies one mapping to both inputs of `compare`. For two layouts requiring different mappings, convert them separately first.

Keeping headers preserves the column names. The reader still normalizes cell values. A simple Excel percentage such as `98.5%` becomes `98.5` in `purity_percent`, `content_pct` and `hplc_peak_area_pct` columns or their recognized aliases. Other fields keep the percent sign. A generic purity column is distinct from HPLC peak area.

## Prepare records for review

**COA and comparison.** Provide `product_name`, `lot_id` and `report_number`. Keep the issuing organization in `issuer` when known, distinguish `manufacturer` from `source_type` and record the `revision`. For comparison, choose two versions with the same issuer. Keep `manufacture_date`, `test_date`, `issue_date`, `retest_date` and `expiry_date` separate.

For a test, supply `test_item`, `acceptance_criteria` and `reported_result`. Include `unit` and `outcome` if stated. Use one row per test, or keep a report's tests together using `report_tests` as an array in a JSON source. In a flat table this field holds JSON text. The checker accepts up to 256 nested test entries per row and 20,000 per file, with at most 262,144 characters per serialized test list. Individual file formats may impose lower limits.

```json
[
  {
    "product_name": "Aster",
    "lot_id": "DEMO-LOT-07",
    "report_number": "DEMO-COA-07",
    "manufacturer": "Atlas Example Labs",
    "source_type": "manufacturer",
    "report_tests": [
      {"test_item": "Water content", "acceptance_criteria": "NMT 3%", "reported_result": "2.3%"}
    ]
  }
]
```

**Receipts.** Use one row per receipt and lot. Put each reading in its own column, as in `examples/trace.csv`. Include `record_id`, `purchase_order`, `receipt_id`, `label_lot`, `coa_lot` and `packing_list_lot`. Optional evidence includes `coa_id`, `independent_report_id` and `independent_lot`. Keep `packs`, `vials_per_pack` and `received_vials` as whole counts.

## Linked receipt workbook

Download the [blank workbook](https://tools.seqline.bio/examples/trace-template.xlsx) for [batch traceability](https://tools.seqline.bio/batch-traceability/). Fill both sheets with original readings. Leave missing values blank. Preserve the first row of column names.

| Sheet | Required column names | Optional details |
| --- | --- | --- |
| Receipts | `issuer`, `coa_id`, `label_lot`, `coa_lot`, `packing_list_lot` | Record ID, PO, receipt ID, product, counts and independent report references |
| COAs | `issuer`, `report_number`, `lot_id` | Product name, revision and report type |

The receipt's `coa_id` is the report's `report_number`. The receipt's `coa_lot` is what was transcribed when receiving the shipment. The other sheet's `lot_id` is the reading from the report. The tool preserves both even when they differ. Use text cells for IDs to retain leading zeros. A named manufacturer or report source may supply the issuer when it identifies the issuing organization.

The tab order does not matter. The reader ignores capitalization in sheet names, rejects empty data tables and rejects extra nonempty sheets. The 10,000-record limit applies across the workbook. For single-table inputs, `load_trace_records` returns the records and `None`. Give separate tables to `trace(receipts, reports)` or use the CLI's `--coa` option.

## Existing receipt templates

**Goods receiving log.** In Batch traceability, use the [SeqLine Bio goods receiving log](https://seqline.bio/resources#tool-receiving) with a single sheet named **Receiving**. Keep the title in B2 and the column names in B7:Q7. Enter receipts from row 8 onward. Only the original formulas in J and M are allowed. The reader skips them without evaluating them. It compares the lot numbers and the expected and received vial counts directly. To link a report table, add `issuer` in R7 and `coa_id` in S7.

**Batch traceability CSV.** The [receipt CSV](https://seqline.bio/resources#tool-traceability) can be checked on its own. Keep the original column names. In Batch traceability, the toolkit recognizes the complete template and reads `item` as the product name. To compare names across files, add `issuer` to the receipt, fill in `coa_id` and include `product_name` in the COA table. For other receipt layouts use `product_name` directly.

For either format, copy the issuer and report number from the original report for each receipt. The toolkit never assumes that the supplier issued the report.

## Data contracts and output

The `schemas/` directory contains JSON Schema Draft 2020-12 definitions. Apply each schema to a **single object**, with date format checking enabled.

| File | Intended use |
| --- | --- |
| `coa.schema.json` | Exchange profile for a normalized COA row with product, lot and report ID |
| `trace.schema.json` | Receipt row with a record ID and three lot columns. A blank lot is allowed so reviewers can identify missing evidence. |
| `finding.schema.json` | A finding returned by the Python review functions |

The importer accepts incomplete records so the [review rules](rules.md) can identify missing information. Schema validation is an optional, separate step. A schema match alone does not establish consistency.

Normalized field values are strings. The importer adds `_source` and `_row` internally. Finding locations refer to the source line for delimited text, the worksheet row for XLSX and the one-based record position for JSON. Export removes underscore-prefixed metadata. Findings retain their explicit `source` and `row`.

Batch findings retain receipt identifiers and lot readings. Linked rows include `report_source`, `report_row` and `report_lot`. Workbook references include the tab name, for example `trace-demo.xlsx#COAs`. Review identifiers before sharing an export. Excel exports include filter controls and keep the header visible while scrolling.

[Comparison findings](rules.md#reading-a-comparison-export) include the matching basis and earlier and later values. A filtered comparison export may omit unresolved records. Keep a full copy for follow-up.

CSV and TSV exports prefix potentially executable spreadsheet text with an apostrophe. Spreadsheet programs can remove leading zeros when opening delimited files. Import identifiers as text, use JSON for exact normalized strings or choose XLSX for literal text cells. Workbook layouts, styles and formulas are outside the exchange format.

The browser supports up to 50,000 findings per run. On all platforms a comparison is limited to 50,000 findings and 32 MiB of UTF-8 text across their field values. For larger comparisons, split both files by the same groups of complete reports before comparing.

XLSX output is limited to 10,000 records, 256 columns, 250,000 data cells, 32,767 characters per cell and 8 MiB of text. For larger exports, use JSON, CSV or TSV.

## Reproduce the regression suite

Run these commands from the source directory with the environment active.

```sh
python -m pip install ".[dev]"
python benchmarks/cases.py
python -m unittest discover -s tests -p test_benchmark.py
```

The generator prints 144 deterministic fictional cases with expected severity, code and field. The tests exercise 77 COA cases, 49 receipt cases and 18 comparisons, evenly divided across CSV, TSV, JSON and XLSX. They also validate examples and negative controls against the schemas. This checks specified software behavior. It cannot estimate accuracy on real laboratory documents.

[Return to the user guide](index.md)
