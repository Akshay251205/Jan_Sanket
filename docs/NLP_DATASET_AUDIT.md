# NLP dataset audit

## Scope

This report summarizes the supplied dataset inventory and the checks relevant
to the current NLP comparisons. Original dataset files were not edited.
Counts and duplicate findings are documented in the project
[`DATASET_AUDIT.md`](./DATASET_AUDIT.md); this report focuses on model
evaluation boundaries and known limitations.

## Dataset inventory

| Dataset | Supplied size and labels | Evaluation notes |
| --- | --- | --- |
| Civic complaint categories | 120 records; six balanced categories (20 each); 60 English and 60 Hindi | No exact analysis-text duplicates were found. `is_synthetic` is blank; source provenance and licence are unconfirmed. |
| Hindi sentiment | 4,182 train / 523 validation / 523 test; Negative, Neutral, Positive | Train has four excess normalized duplicates. Exact normalized overlaps: train↔validation 2 (one has conflicting labels), train↔test 0, validation↔test 1. |
| Hinglish sentiment | 2,766 source rows; 545 Negative / 1,234 Neutral / 987 Positive | 51 excess rows after case-fold + whitespace normalization. Current experiment deduplicates before its 2,172/543 train/validation split. Source-level or semantic near-duplicates were not evaluated. |
| Hindi NER | 75,827 train / 10,851 validation / 21,657 test; 23 BIO tags | Exact token/tag examples overlap train↔validation 30, train↔test 72, validation↔test 14. Shared token sequences with conflicting tag sets: 10, 18, and 1 for those pairs. No NER inference model is integrated. |
| English–Hindi parallel text | 520 development pairs / 2,507 test pairs | No supplied training split; test data must not be treated as training data. |

## Comparison data handling

- Civic category evaluation used all 120 rows in fixed five-fold grouped
  out-of-fold experiments. The grouping key is category plus numeric source
  filename ordinal, keeping English/Hindi ordinals together. Pairing is a
  proxy, not verified provenance. The source files themselves are unchanged.
- Hindi sentiment model comparisons used 523 validation rows and did not read
  the fixed test set. Four duplicate training rows were removed; two
  normalized training records overlapping validation were excluded from
  fitting. The known validation duplication remains a limitation.
- Hinglish comparison deduplicated text by case-folding and collapsing
  whitespace, then used a deterministic stratified 80/20 split with seed 42:
  2,172 training and 543 validation examples.
- Error result files store row identifiers/labels and predictions, not
  complaint text. No reported validation result is an independent civic
  benchmark.

## Data quality and governance risks

1. **Civic corpus size and provenance:** 20 examples per class is insufficient
   for robust deployment decisions; synthetic/source status and licensing are
   unconfirmed.
2. **Hindi sentiment split contamination:** duplicate/overlap records,
   including one conflicting-label overlap, can bias evaluation. Training
   overlap was excluded in the new comparison, but validation remains supplied
   and should not be treated as clean external evidence.
3. **Hinglish source dependence:** exact whitespace/case duplicates were
   removed, but semantic near-duplicates and shared source/template leakage
   were not measured.
4. **NER split overlap:** exact examples and conflicting repeated sequences
   cross official splits. Do not rely on naïve NER test scores without a
   provenance-aware re-split.
5. **No task labels for extraction/urgency:** available corpora do not provide
   adjudicated civic duration, concern-status, evidence-span, or urgency
   annotations. The corresponding regexes cannot be quantitatively validated
   from these files.

## Recommendations

- Confirm provenance, consent, licensing, and label definitions before
  training or sharing civic examples.
- Preserve immutable source files; create versioned, documented derived
  splits with source/duplicate grouping.
- Resolve Hindi cross-split conflicts with dataset provenance rather than
  silently changing labels.
- Add an independently annotated civic test set with language, category,
  sentiment, current status, duration/frequency, and exact evidence spans.
- Keep original test sets untouched until the split and evaluation protocol
  are agreed; do not infer real-world readiness from current exploratory
  results.
