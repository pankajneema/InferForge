from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_allowed_origins, settings
from app.routers import (
    dashboard,
    data_versions,
    datasources,
    deployments,
    experiment_runs,
    experiments,
    flows,
    models,
    monitoring,
    notifications,
    profile,
    projects,
    settings as settings_router,
    training,
)


app = FastAPI(title="InferForge API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_allowed_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(projects.router)
app.include_router(models.router)
app.include_router(training.router)
app.include_router(datasources.router)
app.include_router(flows.router)
app.include_router(deployments.router)
app.include_router(monitoring.router)
app.include_router(notifications.router)
app.include_router(dashboard.router)
app.include_router(profile.router)
app.include_router(experiments.router)
app.include_router(experiment_runs.router)
app.include_router(data_versions.router)
app.include_router(settings_router.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
