# Updated known limitations and deployment risks

This report distinguishes directly observed risks from properties that were
not tested. CivicPulse remains an academic MVP; automated outputs must not
make official service decisions without human review.

## NLP and data

- The category classifier is keyword matching, not a trained or calibrated
  production classifier. The supplied category corpus has 120 rows across the
  six current labels; provenance and licence need independent verification.
- The 22/22 category smoke result is from a small synthetic author-created set.
  It is not representative and does not establish operational performance.
- Hindi/Hinglish sentiment uses general-domain data and has no demonstrated
  civic-domain validity. English fallback sentiment is lexical.
- Duration and current-concern extraction rely on phrase rules. The supplied
  project data does not provide suitable labels for training or held-out
  evaluation of those fields.
- Hosted OpenAI inference was not live-tested. When configured, it sends
  complaint text to the provider; `store=false` does not itself guarantee that
  provider abuse-monitoring retention is disabled.

## Security and operations

- Runtime configuration checks found the admin access key matched the
  repository's weak development default, and the active signing secret was
  shorter than 32 characters. Rotate both through local environment
  configuration before any shared or public use. Secret values were not
  included in the audit output.
- Public `POST /nlp/analyse` can trigger hosted inference and has no
  application-level rate limit. Add authentication, rate limiting, quotas, or
  another cost control before exposing it publicly.
- Uploads verify the declared media type against JPEG/PNG/WebP signatures and
  enforce a byte limit, but do not fully decode or scan image content.
- Map popup output now renders untrusted values as text. The map still depends
  on externally hosted Leaflet assets and OpenStreetMap tiles; this audit did
  not verify their availability or privacy implications.
- Coordinates are rounded for map output and heatmap singleton buckets are
  suppressed. Complaint descriptions/localities may nevertheless contain
  personal data; access, retention, backups, and deletion policy need
  deployment review.
- The application has development-oriented configuration defaults and has not
  received a production deployment/security assessment.

## Verification boundaries

- Tests ran locally against an isolated in-memory SQLite database. The API
  already listening on port 8000 was not used or modified.
- No live OpenAI request, production database, load test, penetration test,
  full image decoder, or independent human-labelled NLP benchmark was used.
- The full backend suite passes 35 tests and reports 25 deprecation warnings
  (20 from scikit-learn/SciPy solver options, four SQLAlchemy `Query.get()`,
  and one Starlette/AnyIO warning). See
  [COMPREHENSIVE_TEST_REPORT.md](./COMPREHENSIVE_TEST_REPORT.md).

## Recommended next steps

1. Replace the weak signing and administrator keys with long random values;
   never reuse example credentials.
2. Put access/rate/cost controls in front of hosted analysis and disclose
   third-party data handling at submission time.
3. Define image decode/size/dimension policy and test malformed image inputs.
4. Build a licensed, human-labelled, multilingual civic evaluation set and
   report held-out per-language metrics.
5. Review privacy, data retention, backups, and deployment configuration
   before handling real citizen reports.
