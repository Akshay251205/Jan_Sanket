# CivicPulse comprehensive test report

## Scope

This audit exercised the backend unit/API tests, Python compilation, frontend
production build, a small multilingual category smoke set, and a browser map
popup check. Tests used local code and an isolated in-memory SQLite database.
Hosted OpenAI inference and the pre-existing API listener were not called.

## Measured results

| Check | Result | Notes |
| --- | --- | --- |
| `python -m pytest backend\tests -q` | **35 passed** | 25 warnings: 20 scikit-learn/SciPy solver-option deprecations, four SQLAlchemy `Query.get()` deprecations, and one Starlette/AnyIO deprecation. |
| NLP regression and evaluation-safeguard tests | **27 passed** | `test_core.py` plus the two model-evaluation safeguard modules. |
| `python -m compileall -q backend` | **Passed** | No syntax errors reported. |
| `npm run build` in `frontend\` | **Passed** | Vite 8.3.5 generated the production bundle. |
| `git diff --check` | **Passed** | Git printed line-ending conversion notices for edited files; no whitespace errors. |
| 22-case synthetic category smoke set | **22/22 matched** | 7 English, 7 Hindi, 8 Hinglish cases. It is an author-created smoke set, not an independent benchmark. |
| Browser popup smoke check | **Passed** | With mocked map data containing HTML-like strings, content rendered literally; no injected image element was created. |
| Page title check | **Passed** | Browser reported `CivicPulse` after the document metadata fix. |

The browser check used the local Vite UI and mocked API responses; it did not
authenticate against or alter the database of the API listener already present
on port 8000. External OpenStreetMap tile requests were aborted during map
navigation, so tile availability was not evaluated.

## API coverage

The new API tests use an isolated in-memory SQLite database. They cover
registration/login validation, public NLP routes, citizen/admin access
boundaries, complaint creation/status updates/responses, attachment
ownership/content/deletion, research endpoints, and CSV export. Upload
signature rejection and formula-safe CSV output are included.

## Warnings and follow-up

- Replace the SQLAlchemy legacy `Query.get()` calls with `Session.get()` or
  filtered queries when convenient; the current behavior passes but emits
  deprecation warnings.
- The Starlette/AnyIO warning originates in the installed dependency stack.
- These checks establish local behavior only. They do not prove deployment
  security, hosted-provider correctness, real-image decoding safety, or
  production NLP accuracy.

## Reproduction

Run from the repository root:

```powershell
.\venv\Scripts\python.exe -m pytest backend\tests -q
.\venv\Scripts\python.exe -m compileall -q backend
git --no-pager diff --check
```

Run the frontend build from `frontend\`:

```powershell
npm run build
```
