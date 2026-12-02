# NLP modules

The complaint workflow uses Unicode-aware local tokenisation and language
identification, a transparent six-category keyword baseline, and evidence
phrase rules for duration and current unresolved concerns. Hindi/Hinglish
fallback sentiment uses cached TF-IDF + Logistic Regression models trained on
the supplied general-domain data; English fallback sentiment is lexical.
Optional hosted analysis can estimate multilingual sentiment and extract
evidence when configured. It is pretrained inference, not project fine-tuning,
and sends complaint text to the provider.

Unit I also exposes local preprocessing and TF-IDF. Unit II is a transparent
NumPy implementation of negative-sampling CBOW/Skip-gram over the supplied
small civic corpus; it is a demonstration, not a semantic production
embedding. Unit IV/V provide deterministic scaled dot-product attention.
Unit VI has a local extractive frequency summariser. Outputs name their
method and limitations; no component is validated for autonomous civic
decisions.

The local complaint matcher retains the original input and creates a separate
NFKC/case-folded view for a small explicit set of Hindi/Hinglish spelling
aliases. Category matching still uses the six existing labels and abstains on
ties or no matches. Duration and current-concern extraction use deterministic
phrase rules with source evidence; selected relative-date/frequency phrases
and historical, future, resolved, and recurring concern handling are covered
by regressions.

`scripts/evaluate_civic_models.py` records grouped five-fold category
comparisons; `scripts/evaluate_sentiment_models.py` compares fixed sentiment
baselines on validation data only. Results are in
[`experiments/results/civic_model_comparison.json`](../experiments/results/civic_model_comparison.json)
and
[`experiments/results/sentiment_model_comparison.json`](../experiments/results/sentiment_model_comparison.json).
These comparisons are exploratory, do not modify source datasets, and do not
select or deploy a model.

The CPU PyTorch dependency is available for later Unit III RNN/LSTM/GRU and
Unit V NER experiments. No performance claim is made before a saved run.
