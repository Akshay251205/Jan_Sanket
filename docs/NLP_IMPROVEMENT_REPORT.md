# NLP improvement report

## What changed

The approved follow-up was limited to the existing six-category taxonomy,
selected duration/current-concern handling, reproducible comparisons, and
focused regressions. Original datasets were not modified.

- Added `normalize_for_matching()` in
  [`preprocessing.py`](../backend/app/nlp/preprocessing.py). It returns a
  separate NFKC/case-folded token view and maps a small explicit set of common
  Roman-Hindi spellings to canonical forms. The original complaint remains
  unchanged; this is not general transliteration or stemming.
- Applied the matching view to the category keyword matcher. Existing labels
  are preserved, clear drainage terms map to Sanitation, and ties/no-match
  inputs abstain for human review.
- Expanded deterministic extraction for selected duration and frequency
  phrases, including “since yesterday,” “from last Monday,” “daily,” “every
  morning,” and “twice a week.” Added sentence-level safeguards for selected
  explicitly future, historical, resolved, and recurring concern statements.
  Evidence remains a source substring.
- Added fixed grouped five-fold civic category comparisons and validation-only
  Hindi/Hinglish sentiment comparisons. Detailed scripts, metrics, and
  limitations are reported in
  [`NLP_MODEL_COMPARISON.md`](./NLP_MODEL_COMPARISON.md).
- Added targeted regressions for normalization, category matching, temporal
  and status extraction, exact evidence, and safeguards against accidentally
  comparing on forbidden/overlapping data.

## Measured results

The full backend suite passed **35 tests**. On the existing 120-row civic set,
the best fixed classifier comparison reached 0.3667 accuracy and 0.3535 macro
F1 (combined word/character TF-IDF + LinearSVC); grouped source-ordinal folds
were used. The existing keyword rules had 0.4333 accuracy at 0.4417 coverage.
These results are exploratory and development-informed, not independent
real-world validation.

Sentiment comparisons used existing general-domain validation data only.
Hindi character TF-IDF + Logistic Regression scored 0.7266 accuracy / 0.7027
macro F1; Hinglish combined TF-IDF + LinearSVC scored 0.8085 / 0.8001. No
candidate was selected or deployed, and neither score establishes civic
sentiment performance.

The prior 22-case synthetic smoke result is not used as a model-selection
metric. It only records the behavior of a small authored regression set.

## What did not change

- The civic category taxonomy and original dataset files were preserved.
- No transformer, external dataset, hosted inference, training weights, or
  runtime candidate model was added.
- The category confidence remains an uncalibrated keyword-hit ratio.
- Urgency remains `Needs human review`; sentiment is not used to infer safety
  risk.
- No accuracy claim is made for current-concern or duration extraction because
  the supplied data has no corresponding human-labelled evaluation set.

## Remaining work

Obtain provenance/licence confirmation and a larger, adjudicated civic corpus
with independent train/development/test splits. Measure category, sentiment,
status, duration/frequency, and evidence spans by language. Until then, keep
the current output human-reviewed and do not treat these comparisons as proof
of production readiness.
