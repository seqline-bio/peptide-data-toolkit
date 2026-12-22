---
title: Peptide COA Review Rules and Lot Mismatch Examples
description: Understand peptide COA check results, including lot mismatches, ambiguous reports and insufficient data. See how the toolkit reads limits, units and dates.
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

Provide the earlier file first and the proposed revision second. The tool matches records by issuer, report number and test item, with issuer, product, lot and test item as a fallback. Record order is irrelevant. Missing identity, ambiguous matches and unmatched records require review.

- A change of product or lot under a matched report flags `IDENTITY_CHANGED`. A change in source type flags `SOURCE_CHANGED`. Resolve these before interpreting other fields.
- `REVISION_CHANGED` and `FIELD_CHANGED` flag differences for review. Changes may reflect formatting alone. For a nested test table, compare both original tables.
- For purity fields, inconsistent or missing methods produce `METHOD_UNKNOWN`. Matching method labels alone cannot establish that samples, assays or reporting bases are equivalent.

Run the [COA checker](https://tools.seqline.bio/#example) on each file as well. In the [fictional revision comparison](https://tools.seqline.bio/coa-comparison/#example), Cedar has the same result in both files, but each exceeds its written limit. Keep copies of both reports and record the disputed field in a [quality discrepancy report](https://seqline.bio/resources#tool-discrepancy).

[User guide](index.md) · [File formats and field mapping](data.md)
