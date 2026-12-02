# CivicPulse bug-fix report

## Changes made

1. **Hindi electricity text could match the water keyword `जल` inside `बिजली`.**
   Added Devanagari boundaries to the affected water patterns and added focused
   coverage for a Hindi electricity outage.
2. **Hinglish aliases and drainage wording were under-covered.** Added common
   Hindi/Roman-Hindi category aliases; clear drainage terms now map to the
   existing Sanitation category. Ambiguous ties fall back to human review.
3. **Current-concern extraction could treat historical/resolved text as
   current.** Evaluation is now sentence-scoped and distinguishes recognized
   resolution from explicit recurrence; targeted evidence is returned for
   supported patterns.
4. **Map popup fields were inserted into Leaflet HTML.** Replaced string-built
   popup markup with DOM nodes and text nodes. A browser smoke check confirmed
   HTML-like report values display as literal text and create no injected
   image element.
5. **Image uploads trusted declared MIME type alone.** JPEG, PNG, and WebP
   uploads now also need a matching common file signature, while retaining the
   existing size limit.
6. **CSV export could pass spreadsheet formulas through unchanged.** Cells
   beginning with formula-trigger characters after whitespace/BOM are now
   prefixed with a text marker; regression coverage checks the exported value.
7. **The browser document had no title or basic metadata.** Added a page title,
   language, charset, and viewport metadata.
8. **API integration coverage was missing.** Added isolated FastAPI tests for
   representative auth, role/ownership, complaint, upload, admin, research,
   and export flows.

## Verification

- Full backend suite: **35 passed** (25 deprecation warnings from the
  installed scikit-learn/SciPy, SQLAlchemy, and Starlette/AnyIO stack).
- NLP regression and evaluation-safeguard tests: **27 passed**.
- Frontend production build: **passed**.
- Python compile check and `git diff --check`: **passed**.
- Multilingual category smoke set: **22/22**; see
  [NLP_EVALUATION_REPORT.md](./NLP_EVALUATION_REPORT.md) for limitations.

## Not changed

The six-category taxonomy was preserved; drainage maps to Sanitation, and
unmatched Public Safety/Other complaints remain for human review. Original
datasets were not modified. Credential defaults, public hosted-analysis cost
controls, and the remaining production-security limitations are documented in
[UPDATED_KNOWN_LIMITATIONS.md](./UPDATED_KNOWN_LIMITATIONS.md).
