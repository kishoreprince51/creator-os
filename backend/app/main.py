import uuid
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings, startup_errors
from app.database import engine, Base, SessionLocal
from app.models import *  # noqa
from app.services.bootstrap import bootstrap
import app.services.executors  # noqa: F401 register task executors
from app.services.integration_registry import register_defaults
from app.routers import auth, dashboard, projects, agents, tasks, approvals, notifications, audit, integrations, budget, settings as settings_router, manager, research, media, media_discovery, media_quality, creator, editor, compliance, safety, model_intelligence, script_intelligence, production, assembly, provenance, moderation, release, publishing, analytics, exports, workflows, video_ai, video_production, automation, video_engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    # validate configuration
    if startup_errors:
        import logging
        logging.warning("Configuration warnings: %s", startup_errors)
    # run database migrations (locked, idempotent)
    try:
        from app.services.migrations import run_migrations
        ok, msg = run_migrations()
        if not ok:
            import logging
            logging.error("Database migration failed: %s", msg)
    except Exception as e:
        import logging
        logging.exception("Migration runner error: %s", e)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        bootstrap(db)
        register_defaults()
        # Mark workflows left RUNNING by a previous process as interrupted so the Boss can resume them.
        try:
            from app.services.workflow import recover_interrupted_workflows
            recover_interrupted_workflows(db)
        except Exception:
            pass
        try:
            from app.services.autonomous_pipeline import recover_interrupted_cycles
            recover_interrupted_cycles(db)
        except Exception:
            pass
        try:
            from app.services.video_jobs import recover_interrupted_video_jobs
            recover_interrupted_video_jobs(db)
        except Exception:
            pass
    finally:
        db.close()

    # Optional durable automation scheduler loop. Off by default so tests and
    # single-shot deployments do not start background work unexpectedly.
    import os as _os, threading as _threading, time as _time
    stop_event = _threading.Event()
    if _os.getenv("AUTOMATION_SCHEDULER_ENABLED", "false").lower() in ("1", "true", "yes"):
        def _loop():
            from app.services.autonomous_pipeline import tick_scheduler
            interval = max(15, int(_os.getenv("AUTOMATION_TICK_SECONDS", "60")))
            while not stop_event.is_set():
                s = SessionLocal()
                try:
                    tick_scheduler(s)
                except Exception:
                    pass
                finally:
                    s.close()
                stop_event.wait(interval)
        _threading.Thread(target=_loop, daemon=True, name="automation-scheduler").start()
    yield
    stop_event.set()


app = FastAPI(title=settings.APP_NAME, version="1.0.0", lifespan=lifespan)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-Workspace-Id", "X-Requested-With"],
)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    rid = str(uuid.uuid4())
    request.state.request_id = rid
    response = await call_next(request)
    response.headers["X-Request-ID"] = rid
    return response


# Include routers
API = settings.API_V1_PREFIX
app.include_router(auth.router, prefix=API)
app.include_router(dashboard.router, prefix=API)
app.include_router(projects.router, prefix=API)
app.include_router(agents.router, prefix=API)
app.include_router(tasks.router, prefix=API)
app.include_router(approvals.router, prefix=API)
app.include_router(notifications.router, prefix=API)
app.include_router(audit.router, prefix=API)
app.include_router(integrations.router, prefix=API)
app.include_router(budget.router, prefix=API)
app.include_router(settings_router.router, prefix=API)
app.include_router(manager.router, prefix=API)
app.include_router(research.router, prefix=API)
app.include_router(media.router, prefix=API)
app.include_router(media_discovery.router, prefix=API)
app.include_router(media_quality.router, prefix=API)
app.include_router(creator.router, prefix=API)
app.include_router(editor.router, prefix=API)
app.include_router(compliance.router, prefix=API)
app.include_router(safety.router, prefix=API)
app.include_router(model_intelligence.router, prefix=API)
app.include_router(script_intelligence.router, prefix=API)
app.include_router(production.router, prefix=API)
app.include_router(assembly.router, prefix=API)
app.include_router(provenance.router, prefix=API)
app.include_router(moderation.router, prefix=API)
app.include_router(release.router, prefix=API)
app.include_router(publishing.router, prefix=API)
app.include_router(analytics.router, prefix=API)
app.include_router(exports.router, prefix=API)
app.include_router(workflows.router, prefix=API)
app.include_router(video_ai.router, prefix=API)
app.include_router(video_production.router, prefix=API)
app.include_router(automation.router, prefix=API)
app.include_router(video_engine.router, prefix=API)



@app.get("/health")
def health_root():
    return {"status": "ok"}


@app.get("/ready")
def ready():
    from app.services.redis_health import redis_available
    from sqlalchemy import text
    db_ok = False
    try:
        with engine.connect() as c:
            c.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    redis_ok = redis_available()
    status = "ready" if db_ok else "not_ready"
    return {"status": status, "database": db_ok, "redis": redis_ok}


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"detail": "Internal server error", "request_id": getattr(request.state, "request_id", None)})
