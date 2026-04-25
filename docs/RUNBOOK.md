# Runbook operacional — Facebook Books Finder

> Para uso del administrador (joseetmanuel@gmail.com).
> Ante cualquier duda, revisar primero Cloud Logging con filtro `resource.type="cloud_run_revision"`.

---

## 1. El canary falla repetidamente

**Síntoma:** alerta "FBF — Canary CRITICAL" en Cloud Monitoring, o el log
`severity=CRITICAL jsonPayload.canary=true` aparece dos veces seguidas.

**Causa más probable:** yt-dlp dejó de funcionar con Facebook/Instagram/TikTok
después de un cambio en la plataforma destino.

**Diagnóstico:**

```bash
# Ver los últimos runs del canary
gcloud logging read \
  'resource.type="cloud_run_revision" resource.label.service_name="worker" jsonPayload.event=~"canary"' \
  --limit=20 --format=json | jq '.[].jsonPayload'

# Ver errores recientes del worker
gcloud logging read \
  'resource.type="cloud_run_revision" resource.label.service_name="worker" severity>=ERROR' \
  --limit=50 --freshness=1h
```

**Solución A — forzar rebuild del worker:**

```bash
# Disparar el workflow manualmente con force_deploy=true
gh workflow run rebuild-worker.yml -f force_deploy=true
```

**Solución B — actualizar yt-dlp manualmente:**

```bash
# En el Dockerfile.worker, actualizar la versión de yt-dlp al commit más reciente
# Luego hacer push de un tag para triggear el deploy normal
git tag v1.0.X && git push origin v1.0.X
```

---

## 2. Consultar errores de pipeline (alerts_pending)

Los errores de descarga o análisis se persisten en la tabla `alerts_pending` con
el stack trace completo.

**Desde Cloud SQL (via Cloud SQL Auth Proxy):**

```bash
# Instalar proxy si no está instalado
curl -o cloud-sql-proxy \
  https://storage.googleapis.com/cloud-sql-connectors/cloud-sql-proxy/v2.11.0/cloud-sql-proxy.linux.amd64
chmod +x cloud-sql-proxy

# Conectar
./cloud-sql-proxy TU_PROJECT:us-central1:fbf-dev &
psql "host=127.0.0.1 port=5432 dbname=fbf user=fbf password=TU_PASSWORD"
```

```sql
-- Ver los últimos 20 errores
SELECT
  ap.id,
  ap.source_url,
  ap.error_detail,
  ap.created_at,
  u.email
FROM alerts_pending ap
JOIN users u ON u.id = ap.user_id
ORDER BY ap.created_at DESC
LIMIT 20;

-- Ver tareas fallidas (dead-letter, 3 intentos)
SELECT ft.job_item_id, ft.error, ft.created_at
FROM failed_tasks ft
ORDER BY ft.created_at DESC
LIMIT 20;
```

**Desde Cloud Logging (sin acceso a DB):**

```bash
gcloud logging read \
  'resource.type="cloud_run_revision" jsonPayload.event="process_pipeline_error"' \
  --limit=50 --format=json | jq '.[].jsonPayload | {url: .source_url, error: .detail}'
```

---

## 3. Rotar la imagen del worker manualmente

Útil cuando yt-dlp rompe y se necesita parchear sin esperar el cron de 5 días.

```bash
# 1. Hacer el cambio en backend/Dockerfile.worker
# 2. Build y push manual
cd backend
docker build -f Dockerfile.worker \
  -t us-central1-docker.pkg.dev/TU_PROJECT/fbf-images/worker:manual-$(date +%Y%m%d) .
docker push us-central1-docker.pkg.dev/TU_PROJECT/fbf-images/worker:manual-$(date +%Y%m%d)

# 3. Deploy sin tráfico, smoke test, luego promover
gcloud run deploy worker \
  --image=us-central1-docker.pkg.dev/TU_PROJECT/fbf-images/worker:manual-$(date +%Y%m%d) \
  --region=us-central1 --no-traffic

# 4. Verificar canary manualmente
curl -H "Authorization: Bearer $(gcloud auth print-identity-token)" \
  https://worker-TU_PROJECT-uc.a.run.app/internal/canary -X POST

# 5. Promover
gcloud run services update-traffic worker --to-latest --region=us-central1
```

---

## 4. Agregar o quitar un familiar de la allowlist

**Opción A — desde la interfaz web (recomendado):**

1. Ir a `/admin` en la SPA (requiere `role=admin`)
2. Ingresar el email en "Agregar usuario" y seleccionar rol `user`
3. El cambio se propaga en ≤60s (cache de la API)

**Opción B — desde la DB directamente:**

```sql
-- Agregar
INSERT INTO allowed_users (email, role, added_by_email, is_active)
VALUES ('nuevo@gmail.com', 'user', 'joseetmanuel@gmail.com', true)
ON CONFLICT (email) DO UPDATE
  SET is_active = true, role = EXCLUDED.role, revoked_at = NULL;

-- Revocar
UPDATE allowed_users
SET is_active = false, revoked_at = NOW()
WHERE email = 'usuario@gmail.com';
```

**Opción C — script de seed:**

```bash
cd backend
EMAIL=nuevo@gmail.com ROLE=user python scripts/seed_allowlist.py
```

---

## 5. Rollback de un deploy

Cloud Run guarda todas las revisiones. El rollback es inmediato.

```bash
# Ver revisiones disponibles
gcloud run revisions list --service=api --region=us-central1

# Redirigir 100% del tráfico a una revisión específica
gcloud run services update-traffic api \
  --to-revisions=api-00001-xyz=100 \
  --region=us-central1
```

Para el worker es idéntico sustituyendo `api` por `worker`.

---

## 6. Ver métricas en Cloud Monitoring

URL directa al dashboard:

```
https://console.cloud.google.com/monitoring/dashboards?project=TU_PROJECT
```

Buscar "Facebook Books Finder — Operations".

Métricas clave a revisar ante incidentes:
- **API p95 latency** > 2000ms → revisar Cloud SQL (conexiones agotadas)
- **5xx rate** > 0 → revisar logs de la API con `severity>=ERROR`
- **Worker memory** > 85% → videos muy grandes; considerar aumentar memoria
- **Worker instances** pegado en 40 → rate-limiting o loop de reintentos

---

## 7. Forzar re-procesamiento de una URL fallida

```sql
-- Resetear un job_item fallido para que vuelva a encolarse
UPDATE job_items
SET status = 'pending', attempts = 0, error_message = NULL
WHERE id = 'UUID_DEL_JOB_ITEM';
```

Luego, desde la API (o directamente en Cloud Tasks), encolar el item:

```bash
curl -X POST https://api-TU_PROJECT-uc.a.run.app/process/single \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"url": "URL_ORIGINAL"}'
```

---

## 8. Checklist de deploy a producción

Antes de hacer push de un tag `vX.Y.Z`:

- [ ] Tests verdes: `pytest tests/unit/` 37/37
- [ ] `ng build:prod` sin errores
- [ ] Migración Alembic es backward-compatible (columna nullable o con default)
- [ ] Variables de entorno en Secret Manager actualizadas si cambiaron
- [ ] Canary de dev activo y verde en las últimas 24h
- [ ] Revisión de `terraform plan` para prod sin destrucciones inesperadas
- [ ] Revisión del CHANGELOG para comunicar cambios a la familia

Post-deploy:
- [ ] `GET /healthz` responde 200 en prod
- [ ] Login con Google funciona desde el navegador
- [ ] Procesar una URL de prueba y verificar que aparece en el catálogo
