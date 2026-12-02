# API documentation

Interactive OpenAPI documentation is available at `/docs` while the API is
running. Unless noted otherwise, protected routes require
`Authorization: Bearer <access_token>`.

| Endpoint | Purpose | Access |
| --- | --- | --- |
| `GET /`, `GET /health`, `GET /api/health` | Service and readiness checks | Public |
| `POST /auth/register`, `POST /auth/login`, `POST /auth/admin-login` | Register or obtain citizen/admin access tokens | Public; admin login requires the configured access key |
| `POST /nlp/analyse`, `POST /nlp/preprocess`, `POST /nlp/language-identify` | Complaint analysis, preprocessing, and language identification | Public |
| `GET /models/status` | Report optional local model availability | Public |
| `POST /translation`, `POST /summaries` | Translation adapter and factual summary | Public |
| `POST /complaints`, `GET /complaints/me`, `GET /dashboard` | Submit a report, view own reports, and view role-scoped dashboard | Authenticated user |
| `POST /complaints/{id}/attachments`, `GET /complaints/{id}/attachments` | Upload/list complaint images | Complaint owner or admin |
| `GET /attachments/{id}/content`, `DELETE /attachments/{id}` | Read/remove an attachment | Complaint owner or admin; deletion is limited to uploader or admin |
| `GET /admin/complaints`, `PATCH /admin/complaints/{id}` | Review/filter active queue and update a report | Admin |
| `POST /admin/complaints/{id}/response` | Send a citizen response | Admin |
| `GET /admin/geography/complaints`, `GET /admin/geography/heatmap` | Read privacy-rounded map and aggregate heatmap | Admin |
| `GET /admin/analytics`, `GET /admin/exports/complaints.csv`, `GET /admin/assistant` | View report aggregates, export CSV, and query deterministic summaries | Admin |
| `POST /similarity/search`, `GET /datasets` | Search for similar reports and inspect dataset inventory | Admin |
| `POST /research/embeddings`, `POST /research/attention`, `POST /research/summarise` | Run local research demonstrations | Admin |
| `POST /research/evaluate/civic-baseline`, `POST /research/evaluate/hindi-sentiment`, `POST /research/evaluate/hinglish-sentiment`, `GET /research/quality-dashboard` | Run or inspect offline evaluations | Admin |

`POST /nlp/analyse` is currently public and can invoke hosted OpenAI inference
when configured. It has no application-level rate limit or authentication
requirement; add cost controls before public deployment. Hosted analysis sends
the submitted text to OpenAI and the application reports this in its response.
Use `/docs` for current request/response schemas and validation constraints.
