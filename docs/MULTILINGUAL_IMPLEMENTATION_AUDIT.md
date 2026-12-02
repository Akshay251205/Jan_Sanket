# Multilingual implementation audit

Original audit: 2026-11-15. NLP update: 2026-12-02. This update checked the
relevant NLP code and data inventory; it made no changes to dataset files.

## Verified data coverage

| Data | Actual coverage | Safe implemented use |
| --- | --- | --- |
| Civic complaints | 120 unique, balanced English/Hindi civic transcripts; six categories, 20 each | Small category baseline and local embedding demonstration only |
| Hindi sentiment | 4,182 training, 523 validation, 523 test; negative/neutral/positive | Hindi character TF-IDF + Logistic Regression; supplied splits retained |
| Hinglish sentiment | 2,766 Roman/mixed rows; 2,715 unique normalized texts | Character/word TF-IDF + Logistic Regression; deterministic stratified 80/20 split |
| Hindi NER | 75,827/10,851/21,657 records in train/validation/test; 23 BIO labels | Inventory only; no trained inference model |
| English-Hindi parallel text | 520 aligned development and 2,507 aligned held-out test pairs | Alignment inspection only; no training split exists |

The `raw/source_originals` copies duplicate the canonical NER, translation,
and category-example files. JSON and CoNLL NER are alternate representations,
not extra training rows. The civic metadata refers to audio paths that are not
included. Dataset provenance and licence remain unverified.

## Implemented model choice

Hindi uses an in-memory character 2–5 gram TF-IDF + balanced Logistic Regression
model trained only on the supplied 4,182-row Hindi training split. On the fixed
523-row validation split, accuracy is **0.7266** and macro F1 is **0.7018**;
the previous Hindi configuration measured **0.7170** accuracy and **0.6847**
macro F1 on that same validation split. The held-out Hindi test split remains
training-free; the updated model measured **0.7361** accuracy and **0.6977**
macro F1 there.

Hinglish uses character and word TF-IDF features with balanced Logistic
Regression. Case-insensitive whitespace duplicates are removed before a
deterministic stratified 80/20 validation split (random_state=42): 2,172
training rows and 543 validation rows. The validation result is accuracy
**0.7551** and macro F1 **0.7436**; this split was used for feature selection
and is not an independent test. Both sentiment corpora are general-domain, not
civic-complaint ground truth, so these metrics are not a claim of civic-language
reliability.

Duration and current-concern extraction remain transparent phrase rules with
verbatim evidence, not trained models: the supplied datasets have no labels for
those fields. Mixed-script text uses a combined Hindi/Hinglish model; English
sentiment remains a lexical baseline. Models are cached in memory per API
process, with no network download or persisted model artifact.

## Resource and download check

The datasets occupy about 220.15 MiB (raw originals about 109.95 MiB). The
sentiment classifiers need no network access or persisted disk space; each is
trained lazily and cached per API process from its documented training rows.
`torch` is present as an optional CPU package but is not used by these models.
No transformer, NER, or translation model has been downloaded or enabled for
these analysis paths.

For a future NER or translation addition, a separately licensed model/weights
and a reproducible evaluation run are required before exposing the capability.
For translation, a permitted training corpus is additionally essential because
the current files provide only development and held-out test pairs.

## Feature status

Implemented: FastAPI/SQLite complaint workflow, citizen/admin permissions,
status history, responses, React UI, dataset inventory, local preprocessing,
Hindi/Hinglish trained sentiment, civic category baseline, phrase-based
duration/concern extraction, summary, similarity, and research demonstrations.

Missing by design: trained civic urgency; evaluated English civic sentiment;
NER inference; translation; semantic retrieval; uploads/maps; and
production deployment hardening. These are not presented as supported.
