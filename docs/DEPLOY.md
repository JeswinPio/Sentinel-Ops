# Deploying to Google Cloud Run

The image is built from the repository's `Dockerfile`. When it starts, it runs `alembic upgrade head` and then serves the API and the `/ui` dashboard on `$PORT`. The `.dockerignore` file is a whitelist, so the signing private keys (`keys/`), `.env` and the lab token are never copied into the image.

Checked locally on 4 Dec 2026:
- The image builds.
- `/health`, `/ui/` and `/api/v1/audit/verify` all answer.
- The migrations run against PostgreSQL.

It has not been deployed to Cloud Run yet. Deploying needs your own Google Cloud account and project.

## What runs where

| Piece | Local demo | Cloud Run |
|---|---|---|
| API and dashboard | `uvicorn` | this image |
| PostgreSQL | Docker or native | Cloud SQL for PostgreSQL, or a free Neon/Supabase database |
| Lab | real Docker lab or simulator | **simulator only** (`LAB_BACKEND=sim`): Cloud Run cannot start containers |
| Qdrant (optional) | `docker compose up -d qdrant` | Qdrant Cloud free tier, with `RETRIEVER=qdrant` |
| Langfuse (optional) | cloud.langfuse.com | same, with `TRACING=langfuse` |

## Steps (run them yourself, signed in with `gcloud auth login`)

```powershell
gcloud config set project <your-project-id>
gcloud services enable run.googleapis.com artifactregistry.googleapis.com cloudbuild.googleapis.com secretmanager.googleapis.com
```

Store the database URL and the model key as secrets, never as plain environment variables. Each command prompts for the value:

```powershell
gcloud secrets create sentinel-db-url --data-file=-
gcloud secrets create sentinel-llm-key --data-file=-
```

Then deploy from the repository root:

```powershell
gcloud run deploy sentinel-ops --source . --region asia-south1 --no-allow-unauthenticated --max-instances 1 --set-env-vars APP_ENV=development,LAB_BACKEND=sim,LLM_PROVIDER=gemini --set-secrets DATABASE_URL=sentinel-db-url:latest,LLM_API_KEY=sentinel-llm-key:latest
```

- **`--no-allow-unauthenticated`:** keep this flag. The dashboard has no login of its own yet, so Google IAM is the only thing stopping strangers from approving fixes. To open the service from your laptop, run `gcloud run services proxy sentinel-ops --region asia-south1`, then browse to http://localhost:8080/ui/.
- **`APP_ENV=development`:** keeps the demo chaos buttons working. Use `APP_ENV=production` for a real deployment, which turns them off.
- **`--max-instances 1`:** pending approvals live in memory, so a second instance would not see them, and a restart loses them. Keep this flag until approvals are stored in PostgreSQL.
