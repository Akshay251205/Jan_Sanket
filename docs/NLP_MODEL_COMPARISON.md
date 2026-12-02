# NLP model comparison

## Civic category task

**Data:** 120 supplied records, six balanced labels (20 each), 60 English and
60 Hindi.  
**Evaluation:** fixed five-fold `StratifiedGroupKFold`, seed 42. A source
filename category/ordinal is the group, keeping matching English/Hindi
ordinals together. This is a conservative proxy; source provenance and
bilingual pairing have not been independently confirmed. All listed metrics
are out-of-fold on the same small corpus.

| System | Configuration | Accuracy | Macro F1 | Coverage | Selective accuracy |
| --- | --- | ---: | ---: | ---: | ---: |
| Keyword rules | Existing runtime rules | 0.4333 | 0.5779 | 0.4417 | 0.9811 |
| Original word LR | Word TF-IDF 1–2 grams + Logistic Regression | 0.2667 | 0.2678 | 1.0000 | 0.2667 |
| Balanced word LR | Word TF-IDF 1–2 grams + balanced Logistic Regression | 0.3250 | 0.3162 | 1.0000 | 0.3250 |
| Character LR | `char_wb` TF-IDF 2–5 grams + balanced Logistic Regression | 0.3667 | 0.3534 | 1.0000 | 0.3667 |
| Combined LR | Word and `char_wb` TF-IDF + balanced Logistic Regression | 0.3583 | 0.3446 | 1.0000 | 0.3583 |
| Combined SVM | Word and `char_wb` TF-IDF + balanced LinearSVC | 0.3667 | 0.3535 | 1.0000 | 0.3667 |

Per-language results for the leading standalone classifier comparisons:

| System | English accuracy / macro F1 (n=60) | Hindi accuracy / macro F1 (n=60) |
| --- | --- | --- |
| Character LR | 0.3333 / 0.3222 | 0.4000 / 0.3844 |
| Combined SVM | 0.3333 / 0.3113 | 0.4000 / 0.3789 |

The keyword rule's 0.9811 selective accuracy means 52 correct predictions
among 53 non-abstained examples; it abstained on 67/120 examples. The
rule/model agreement with combined SVM reached macro F1 0.3655 at 0.2667
coverage and 0.9688 selective accuracy. Agreement trades away most coverage
and is not part of runtime inference.

No candidate was deployed. The corpus is too small and provenance is
unconfirmed; the current rules were also developed in the same project
context, so their score is descriptive rather than an unbiased external
estimate.

## Sentiment task

Both corpora are general-domain. Hindi used the existing validation set
(n=523); four duplicate training rows and two normalized training rows that
overlapped validation were excluded from fitting, leaving 4,176 training
examples. The fixed Hindi test split was not read. Hinglish was case-folded
and whitespace-deduplicated before a deterministic stratified split
(random_state 42; 2,172 train / 543 validation).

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

The comparison feature configurations use TF-IDF word n-grams (1–2) and
character n-grams (2–5). Hindi uses a character analyzer; Hinglish uses
`char_wb`. Logistic Regression is class-balanced, `liblinear`, and capped at
600 iterations. The comparison LinearSVC is class-balanced. Combined
features use a `FeatureUnion`.

These are validation comparisons, not independent test measurements. The
Hindi validation set has known normalized cross-split duplicates, though
overlapping training records were excluded. The Hinglish dataset has not
received source-level near-duplicate analysis. Neither result supports
civic-domain or real-world sentiment claims. No comparison model is deployed.

## Reproducibility

Run from the repository root:

```powershell
.\venv\Scripts\python.exe -m scripts.evaluate_civic_models
.\venv\Scripts\python.exe -m scripts.evaluate_sentiment_models
```

Result files:
[`civic_model_comparison.json`](../experiments/results/civic_model_comparison.json)
and
[`sentiment_model_comparison.json`](../experiments/results/sentiment_model_comparison.json).
They contain per-class metrics, confusion matrices, and error identifiers;
the sentiment comparison does not store complaint text.
