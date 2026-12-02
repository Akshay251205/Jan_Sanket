# NLP evaluation report

## Scope and safeguards

The evaluations use the existing supplied datasets only. No raw dataset was
edited. Category experiments use the full 120-row civic set in grouped
five-fold out-of-fold evaluation; sentiment comparisons use existing
validation data only. The fixed Hindi sentiment test split was not read for
model comparison. Candidate models were not selected for deployment.

The civic corpus has six categories with 20 records each, evenly split
between English and Hindi. Category/source filename ordinals were grouped so
matching English/Hindi ordinals stay in one fold. This is only a conservative
proxy for bilingual/source pairing, not verified provenance. The set is small,
and results are exploratory rather than an independent benchmark.

## Civic category comparison

| System | Accuracy | Macro F1 | Coverage | Selective accuracy |
| --- | ---: | ---: | ---: | ---: |
| Existing keyword rules | 0.4333 | 0.5779 | 0.4417 | 0.9811 |
| Original word TF-IDF + Logistic Regression | 0.2667 | 0.2678 | 1.0000 | 0.2667 |
| Balanced word TF-IDF + Logistic Regression | 0.3250 | 0.3162 | 1.0000 | 0.3250 |
| Character TF-IDF + Logistic Regression | 0.3667 | 0.3534 | 1.0000 | 0.3667 |
| Combined word/character TF-IDF + Logistic Regression | 0.3583 | 0.3446 | 1.0000 | 0.3583 |
| Combined word/character TF-IDF + LinearSVC | 0.3667 | 0.3535 | 1.0000 | 0.3667 |

The current keyword system abstained on 55.83% of examples. Its 0.9811 selective
accuracy applies only to the 44.17% it classified; it is not overall accuracy
or a probability of correctness. The highest macro-F1 system is the rule/model
agreement with combined LinearSVC (0.3655) at only 0.2667 coverage and 0.9688
selective accuracy; it also remains exploratory and is not deployed.

## Sentiment comparison

| Language | System | Accuracy | Macro F1 |
| --- | --- | ---: | ---: |
| Hindi | Existing lexical baseline | 0.4436 | 0.3400 |
| Hindi | Word TF-IDF + Logistic Regression | 0.7036 | 0.6717 |
| Hindi | Character TF-IDF + Logistic Regression | 0.7266 | 0.7027 |
| Hindi | Combined TF-IDF + Logistic Regression | 0.7228 | 0.6916 |
| Hindi | Combined TF-IDF + LinearSVC | 0.7036 | 0.6838 |
| Hinglish | Existing lexical baseline | 0.4512 | 0.2554 |
| Hinglish | Word TF-IDF + Logistic Regression | 0.6851 | 0.6758 |
| Hinglish | Character TF-IDF + Logistic Regression | 0.7145 | 0.6945 |
| Hinglish | Combined TF-IDF + Logistic Regression | 0.7551 | 0.7436 |
| Hinglish | Combined TF-IDF + LinearSVC | 0.8085 | 0.8001 |

Hindi used 4,176 deduplicated training records and 523 validation records;
four repeated training records and two training records overlapping
validation were removed from fitting. Hinglish used a case-folded,
whitespace-deduplicated deterministic stratified split: 2,172 training and
543 validation records.

These are general-domain sentiment datasets, not citizen complaint labels.
The Hinglish LinearSVC and Hindi character model scores do not establish
civic-domain validity or real-world performance. No sentiment test score was
used to select a candidate.

## Limitations and interpretation

- The civic set is small and has unconfirmed source provenance/licence.
- Filename ordinal grouping is a proxy; bilingual pairing and broader
  near-duplicate leakage are not verified.
- The fixed runtime rules were already developed against the project context;
  their grouped score is descriptive, not an unbiased held-out estimate.
- Sentiment validation scores are exploratory and general-domain. Hindi
  validation itself contains normalized cross-split duplicates; overlapping
  training rows were excluded, but validation remains as supplied.
- The experiments compare fixed configurations; they do not prove the
  superiority of a model or justify replacing the current runtime.
- The 22-case synthetic category smoke test in earlier audit notes is only a
  regression smoke check, not an independent benchmark.
- These results do not establish sentiment, duration, current-concern,
  urgency, fairness, or operational accuracy on real civic reports.

Detailed system configurations and per-language/class metrics are in
[`NLP_MODEL_COMPARISON.md`](./NLP_MODEL_COMPARISON.md); representative failure
patterns are discussed in [`NLP_ERROR_ANALYSIS.md`](./NLP_ERROR_ANALYSIS.md).
Reproduce the JSON outputs with
`python -m scripts.evaluate_civic_models` and
`python -m scripts.evaluate_sentiment_models` from the repository root.
