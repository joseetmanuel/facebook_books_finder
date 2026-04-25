# GitHub Secrets requeridos

Configurar en: Settings > Secrets and variables > Actions

## Secretos de GCP (todos los workflows)

| Secret | Descripción |
|--------|-------------|
| `GCP_PROJECT_ID` | ID del proyecto GCP (ej: `fbf-prod-123456`) |
| `WIF_PROVIDER` | Workload Identity Federation provider resource name |
| `SA_DEPLOY_EMAIL` | Email de la service account `sa-deploy` |
| `SA_API_EMAIL` | Email de la service account `sa-api` |
| `SA_WORKER_EMAIL` | Email de la service account `sa-worker` |
| `CLOUD_SQL_CONN` | Connection name de Cloud SQL (ej: `project:region:instance`) |
| `DB_PASSWORD` | Password de la DB PostgreSQL |

## Secretos de infraestructura

| Secret | Descripción |
|--------|-------------|
| `GCS_MEDIA_BUCKET` | Nombre del bucket GCS para videos (ej: `fbf-media-prod`) |
| `GCS_SPA_BUCKET` | Nombre del bucket GCS para la SPA (ej: `fbf-spa-prod`) |
| `WORKER_URL` | URL del Cloud Run worker |

## Secretos de Firebase

| Secret | Descripción |
|--------|-------------|
| `FIREBASE_API_KEY` | API Key del proyecto Firebase |
| `FIREBASE_APP_ID` | App ID de Firebase |
| `FIREBASE_MESSAGING_SENDER_ID` | Messaging Sender ID de Firebase |

## Secretos de deploy frontend

| Secret | Descripción |
|--------|-------------|
| `API_URL_PROD` | URL de la API en producción (ej: `https://api-xxx-uc.a.run.app`) |

## Cómo configurar Workload Identity Federation

```bash
# 1. Crear pool
gcloud iam workload-identity-pools create "github-pool" \
  --project=TU_PROJECT \
  --location="global" \
  --display-name="GitHub Actions Pool"

# 2. Crear provider
gcloud iam workload-identity-pools providers create-oidc "github-provider" \
  --project=TU_PROJECT \
  --location="global" \
  --workload-identity-pool="github-pool" \
  --display-name="GitHub provider" \
  --attribute-mapping="google.subject=assertion.sub,attribute.repository=assertion.repository" \
  --issuer-uri="https://token.actions.githubusercontent.com"

# 3. Dar acceso al SA de deploy
gcloud iam service-accounts add-iam-policy-binding sa-deploy@TU_PROJECT.iam.gserviceaccount.com \
  --project=TU_PROJECT \
  --role="roles/iam.workloadIdentityUser" \
  --member="principalSet://iam.googleapis.com/projects/TU_PROJECT_NUMBER/locations/global/workloadIdentityPools/github-pool/attribute.repository/TU_USUARIO/facebook_books_finder"

# 4. El WIF_PROVIDER secret es:
# projects/TU_PROJECT_NUMBER/locations/global/workloadIdentityPools/github-pool/providers/github-provider
```
