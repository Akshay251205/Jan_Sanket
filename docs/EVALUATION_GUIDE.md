# Evaluation guide

An administrator can call `POST /research/evaluate/civic-baseline` to create
`experiments/results/civic_tfidf_logreg.json`. It uses a documented stratified
75/25 split (random seed 42) of the small civic data and reports measured
accuracy, macro/weighted F1, per-class results and a confusion matrix. It must
not be described as a production estimate. Hindi sentiment uses its supplied
train/validation/test splits; Hinglish sentiment reserves a deterministic
deduplicated, stratified 20% validation split. The sentiment validation metrics are
available to administrators at `POST /research/evaluate/hindi-sentiment` and
`POST /research/evaluate/hinglish-sentiment`. Neither corpus is civic ground
truth. Hindi NER retains its supplied splits for future experiments.
