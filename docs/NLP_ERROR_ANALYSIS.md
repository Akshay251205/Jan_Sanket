# NLP error analysis

## Civic categories

### Runtime keyword rules

On the 120 supplied records, the fixed rules abstained on **67** and made
**one** incorrect non-abstaining prediction. Overall accuracy was 0.4333,
coverage 0.4417, and selective accuracy 0.9811. The distinction matters:
high accuracy among the small subset classified does not mean high
full-coverage performance. Abstentions are mostly an expected consequence of
conservative keyword matching and limited category vocabulary.

The single incorrect rule prediction was a Hindi Healthcare example
classified as Sanitation. This points to overlapping/ambiguous lexical
signals; the available corpus is too small to infer a general cause or safely
add a broader rule.

### TF-IDF category models

Standalone models covered every example but achieved only 0.2667–0.3667
accuracy. In the character-TF-IDF Logistic Regression confusion matrix,
frequent error pairs included Roads/Transport → Electricity (6), Healthcare
→ Ration/Aadhaar (6), and Sanitation → Roads/Transport (5). Combined
LinearSVC showed similar Roads/Transport/Electricity and
Healthcare/Ration-Aadhaar confusion. These patterns are consistent with
insufficiently distinctive lexical evidence in a very small corpus, but that
interpretation is a hypothesis, not a proven causal diagnosis.

English and Hindi scores remained weak and close for the leading models:
character LR scored 0.3333 accuracy / 0.3222 macro F1 in English and 0.4000 /
0.3844 in Hindi; combined SVM scored 0.3333 / 0.3113 and 0.4000 / 0.3789,
respectively. The source-ordinal split is only a grouping proxy, and the set
is not an independent benchmark.

## Sentiment

The lexical baseline is particularly weak on minority sentiment classes:
Hindi lexical positive-class F1 is 0.0000; Hinglish lexical negative and
positive F1 are 0.0625 and 0.0882. TF-IDF models improve the measured
validation scores, but errors remain.

The best fixed Hindi validation candidate, character TF-IDF + Logistic
Regression, has confusion matrix below (rows: expected; columns: predicted;
label order Negative, Neutral, Positive):

```text
[[44, 28,  5],
 [13,170, 40],
 [ 8, 49,166]]
```

Neutral/Positive swaps are common (40 Neutral→Positive, 49 Positive→Neutral).
The best Hinglish validation candidate, combined TF-IDF + LinearSVC, has:

```text
[[81, 16, 11],
 [13,207, 20],
 [ 9, 35,151]]
```

Neutral→Positive and Positive→Neutral account for 20 and 35 errors. Manual
inspection of a small set of errors found Hindi editorial/review-style
sentences with subtle evaluative wording and Hinglish Romanized technical or
literary passages. These examples are not representative citizen complaints;
domain mismatch and ambiguous polarity are plausible contributors, not
confirmed root causes.

The Hindi sentiment result uses a supplied validation set with known
cross-split normalized duplicates; training instances that overlapped
validation were excluded, but validation was not altered. Hinglish validation
was created with the project’s fixed deduplicated stratified split. Scores
are exploratory general-domain metrics, not civic sentiment performance.

## Extraction and confidence

The duration/current-concern regexes have focused regression tests for
evidence spans, relative duration/frequency, and selected future, historical,
resolved, and recurring statements. There are no human-labelled duration or
current-concern evaluation labels, so precision/recall and error rates cannot
be calculated. The rules remain incomplete for multiple simultaneous
concerns, long-distance relations, coreference, negation scope, and mixed
temporal statements.

The category confidence value is a keyword-hit ratio, not a calibrated
probability. It must not be interpreted as model certainty or used as a
standalone service decision.

## Recommended next step

Review examples with qualified Hindi/Hinglish annotators, confirm data
provenance and labels, then create an independent, consented civic test set.
Prioritize per-language confusion analysis and exact evidence-span metrics;
keep uncertain cases routed for human review rather than increasing
full-coverage predictions from unverified rules.
