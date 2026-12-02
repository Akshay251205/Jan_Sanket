# CivicPulse

Multilingual Civic Complaint Intelligence & NLP Research Platform — a
local-first university project for English, Hindi and Hinglish.

## Current state

The supplied datasets were inspected rather than assumed; the audit is in
[docs/DATASET_AUDIT.md](docs/DATASET_AUDIT.md). The runnable MVP includes a
React research interface, FastAPI/SQLite citizen-and-admin workflow, protected
status history, safe dataset inventory, local multilingual preprocessing,
trainable small NumPy CBOW/Skip-gram embeddings, attention visualisation,
extractive summarisation and a reproducible civic TF-IDF baseline evaluator.

## Run locally

Create an isolated Python environment, install `requirements.txt`, copy
`.env.example` to `.env`, set a strong `SECRET_KEY` and `ADMIN_ACCESS_KEY`,
and add your `OPENAI_API_KEY` for hosted multilingual analysis. Then run the API:

```powershell
uvicorn backend.app.main:app --reload
```

Open `http://127.0.0.1:8000/docs` for the API interface. Run the available
tests with:

```powershell
python -m pytest backend/tests -q
```

In a second terminal, start the interface:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173`. Register an account; no default administrator is
created. For an intentional local demo administrator, set
`DEMO_ADMIN_EMAIL` and `DEMO_ADMIN_PASSWORD`, then run
`python scripts/create_demo_admin.py`.

## Deploy on Render

The root `render.yaml` deploys the React frontend and FastAPI API together as
one Docker web service. It stores the SQLite database and uploaded complaint
photos on a 1 GB persistent disk, so this configuration requires a paid Render
instance; Render's free web services do not support persistent disks.

1. Push the repository to GitHub.
2. In Render, choose **New → Blueprint**, connect the repository, and apply the
   `render.yaml` configuration.
3. Set `OPENAI_API_KEY` in the service environment if hosted multilingual
   analysis is wanted. It is optional; local analysis remains available without
   it. Render generates `SECRET_KEY` and `ADMIN_ACCESS_KEY` for the deployment.
4. Open the service URL and check `/api/health`.

The generated administrator access key is available in the Render service's
environment settings and is needed for administrator login. Keep it private.
The local demo administrator settings are not used in this deployment.

The complaint analysis uses OpenAI hosted inference for multilingual sentiment,
reported duration, current concern, and evidence quotes when configured.
`OPENAI_MODEL` defaults to `gpt-6-luna`. This calls a pretrained model; it does
not fine-tune or train OpenAI weights. Without a configured key or if the API
fails, the response explicitly identifies its local fallback: Hindi and
Hinglish TF-IDF + Logistic Regression sentiment models, plus local phrase rules
for duration and current concern. English sentiment remains a lexical baseline.
The Hindi model uses its supplied training split. The Hinglish model uses a
deduplicated, stratified 80/20 validation split (seed 42) of the supplied
general-domain corpus; neither model is validated on civic-complaint ground
truth.
Hosted analysis sends complaint text to OpenAI; `store=false` is requested,
but abuse-monitoring retention may still apply. Avoid submitting sensitive
personal information.

Access tokens expire after 8 hours by default (`ACCESS_TOKEN_MINUTES` can
configure the lifetime). If the API rejects a token, the app clears the stale
session and returns to sign-in with a session-expired notice.

`requirements.txt` is the lightweight, working core. The optional
`requirements-ml-optional.txt` is reserved for future CPU neural experiments;
the current runnable demonstration deliberately does not require a large model
download.

## Dataset safeguards

- `datasets/raw/source_originals/` is immutable.
- Hindi sentiment and NER retain their supplied splits.
- Hinglish sentiment reserves a deterministic holdout after exact-text
  deduplication; its source file is not modified.
- NER JSON and CoNLL are alternatives, not additional data.
- Translation data has development and test pairs only; neither is silently
  treated as a training set.
- Civic transcript provenance, licences and synthetic status are unconfirmed.

See [docs/IMPLEMENTATION_CHECKLIST.md](docs/IMPLEMENTATION_CHECKLIST.md) and
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the phased plan. Also consult
[docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) before presenting the
research outputs as results.

The latest audit deliverables are the
[comprehensive test report](docs/COMPREHENSIVE_TEST_REPORT.md),
[NLP evaluation report](docs/NLP_EVALUATION_REPORT.md),
[bug-fix report](docs/BUG_FIX_REPORT.md), and
[updated limitations report](docs/UPDATED_KNOWN_LIMITATIONS.md). The detailed
NLP follow-up reports cover the
[improvements](docs/NLP_IMPROVEMENT_REPORT.md),
[model comparison](docs/NLP_MODEL_COMPARISON.md),
[error analysis](docs/NLP_ERROR_ANALYSIS.md), and
[dataset audit](docs/NLP_DATASET_AUDIT.md).
