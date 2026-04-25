"""FastAPI app del worker — solo accesible internamente (ingress=internal)."""
from __future__ import annotations

import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone

import structlog
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.infrastructure.db.database import get_session
from app.infrastructure.db.models import CanaryRunModel, JobItemModel, JobModel, UserModel
from app.infrastructure.gcs import GCSStorageClient
from app.infrastructure.gemini import GeminiClient
from worker.handlers.process import ProcessRequest, handle_process

log = get_logger(__name__)


class ProcessBody(BaseModel):
    job_item_id: str


async def _verify_oidc(authorization: str | None) -> None:
    settings = get_settings()
    if settings.environment == "dev":
        return
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing OIDC token")
    token = authorization.removeprefix("Bearer ")
    try:
        from google.auth.transport import requests as google_requests
        from google.oauth2 import id_token
        claims = id_token.verify_oauth2_token(
            token, google_requests.Request(), audience=settings.worker_url
        )
        if claims.get("email") != settings.tasks_sa_email:
            raise HTTPException(status_code=403, detail=f"SA no autorizado: {claims.get('email')}")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"OIDC inválido: {e}") from e


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_logging(settings.environment)
    log.info("worker_startup", environment=settings.environment)
    yield
    log.info("worker_shutdown")


app = FastAPI(title="FBF Worker", docs_url=None, redoc_url=None, lifespan=lifespan)


@app.get("/healthz")
async def healthz():
    return {"status": "ok"}


@app.post("/internal/process")
async def internal_process(
    body: ProcessBody,
    authorization: str | None = Header(default=None),
):
    await _verify_oidc(authorization)
    try:
        job_item_id = uuid.UUID(body.job_item_id)
    except ValueError:
        raise HTTPException(status_code=422, detail="job_item_id inválido")

    trace_id = str(uuid.uuid4())
    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(trace_id=trace_id)

    session_gen = get_session()
    session: AsyncSession = await session_gen.__anext__()
    try:
        result = await handle_process(
            req=ProcessRequest(job_item_id=job_item_id),
            session=session,
            storage=GCSStorageClient(),
            gemini=GeminiClient(),
        )
    finally:
        try:
            await session_gen.aclose()
        except Exception:
            pass

    return {"trace_id": trace_id, **result}


@app.post("/internal/canary")
async def internal_canary(authorization: str | None = Header(default=None)):
    await _verify_oidc(authorization)
    settings = get_settings()
    started_at = datetime.now(timezone.utc)
    canary_id = uuid.uuid4()

    session_gen = get_session()
    session: AsyncSession = await session_gen.__anext__()
    run_status, run_error = "failed", None

    try:
        async with session.begin():
            r = await session.execute(
                select(UserModel).where(UserModel.email == "canary@system.internal")
            )
            canary_user = r.scalar_one_or_none()
            if not canary_user:
                canary_user = UserModel(
                    email="canary@system.internal",
                    display_name="Canary Bot", role="user",
                )
                session.add(canary_user)
                await session.flush()
                await session.refresh(canary_user)

            canary_job = JobModel(user_id=canary_user.id, type="single", total_items=1)
            session.add(canary_job)
            await session.flush()
            await session.refresh(canary_job)

            canary_item = JobItemModel(
                job_id=canary_job.id, user_id=canary_user.id,
                source_url=settings.canary_url,
            )
            session.add(canary_item)
            await session.flush()
            await session.refresh(canary_item)

        result = await handle_process(
            req=ProcessRequest(job_item_id=canary_item.id),
            session=session,
            storage=GCSStorageClient(),
            gemini=GeminiClient(),
        )
        run_status = "ok" if result["status"] == "ok" else "failed"
        run_error = result.get("error")
    except Exception as e:
        run_error = f"{type(e).__name__}: {e}"
        log.exception("canary_unexpected_error")
    finally:
        try:
            await session_gen.aclose()
        except Exception:
            pass

    # Persistir resultado + chequear 2 fallos consecutivos
    session_gen2 = get_session()
    session2: AsyncSession = await session_gen2.__anext__()
    try:
        async with session2.begin():
            session2.add(CanaryRunModel(
                id=canary_id, status=run_status, error=run_error,
                started_at=started_at, ended_at=datetime.now(timezone.utc),
            ))
            if run_status == "failed":
                r = await session2.execute(
                    text("SELECT status FROM canary_runs ORDER BY started_at DESC LIMIT 2")
                )
                last_two = [row[0] for row in r.fetchall()]
                if len(last_two) >= 2 and all(s == "failed" for s in last_two):
                    log.critical("canary_consecutive_failures", canary="true",
                                 message="2 fallos consecutivos — revisar worker")
    finally:
        try:
            await session_gen2.aclose()
        except Exception:
            pass

    log.info("canary_run_recorded", status=run_status, canary_id=str(canary_id))
    return {"status": run_status, "canary_id": str(canary_id)}
