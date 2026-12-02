# CivicPulse NLP architecture audit

**Audit date:** 2026-12-02  
**Scope:** Initial source/data inspection plus the subsequently authorized,
reversible NLP improvements and read-only evaluations documented below.
Original dataset files were not changed.

## Executive summary

CivicPulse is a hybrid NLP application, not one end-to-end trained model. The
runtime combines reversible Unicode/Hinglish matching normalization, a
six-label keyword classifier, general-domain Hindi/Hinglish sentiment models,
phrase-based duration/current-concern extraction, an extractive summary,
optional OpenAI hosted analysis, and optional local model adapters. Urgency is
not inferred from complaint text: the NLP response always returns
`Needs human review`; a separate queue-priority rule counts nearby active
complaints.

The 120-row civic corpus was compared using grouped five-fold out-of-fold
predictions. Character TF-IDF + balanced Logistic Regression reached
**0.3667 accuracy / 0.3534 macro F1**; combined TF-IDF + LinearSVC reached
**0.3667 / 0.3535**. The current keyword rules had **0.4333 accuracy /
0.5779 macro F1 at 0.4417 coverage**, with **0.9811 selective accuracy**.
These small-corpus, development-informed results are exploratory, not an
independent benchmark or evidence of real-world performance.

Validation-only sentiment comparisons measured Hindi character TF-IDF +
Logistic Regression at **0.7266 / 0.7027 accuracy / macro F1**, and Hinglish
combined TF-IDF + LinearSVC at **0.8085 / 0.8001**. The sentiment datasets
are general-domain; the held-out sentiment test split was not used for model
comparison, and no candidate was deployed.

The most urgent research-quality finding is split contamination in supplied
data: exact normalized Hindi sentiment text overlaps train/validation and
validation/test, one overlap has conflicting sentiment labels; Hindi NER has
exact token/tag examples repeated across official splits, plus repeated token
sequences with inconsistent tags. Original dataset files remain untouched.

## 1. Current pipeline and code map

### Request path

1. `POST /nlp/analyse` calls `analyze_complaint_text()` in
   [`backend/app/main.py`](../backend/app/main.py).
2. The local path calls `predict()` in
   [`backend/app/nlp/civic.py`](../backend/app/nlp/civic.py). It invokes
   preprocessing/language detection, keyword category scoring, local
   sentiment routing, duration/concern/action rules, location regexes, and
   extractive summarization.
3. Similar reports are added using lexical token overlap in the database.
4. If `OPENAI_API_KEY` is configured, schema-constrained hosted analysis
   replaces language, sentiment, duration, current-concern and previous-action
   fields. Evidence strings are required to be literal substrings of the
   original complaint. The local category and urgency values remain.
5. If hosted analysis fails or is unconfigured, the endpoint discloses the
   local fallback.
6. Complaint creation uses the same analysis path and stores its outputs.

### NLP and adjacent modules

| File | Current responsibility |
| --- | --- |
| [`backend/app/nlp/preprocessing.py`](../backend/app/nlp/preprocessing.py) | Script/language heuristic, tokenization, reversible matching normalization, stop-word filtering, term counts, per-input TF-IDF. |
| [`backend/app/nlp/civic.py`](../backend/app/nlp/civic.py) | Six-category keyword rules, heuristic confidence, local sentiment routing, evidence regexes, recommendations, locations, and output assembly. |
| [`backend/app/nlp/sentiment.py`](../backend/app/nlp/sentiment.py) | In-memory TF-IDF + Logistic Regression training, inference, and Hindi/Hinglish evaluation. |
| [`backend/app/nlp/evaluation.py`](../backend/app/nlp/evaluation.py) | Grouped five-fold civic category comparisons; not used by runtime classification. |
| [`backend/app/nlp/sentiment_evaluation.py`](../backend/app/nlp/sentiment_evaluation.py) | Validation-only sentiment model comparisons; no candidate deployment. |
| [`backend/app/nlp/multilingual.py`](../backend/app/nlp/multilingual.py) | Optional local IndicLID, multilingual sentence-embedding and IndicTrans2 availability gates. |
| [`backend/app/services/hosted_analysis.py`](../backend/app/services/hosted_analysis.py) | Optional OpenAI Responses API request with strict schema and evidence-substring validation. |
| [`backend/app/services/summaries.py`](../backend/app/services/summaries.py) | Verbatim sentence selection for factual summary fallback. |
| [`backend/app/services/translation.py`](../backend/app/services/translation.py) | IndicTrans2 adapter availability gate; does not execute translation itself. |
| [`backend/app/services/research.py`](../backend/app/services/research.py) | Dataset inventory, NumPy CBOW/Skip-gram demonstration, synthetic attention demo, frequency summary, and civic TF-IDF evaluation. |

No separate production model-training pipeline or notebook was found.
Sentiment models fit lazily in-process and are cached; the research
comparisons are explicit scripts and write JSON result files. Their fitted
comparison models are not persisted or used by runtime inference.
The NumPy embedding demonstration trains in memory and does not persist model
weights. No NER training/inference pipeline is present.

## 2. Preprocessing

- `script_of()` counts Devanagari and ASCII letters; `language_of()` calls any
  Devanagari text Hindi and classifies Latin text as Hinglish when at least two
  terms match a small Roman-Hindi vocabulary, otherwise English.
- Optional IndicLID FastText can replace that estimate when both its model
  artifact and `fasttext` package are present. The configured IndicLID,
  MiniLM embedding and IndicTrans2 locations were unavailable in the runtime
  check.
- `tokenize()` lowercases and extracts `[\w\u0900-\u097f]+`. English and Hindi
  stop lists are small; no stemming, lemmatization, general transliteration,
  spell correction, repeated-character normalization, or abbreviation
  expansion is performed.
- English negation (`not`, `no`) and Hindi `नहीं` are not in the stop lists.
  Roman Hindi avoids English stop-word removal by using an empty stop list,
  which also leaves many non-content terms.
- `analyse()` returns the original text and a separate tokenized string.
  However, its TF-IDF vectorizer is fitted to a single complaint at a time;
  document-frequency information is therefore not learned from a corpus.
- `normalize_for_matching()` creates a separate NFKC/case-folded view and
  canonicalizes a small explicit alias list (`paani`, `nhi`, `nahin`, `rha`,
  and related forms). The original text remains available and is not
  overwritten. This is intentionally limited, not general transliteration.

## 3. Category classification and confidence

The runtime classifier counts distinct token intersections with six keyword
sets: Water Supply, Electricity, Healthcare, Sanitation, Roads/Transport, and
Ration/Aadhaar. Clear drainage tokens are forced to Sanitation. A unique
highest score is selected; ties and zero matches abstain as `Needs human
review`.

The reported `category_confidence` is `winning keyword hits / number of
distinct observed tokens`. The response correctly marks
`confidence_supported: false`; this ratio is **not a probability**, is not
calibrated, and is sensitive to complaint length and tokenization. Category
ties and zero-match inputs abstain as `Needs human review`. Negation and
sentence context do not affect category scoring. Multi-issue text can still
produce a single dominant label without representing every issue.

Separate model comparisons are documented in
[`NLP_MODEL_COMPARISON.md`](./NLP_MODEL_COMPARISON.md). Civic evaluation uses
five-fold `StratifiedGroupKFold` over all 120 rows, grouping category/source
ordinal pairs so English/Hindi ordinal counterparts stay together. The
ordinal pairing is a proxy, not verified provenance. The fixed keyword rules
had 0.4417 coverage and 0.9811 selective accuracy; the 55.83% abstention rate
means the high selective accuracy does not describe full-coverage accuracy.
No comparison candidate is deployed.

## 4. Sentiment

- Runtime Hindi uses character TF-IDF 2–5 grams + Logistic Regression;
  runtime Hinglish uses combined character-within-word TF-IDF 2–5 grams and
  word TF-IDF 1–2 grams + Logistic Regression.
- The new comparison fits fixed word, character, and combined TF-IDF
  Logistic Regression systems plus combined TF-IDF LinearSVC. Hindi
  comparison training removes exact normalized duplicates and excludes
  training rows overlapping validation. Hinglish comparison deduplicates
  case-folded/whitespace-normalized text before its deterministic stratified
  80/20 split (seed 42).
- Mixed text uses the same combined feature approach fitted to Hindi training
  plus the Hinglish training partition.
- English fallback is a positive/negative lexicon hit-count comparison; ties
  return Neutral. Local models have only Positive/Negative/Neutral classes.
  Civic phrase overrides can replace the Hindi/Hinglish model result.
- Optional hosted analysis additionally allows Mixed and Unclear sentiment;
  it was not live-tested during this audit.

Observed existing evaluator results:

| Language/task | Best validation candidate | Training/evaluation | Accuracy | Macro F1 | Scope |
| --- | --- | --- | ---: | ---: | --- |
| Hindi | Character TF-IDF + balanced Logistic Regression | 4,176 train / 523 validation | 0.7266 | 0.7027 | General-domain sentiment |
| Hinglish | Combined TF-IDF + balanced LinearSVC | 2,172 train / 543 validation | 0.8085 | 0.8001 | General-domain mixed text |

These are exploratory validation comparisons, not test-set metrics or civic
complaint performance. The result JSON includes confusion matrices and
per-class metrics. Lexical counts and phrase overrides are not compositional:
negation scope, contrast, sarcasm, mixed sentiment and whether a complaint
remains unresolved can be confused.

## 5. Duration, current concern, and fact extraction

- Local duration extraction recognizes amounts (digits, a limited number
  vocabulary, `few`/`several`) with days/weeks/months/hours/years and optional
  prefixes such as `for`, `since`, `last`, `pichle`, `पिछले`. It returns one
  earliest match and its exact source span.
- It additionally recognizes `since yesterday` and `from last <weekday>`.
  Frequency patterns include `daily`, `every morning`, `twice a week`, and a
  small set of Hindi forms. It does not represent calendar intervals,
  multiple independent durations/frequencies, or a full temporal timeline.
- Current-concern logic is a set of sentence-level regex rules for selected
  unavailable services, active issue wording, no-action language, recognized
  resolution and recurrence. It returns one concern/evidence pair, not
  sentence-indexed results for every issue. Future/hypothetical modality,
  temporary resolution, coreference and contradictory statuses are not
  systematically represented.
- Previous-action detection is lexical (`complaint`, `report`, selected Hindi
  terms) and does not reliably distinguish actions actually completed from
  actions merely proposed or denied.
- Location extraction is an English-only capitalized-phrase regex after
  `in`/`at`/`near`. Hindi/Hinglish named entities and organization/department
  extraction are not implemented. The supplied NER corpus is not connected
  to an inference pipeline.
- `issue` and `affected_service` are populated from the predicted category,
  not always explicitly mentioned facts. The response has no general
  explicit/inferred/unknown provenance flag per field.

## 6. Urgency, summaries, and translation

- The local NLP `urgency` is a constant `Needs human review`; no urgency model
  or labeled urgency dataset exists. Separately, queue `priority` is assigned
  from nearby active reports of the same category: repeated reports can raise
  High/Critical priority. This is not a semantic safety-risk assessment.
- `factual_summary()` ranks sentences by token count and selects the longest
  one, or up to three in detailed mode. The research endpoint uses a
  frequency-weighted sentence score. Both are extractive, but neither compares
  TF-IDF sentence scoring, TextRank, redundancy, or relevance to current
  status; no reference summaries or ROUGE/factuality evaluation are available.
- A local `ml_models/hindi-en` directory contains about 1.17 GB of MarianMT
  OPUS hi→en artifacts; its bundled README states Apache-2.0. It is not wired
  into inference. The current translation service checks for an IndicTrans2
  artifact/adapter, reports unavailable in the observed environment, and
  returns no translation. The parallel dataset has dev/test only, no supplied
  training split.

## 7. Dataset inventory and leakage findings

Counts below were checked against the current files. Original data was not
modified.

| Dataset | Rows / schema / labels | Findings |
| --- | --- | --- |
| Civic complaints | 120; `complaint_id`, `text`, `source_transcript`, `category`, `language`, `script`, source metadata; 6 classes × 20, balanced 60 English / 60 Hindi | Exact analysis text duplicates: 0. `is_synthetic` is blank for all rows; source provenance/licence is unconfirmed. |
| Hindi sentiment | Train 4,182; validation 523; test 523; `sentiment`, `text`, `split`, `data_source`; Negative/Neutral/Positive | Train has 4 excess normalized duplicate rows. Normalized text overlap: train↔validation 2 (one text has conflicting label sets), train↔test 0, validation↔test 1. Use fixed test only once and resolve provenance/split issues before future model selection. |
| Hinglish sentiment | 2,766; `source_row_id`, `text`, `sentiment`, `label`, `data_source`; 545 Negative, 1,234 Neutral, 987 Positive | 51 excess rows after casefold + whitespace normalization; current split code removes these before its 2,172/543 stratified split. Near-duplicate or source-level leakage is unmeasured. |
| Hindi NER | JSON `id`, `tokens`, `ner_tags`; 75,827 train / 10,851 validation / 21,657 test; 23 BIO labels including `O` | JSON and CoNLL are alternate representations. Exact token+tag examples overlap train↔validation 30, train↔test 72, validation↔test 14. Shared token sequences with conflicting tag sets: 10, 18, and 1 respectively. This makes naïve held-out NER evaluation unreliable; no NER model is currently implemented. |
| English–Hindi parallel text | 520 dev pairs, 2,507 test pairs, one sentence per line | No train split; test must not be used for training. |

Hindi sentiment class counts are train 567/1,789/1,826, validation 77/223/223,
and test 68/214/241 (Negative/Neutral/Positive). Civic class labels in the CSV
are lowercase snake case, while runtime categories use title-case display
labels; integration relies on those being semantically mapped rather than
identical strings.

## 8. API and tests

NLP-facing routes include `/nlp/analyse`, `/nlp/preprocess`,
`/nlp/language-identify`, `/models/status`, `/translation`, `/summaries`,
`/similarity/search`, and protected `/research/*` demonstrations/evaluators.
The shared response includes original text, category, confidence metadata,
sentiment/method, duration and concern evidence, previous action, summary,
recommendation, urgency, warnings and technical details.

Current tests in `backend/tests/test_core.py`,
`backend/tests/test_hosted_analysis.py`, and `backend/tests/test_api.py` cover
selected English/Hindi/Hinglish cases, sentiment evaluation thresholds,
duration/current-concern evidence, resolution/recurrence, hosted evidence
validation/fallback, and representative API behavior. The full backend suite
most recently passed **35 tests**. Focused category and extraction regressions
and evaluation-safeguard tests are included. Coverage remains sparse for
English sentiment, sentiment contrast, ambiguity outside tested cases,
multiple issues, urgency, location/NER, long text and summary quality.

## 9. Remaining recommendations

1. **Repair evaluation data boundaries first.** Review the Hindi sentiment
   cross-split duplicates/conflict and NER overlaps/tag disagreements against
   provenance. Do not edit raw files; prepare versioned processed splits and
   document exclusions. Keep the existing held-out test data out of tuning.
2. **Create a human-labelled civic evaluation set.** Label category,
   sentiment, status, duration, frequency, evidence spans and urgency with
   adjudication guidance; keep it separate from synthetic development cases.
   Existing 120 civic examples are too small for reliable model selection.
3. **Expand the reproducible baselines.** The current comparisons report
   grouped category metrics, per-language breakdowns, confusion matrices,
   sentiment class metrics and abstention coverage. Add span-level evaluation
   when human-labelled extraction data exists.
4. **Treat current category comparisons as exploratory only.** They include
   rules, word/character/combined TF-IDF, Logistic Regression, LinearSVC, and
   conservative rule/model agreement. Validate on larger, source-verified
   data before selecting a model; do not tune on a test set.
5. **Continue reversible preprocessing evaluation.** A limited NFKC and
   Hinglish alias view is now used for category matching. Add variants only
   with reviewed cases and regression/evaluation evidence; retain original
   text and negation.
6. **Handle sentiment as a separate task from complaint status and urgency.**
   Preserve existing data boundaries, add class-wise error analysis, and
   collect civic labels before claiming civic sentiment performance. Consider
   Mixed/Unclear only with explicit annotation rules.
7. **Expand temporal/status evaluation.** Current rules add selected
   duration/frequency forms and historical/future/resolution guards, but
   sentence-level status, multiple issues, coreference and contradiction
   handling remain incomplete.
8. **Keep urgency explainable and abstaining.** Add only evidence-backed risk
   cues after a reviewed policy/label set exists; return reasons, quote spans
   and human-review status. Do not use sentiment as a proxy for safety risk.
9. **Evaluate summaries and integration.** Compare extractive methods against
   human reference facts/status, measure evidence coverage/negation retention,
   and preserve current API fields with compatibility tests.

Follow-up code and evaluation changes were authorized after the initial
inspection. Their scope and measured results are reported in
[`NLP_IMPROVEMENT_REPORT.md`](./NLP_IMPROVEMENT_REPORT.md),
[`NLP_MODEL_COMPARISON.md`](./NLP_MODEL_COMPARISON.md),
[`NLP_ERROR_ANALYSIS.md`](./NLP_ERROR_ANALYSIS.md), and
[`NLP_DATASET_AUDIT.md`](./NLP_DATASET_AUDIT.md).
