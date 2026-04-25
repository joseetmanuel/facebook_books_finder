# Facebook Books Finder

Plataforma web que descarga videos de Facebook/TikTok, transcribe el audio, analiza el contenido con Gemini 2.5 Flash y extrae automáticamente los libros mencionados. Genera un catálogo navegable con todos los videos y libros encontrados.

## Stack

| Capa | Tecnología |
|---|---|
| Frontend | Angular 17 + Firebase Auth |
| Backend API | FastAPI + SQLAlchemy async + asyncpg |
| Worker | FastAPI + yt-dlp + ffmpeg |
| Base de datos | Cloud SQL PostgreSQL 16 |
| Storage | Google Cloud Storage |
| IA | Gemini 2.5 Flash |
| Tareas async | Cloud Tasks |
| Deploy | Cloud Run v2 + Terraform + Cloud Build |

## Estructura del proyecto

```
.
├── backend/                   # API y worker (Python 3.11)
│   ├── app/
│   │   ├── api/routers/       # Endpoints FastAPI
│   │   ├── application/       # Use cases y DTOs
│   │   ├── core/              # Config, excepciones, logging
│   │   ├── domain/            # Entidades y repositorios (interfaces)
│   │   └── infrastructure/    # DB, auth Firebase, GCS, Cloud Tasks
│   ├── worker/                # Handler de Cloud Tasks (yt-dlp + Gemini)
│   ├── scripts/               # seed_allowlist.py
│   ├── tests/
│   ├── Dockerfile.api
│   ├── Dockerfile.worker
│   ├── requirements.txt
│   └── requirements.worker.txt
├── frontend/                  # Angular 17 SPA
│   └── src/app/
│       ├── auth/              # Login con Google
│       ├── catalog/           # Grilla de videos y libros
│       ├── process/           # Upload de URLs
│       └── admin/             # Gestión de allowlist
├── infra/                     # Terraform
│   ├── envs/dev/              # Entorno de desarrollo (único)
│   └── modules/               # cloud_run, cloud_sql, iam, storage…
├── docs/
│   └── RUNBOOK.md
└── .github/workflows/         # CI/CD
```

## Desarrollo local

### Requisitos

- Python 3.11
- Node 18+
- PostgreSQL 16 corriendo localmente (o Cloud SQL con proxy)

### Backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# Variables de entorno mínimas
$env:ENVIRONMENT        = "dev"
$env:DATABASE_URL       = "postgresql+asyncpg://user:pass@localhost/fbf"
$env:FIREBASE_PROJECT_ID = "tu-firebase-project"
$env:GCS_BUCKET         = "fbf-videos-dev"
$env:GEMINI_API_KEY     = "tu-key"
$env:CLOUD_TASKS_QUEUE  = ""

# Correr migraciones
alembic upgrade head

# Levantar API
uvicorn app.main:app --reload --port 8080
```

La documentación interactiva queda disponible en `http://localhost:8080/docs`.

### Frontend

```powershell
cd frontend
npm install
ng serve
```

La app queda en `http://localhost:4200`. Requiere configurar `src/environments/environment.ts` con la URL del backend y el proyecto Firebase.

## Deploy en GCP

El proyecto se despliega en el proyecto `personales-460303` (us-central1).

### Primer deploy

```powershell
# Desde la raíz del repo, autenticado con gcloud
gcloud auth login
.\deploy\setup.ps1
```

El script hace todo: APIs de GCP, Terraform, Cloud Build, Cloud Run, migraciones y seed del admin.

### Redesplegar solo el backend

```powershell
$PROJECT = "personales-460303"
$REGION  = "us-central1"
$IMAGE   = "$REGION-docker.pkg.dev/$PROJECT/fbf-images/api:latest"

gcloud builds submit backend/ `
    --config=<(echo "steps:`n- name: 'gcr.io/cloud-builders/docker'`n  args: ['build','--network=cloudbuild','-t','$IMAGE','-f','Dockerfile.api','.']`nimages: ['$IMAGE']") `
    --region=$REGION --project=$PROJECT

gcloud run services update api --image=$IMAGE --region=$REGION --project=$PROJECT
```

### CI/CD

Los workflows de GitHub Actions se activan automáticamente al hacer push a `main`:

- `ci-backend.yml` — lint (ruff) + tests unitarios en Python 3.11
- `deploy-backend.yml` — Cloud Build + redeploy Cloud Run API y Worker
- `deploy-frontend.yml` — build Angular + sync a GCS bucket

Requiere configurar los secrets de GitHub Actions (se hace automáticamente con `setup.ps1`).

## Endpoints principales

| Método | Path | Descripción |
|---|---|---|
| GET | `/health` | Health check |
| GET | `/auth/me` | Perfil del usuario autenticado |
| GET | `/videos` | Listar videos (paginado, filtrable) |
| GET | `/books` | Listar libros encontrados |
| GET | `/categories` | Listar categorías |
| POST | `/process/single` | Procesar una URL |
| POST | `/process/batch` | Procesar un archivo TXT con URLs |
| GET | `/jobs/{id}` | Estado de un job de procesamiento |
| GET | `/admin/allowlist` | Gestión de usuarios permitidos (admin) |

Todos los endpoints (salvo `/health`) requieren token Bearer de Firebase en el header `Authorization`.

## Autenticación

La app usa Firebase Authentication con Google Sign-In. Solo los emails en la tabla `allowed_users` pueden acceder. Para agregar un admin:

```powershell
# Agregar admin via Cloud Run Job
gcloud run jobs create seed-admin `
    --image=REGION-docker.pkg.dev/PROJECT/fbf-images/api:latest `
    --set-cloudsql-instances=PROJECT:REGION:INSTANCE `
    --set-env-vars="DATABASE_URL=..." `
    --command="python" --args="-m,scripts.seed_allowlist,email@example.com,--role,admin" `
    --region=us-central1 --project=PROJECT
gcloud run jobs execute seed-admin --region=us-central1 --project=PROJECT --wait
```

## Variables de entorno (Cloud Run)

| Variable | Origen | Descripción |
|---|---|---|
| `ENVIRONMENT` | env_var | `dev` o `prod` |
| `DATABASE_URL` | Secret Manager | URL asyncpg con socket Unix de Cloud SQL |
| `GEMINI_API_KEY` | Secret Manager | API key de Google AI Studio |
| `GCS_BUCKET` | env_var | Nombre del bucket de videos |
| `GCP_PROJECT_ID` | env_var | ID del proyecto GCP |
| `GCP_REGION` | env_var | Región (us-central1) |
| `FIREBASE_PROJECT_ID` | env_var | ID del proyecto Firebase |
| `WORKER_URL` | env_var | URL interna del servicio worker |
