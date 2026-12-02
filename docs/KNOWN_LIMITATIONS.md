# Known limitations

- Automated category, sentiment, duration, and concern outputs are advisory.
  The local civic category classifier is keyword based; sentiment and concern
  handling are not validated against representative civic-complaint ground
  truth.
- The supplied civic-category corpus contains only 120 rows across the six
  existing categories. Its provenance/licence is unconfirmed; drainage is
  mapped to Sanitation, while Public Safety and other unmatched subjects are
  left for human review.
- Hindi/Hinglish sentiment models use general-domain data. No labelled civic
  dataset exists for duration or current-concern extraction; those local
  fields rely on phrase rules.
- Hosted analysis is optional, but when `OPENAI_API_KEY` is configured,
  complaint text is sent to OpenAI. `store=false` is requested; provider
  abuse-monitoring retention may still apply. The live hosted path was not
  exercised during this audit.
- Public `POST /nlp/analyse` can incur hosted API cost and currently has no
  application-level rate limit.
- Development defaults for `SECRET_KEY` and `ADMIN_ACCESS_KEY` are present in
  configuration. Set strong environment values before use; they are not
  suitable for deployment.
- Upload handling now checks the declared MIME type against common JPEG, PNG,
  and WebP signatures and limits byte size. It does not fully decode/validate
  image structure or inspect image content.
- Map coordinates are rounded and heatmap singleton buckets suppressed, but
  report descriptions and localities may still contain personal information.
  Review access and retention before deployment.
- A 22-case synthetic multilingual category smoke set is not independent or
  representative; its measured result does not establish general accuracy.
- Dataset licences and original source provenance still need independent
  verification. Original data files were not edited during the audit.

See [UPDATED_KNOWN_LIMITATIONS.md](./UPDATED_KNOWN_LIMITATIONS.md) for audit
details and [NLP_EVALUATION_REPORT.md](./NLP_EVALUATION_REPORT.md) for the
measured evaluation scope.
