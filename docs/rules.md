---
title: Peptide COA Review Rules and Lot Mismatch Examples
description: Interpret peptide COA checks, lot mismatches and report revisions. Learn how the toolkit matches records, flags unresolved comparisons and checks dates and limits.
---

# Peptide COA Review Rules

Peptide Data Toolkit compares the fields in a certificate of analysis (COA) with its stated limits and checks lot numbers across receiving records. It cannot verify what was in a vial, authenticate a document, or make a purchasing decision. Preserve both versions of a disputed document and check the issuer's originals.

## Read a finding

| Status | Python value | Interpretation |
| --- | --- | --- |
| Conflict | `conflict` | The supplied fields contradict each other or a stated limit. Check the source before acting. |
| Review | `review` | A change, unrecognized unit or other ambiguity needs human review. |
| Insufficient data | `unknown` | Required evidence is missing or the inputs cannot be compared safely. |
| Consistent | `ok` | This operation found no discrepancy in the fields it could assess. |

Every finding carries a `code`, `field`, `message`, `source` and `row`. A single source row can produce several findings. For nested tests, `report_tests[0].reported_result` refers to the first reported result. The row number still points to the parent record. Values are never adjusted to fit a limit.

### Does “Insufficient data” mean the batch failed?

No. The available evidence did not support an automatic comparison. For example, “Meets standards” gives no measurement to compare with a numeric limit. A result of `ND` cannot be counted as zero. Review the original report and ask the issuer for clarification when needed.

## COA checker

### Identity and chronology

- Supply separate `lot_id` and `report_number` values. Missing identifiers produce `MISSING_FIELD`. Enter the issuer consistently. The checker looks for `issuer`, then `manufacturer`, then `report_source`. Generic descriptions such as “supplier” cannot establish the issuer. A COA containing only identifiers yields `INSUFFICIENT_EVIDENCE`.
- Within one issuer, source type, report number and revision, inconsistent product or lot references trigger `REPORT_CONFLICT`. A repeated test item under the same report and lot produces `DUPLICATE_REPORT` for review. A repeat can be a legitimate replicate.
- Dates must be valid calendar dates in `YYYY-MM-DD` format. `DATE_ORDER` flags a test, issue, retest or expiry date before manufacture, and an issue, retest or expiry date before testing. Same-day records are allowed. Retest and expiry have distinct meanings. The checker applies no universal shelf life, age cutoff or fixed delay after manufacture.

### Limits and units

The checker uses the document's own criterion. It compares a single numeric result with a stated limit, interval or symmetric tolerance. For example, `NMT 3%` includes `3%`, while `< 3%` excludes it. `NLT` means at least, and `NMT` means at most. A result outside the written limit yields `OUTSIDE_CRITERION`.

| Fictional criterion | Example result | Interpretation |
| --- | --- | --- |
| `NMT 3%` | `2.3%` | Within the written limit |
| `NMT 3%` | `3.5%` | Outside the written limit |
| `10 ± 0.2 mg` | `10.2 mg` | On the allowed boundary |
| `NMT 10 ppm` | `5 pm` | Unit unclear. Check the original. |
| `NMT 3%` | `ND` | A non-detect cannot be treated as zero. |

Use the same unit on both values or supply their common `unit`. The checker recognizes a limited set of literal units and does not convert between scales. Unclear units, censored results, narrative descriptions and compound limits can produce `NOT_COMPARABLE`. An unrecognized explicit `unit` also produces `UNKNOWN_UNIT`. Inspect the method and original wording. Confirm spelling errors with the issuer. A recorded failure despite a value within the stated limit triggers `OUTCOME_MISMATCH`. A failure alongside a non-applicable or uninterpretable criterion calls for review.

### Amounts and purity

A labeled amount and a measured amount must refer to the same material and quantity basis. When both amounts and `content_pct` are supplied, set `content_basis` to `label` only if the report explicitly expresses content relative to the labeled amount. The checker computes `100 × net_content_mg / labeled_amount_mg` and rounds half up to the reported percentage's decimal precision. A rounding discrepancy triggers `CONTENT_MISMATCH` for review. Another or unspecified basis produces `CONTENT_BASIS`.

Label-relative content can exceed 100%. `hplc_peak_area_pct` and `purity_percent` are restricted to 0–100. Generic purity needs a `purity_method` to be interpreted. The checker never derives mass or label-relative content from peak area.

## Batch traceability

Use [one row per receipt and lot](data.md). The tool compares `label_lot`, `coa_lot` and `packing_list_lot`. It also checks `independent_lot` and `lot_id` when supplied. When an `independent_report_id` is recorded, the corresponding lot is expected. Preserve case, leading zeros and punctuation. A field that differs from the first available lot reading produces `LOT_MISMATCH`. The tool cannot identify which document is correct.

For standard receipts, enter `packs`, `vials_per_pack` and `received_vials` together if any count is supplied. The toolkit multiplies packs by vials per pack and compares the total with the received count. The [goods receiving log](data.md#existing-receipt-templates) records expected and received vials directly. Both formats use `COUNT_MISMATCH` when the counts disagree. Check partial deliveries and packing arrangements before acting on a discrepancy.

### Linking a report

Supply both [receipt and report tables](data.md#linked-receipt-workbook) to check a second source. The tool matches a named issuer and the exact report ID, after trimming surrounding whitespace. Issuer names ignore case. Report IDs retain case and leading zeros. Missing issuer or COA ID on the receipt gives `MISSING_IDENTITY`. A receipt without a corresponding report gives `NO_MATCH`. An unrelated report without a receipt produces no finding.

Multiple tests on the same document can share an ID. When the lot, product, revision and report type agree, the first matching report row is shown. Competing identities give `AMBIGUOUS_MATCH`. The tool never chooses a revision by date or matches by position.

**Linked** counts receipt rows with an identified report, including those with conflicts. The report's lot is compared with the first available receipt reading, starting with the label. A difference gives `REPORT_LOT_MISMATCH`. When both product names are present, a difference beyond capitalization gives `REPORT_PRODUCT_MISMATCH`. Missing readings remain missing. No external registry or physical label is checked.

### Why can a linked COA have a different lot number?

The toolkit matches the issuer and report number first. It checks the lot separately. In the [fictional Excel demo](https://tools.seqline.bio/batch-traceability/), order `PO-1044` links to a report with lot `DEMO-LOT-11` while the label shows `DEMO-LOT-10`. Both readings stay visible. Compare the original documents with the issuer to resolve the discrepancy.

## Report comparison

Choose the earlier file first and the proposed revision second. The file order determines which values appear under earlier and later. Revision labels and dates are evidence to inspect. The toolkit never uses them to decide which document supersedes the other.

### How are rows paired?

The tool looks for a unique match on issuer, report number and test item. If a report match is unavailable, it can use the same issuer, product, lot and test item. A report match takes priority over a lot match. Rows never pair by position. Check a lot-based match against both documents before relying on it, especially if the report number changed.

| `change_type` | Interpretation |
| --- | --- |
| `changed` | A matched pair has a field difference. Inspect each flagged value. |
| `unchanged` | The compared fields agree. Check compliance with the written criteria separately. |
| `earlier_only` | An identified record in the earlier file has no counterpart in the later file. |
| `later_only` | An identified record in the later file has no counterpart in the earlier file. |
| `unresolved` | A missing identifier, ambiguous match or other gap prevents a reliable comparison. Read the finding for details. |

The browser groups findings by source record. A record with both changed fields and unresolved checks appears once under **All** and counts toward both filters. Searches select whole records within the chosen category. **Export** includes all findings by default. Select **Filtered only** to save just that selection across all pages.

A record present in only one file could reflect different export filters. Confirm a new issue or withdrawal with the issuer. The `--changes-only` command option omits `unchanged` findings and retains the other four categories.

### Which differences need follow-up?

- A change of product or lot under a matched report flags `IDENTITY_CHANGED`. A change in source type flags `SOURCE_CHANGED`. Resolve these before interpreting other fields.
- `REVISION_CHANGED` and `FIELD_CHANGED` flag differences for review. Changes may reflect formatting alone. For example, `2.30%` and `2.3%` differ as recorded strings.
- For purity fields, inconsistent or missing methods produce `METHOD_UNKNOWN`. Matching method labels alone cannot establish that samples, assays or reporting bases are equivalent.

Within a [nested test table](data.md#prepare-records-for-review), use standard field names and a unique `test_item` for each test. Matching ignores test name capitalization and row order. Missing or repeated names need manual review. `TEST_ADDED` and `TEST_REMOVED` describe entries in the supplied tables. Check the source records to find out whether the underlying test was performed. For a purity test, supply the method on the test itself or on its parent report.

### Reading a comparison export

In the [fictional revision comparison](https://tools.seqline.bio/coa-comparison/#example), Birch has two findings. The revision changes from 1 to 2. For the `test_date` finding, `before_value` is `2025-02-12` and `after_value` is `2025-02-17`. Count distinct source rows when you need to know how many records changed.

| Export fields | What to check |
| --- | --- |
| `side`, `source`, `row` | The source file and row for the finding. For matched records this is the later row. |
| `previous_source`, `previous_row` | The earlier file and row when there is a match. |
| `match_basis` | `report` for a report match, `lot` for a fallback, blank when unpaired. |
| `before_report`, `after_report`, `before_lot`, `after_lot` | The identifiers supplied on each side. |
| `before_revision`, `after_revision` | The supplied revision labels. |
| `test_item`, `field`, `before_value`, `after_value` | The item, field and recorded values for the finding. A nested index such as `report_tests[0]` refers to the later array for matched tests and to the earlier array for a removed entry. |

Run the [COA checker](https://tools.seqline.bio/#example) on each file as well. Cedar has the same result in both files, but each exceeds its written limit. Keep copies of both reports and record the disputed field in a [quality discrepancy report](https://seqline.bio/resources#tool-discrepancy).

[User guide](index.md) · [File formats and field mapping](data.md)
