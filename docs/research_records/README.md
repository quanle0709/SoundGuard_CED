# Research records and public aggregates

## Publication scope

The owner authorized publication only of aggregates already in the school report. The original `HearVis_Full_Research_Dataset_v1.xlsx`, participant-level CSVs and qualitative comments remain local. No dataset license is assigned. The source workbook is 12,189 bytes; SHA-256: `c5844c90317167dcdf2e1b29b0b8c8827eb8fb094a260dc38440430820989749`.

The public [aggregate table](report_aggregates.csv) contains values recalculated from the workbook and already reported in the [unchanged school report](../reports/KT23_HearVis_FINAL.pdf). It is a derived table, not original observations. The [reproduction script](../../tools/audit_research_workbook.py) requires the privately held workbook and emits aggregates only.

## Workbook inventory

| Sheet | Data rows × columns | Contents and units | Evidence type |
|---|---:|---|---|
| 1. Kết quả kiểm tra từ và câu | 30 × 9 | Participant code, A/B group, condition/test-set order, words correct out of 20 and sentences correct out of 10 for each condition, incident note | Participant-level score totals; no item-level answer sheets |
| 2. Ngữ liệu Bộ đề 1 và 2 | 30 × 4 | Item category, item number, Vietnamese stimulus text in two sets | Test material, not results |
| 3. Phiếu khảo sát & Góp ý nhãn | 15 × 6 | Participant code; comfort, text clarity, caption speed and label clarity ratings 1–5; free-text feedback | Survey entries; not the same N as the paired test |
| 4. Log thông số kỹ thuật hệ thống | 11 × 3 | Metric name, value including units (ms, %, trials), configuration note | Manually recorded aggregate statements, not timestamped event logs |

All four sheets are visible, with no merged ranges and no Excel formulas. There are no exact duplicate data rows. Participant IDs are unique within each participant sheet; overlap between scores and survey is expected. The 28 empty cells are incident notes in sheet 1, not missing test scores. Scores fall within 0–20/0–10; survey ratings within 1–5. One sheet title exceeds Excel's 31-character convention: the source is retained unchanged.

No explicit sample/synthetic labels were found. This does **not** establish that every observation is original experimental data. Collection dates, original response forms, scoring records, consent records and full technical logs are absent from this workbook. Pseudonymous IDs, disability-study context, linked scores and free-text comments remain participant data even without names. The workbook has no evidence establishing redistribution consent.

## Reconciliation with the report

Recomputed totals match report Table 1: words 240/600 versus 465/600; sentences 100/300 versus 225/300. Each person's composite is `50*(words/20 + sentences/10)`. Compute the paired difference first, then its mean and t interval over 30 people, not 60 independent conditions. Mean difference is 39.583333 percentage points, with 95% t interval 35.768989–43.397678 (df=29). All 30 differences are positive, ranging from 20 to 60. Group A/B gains are 36.166667/43.0; excluding the two incident rows gives 39.107143 (N=28). The incident exclusion is sensitivity analysis, not the primary result.

Survey means and counts of ratings ≥4 match report Table 2: comfort 3.733333 and 10/15; clarity 4.133333 and 13/15; speed 3.533333 and 8/15; label clarity 3.066667 and 4/15. Fixed test-set order prevents independent separation of learning/order and test difficulty. Arithmetic agreement is not independent validation of data provenance or generalizable benefit.

Table 3 can be matched to sheet 4's summaries, but cannot be reconstructed from raw trials: 122/150 = 81.333333%; 98.4% of 500 implies 492 successful packets; 78% of 50 implies 39 familiar-voice successes. The 82% familiar-sound figure has no denominator. The 18 missed and 10 false-positive events do not provide a full confusion matrix or negative-event denominator. Do not calculate precision/specificity from them. The 124.7, 1014.0, 45.2 and 201.0 ms values have different timing boundaries; they cannot be added into a measured end-to-end latency. Sheet 4's V3/“embedded computer” wording does not identify a reproducible hardware/model configuration.

The report names DigitalOcean while the reviewed local acceptance evidence used a laptop server. This is an unresolved deployment-evidence difference, not a reason to edit the submitted report or adjust numbers.

## Reproduce aggregates

Install `openpyxl`, then run `python tools/audit_research_workbook.py PATH_TO_PRIVATE_WORKBOOK.xlsx --output report_aggregates.csv`. Values in CSV are calculated numbers, not Excel formulas; the original workbook contains none. Units and denominators are separate columns. No rows or comments from individual participants are exported by this public script.

## Earlier repository records

# Historical Research Records

This directory contains retained reports from earlier SoundGuard/HearSafe evaluation stages. They are historical evidence, not instructions for the current repository layout.

- [`SOUNDGUARD_BENCHMARK_AUDIT_3_LAYER.md`](SOUNDGUARD_BENCHMARK_AUDIT_3_LAYER.md) records the three-layer benchmark audit.
- [`SOUNDGUARD_LAYER2_COMPUTER_ONLY_FINAL.md`](SOUNDGUARD_LAYER2_COMPUTER_ONLY_FINAL.md) records the Layer 2 computer-only evaluation.

The reports were moved here without changing their contents. Their original root paths remain visible in frozen manifests and historical status records, which correctly describe the repository at the time of those experiments.
