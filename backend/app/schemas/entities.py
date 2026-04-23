from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class APIModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True)


class ProjectCreate(APIModel):
    name: str
    description: str | None = None


class ProjectUpdate(APIModel):
    name: str | None = None
    description: str | None = None


class ProjectOut(APIModel):
    id: str
    user_id: str
    name: str
    description: str | None = None
    status: str
    created_at: datetime | None = None


class ModelCreate(APIModel):
    project_id: str
    name: str
    description: str | None = None
    learning_type: str
    algorithm: str
    data_source_id: str | None = None
    config: dict[str, Any] = Field(default_factory=dict)
    quality_gate: dict[str, Any] = Field(default_factory=dict)


class ModelUpdate(APIModel):
    name: str | None = None
    description: str | None = None
    config: dict[str, Any] | None = None
    quality_gate: dict[str, Any] | None = None
    status: str | None = None


class ModelOut(APIModel):
    id: str
    project_id: str
    user_id: str
    data_source_id: str | None = None
    name: str
    description: str | None = None
    learning_type: str
    algorithm: str
    status: str
    metrics: dict[str, Any] = Field(default_factory=dict)
    config: dict[str, Any] = Field(default_factory=dict)
    quality_gate: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime | None = None
    updated_at: datetime | None = None
    latest_run: dict[str, Any] | None = None


class TrainingRunOut(APIModel):
    id: str
    model_id: str
    user_id: str
    status: str
    trigger_type: str
    config: dict[str, Any] = Field(default_factory=dict)
    metrics: dict[str, Any] = Field(default_factory=dict)
    logs: str | None = None
    progress: int = 0
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime | None = None


class DataSourceCreate(APIModel):
    project_id: str | None = None
    name: str
    source_type: str
    config: dict[str, Any] = Field(default_factory=dict)


class DataSourceOut(APIModel):
    id: str
    user_id: str
    project_id: str | None = None
    name: str
    source_type: str
    test_status: str
    last_tested_at: datetime | None = None
    created_at: datetime | None = None


class FlowCreate(APIModel):
    project_id: str
    name: str
    canvas_json: dict[str, Any] = Field(default_factory=dict)
    schedule_config: dict[str, Any] = Field(default_factory=dict)


class FlowUpdate(APIModel):
    name: str | None = None
    canvas_json: dict[str, Any] | None = None
    schedule_config: dict[str, Any] | None = None
    status: str | None = None


class FlowOut(APIModel):
    id: str
    project_id: str
    user_id: str
    name: str
    canvas_json: dict[str, Any] = Field(default_factory=dict)
    schedule_config: dict[str, Any] = Field(default_factory=dict)
    status: str
    last_run_at: datetime | None = None
    next_run_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class FlowRunOut(APIModel):
    id: str
    flow_id: str
    user_id: str
    status: str
    trigger_type: str
    node_states: dict[str, Any] = Field(default_factory=dict)
    started_at: datetime | None = None
    completed_at: datetime | None = None


class DeploymentCreate(APIModel):
    model_id: str
    deployment_type: str
    config: dict[str, Any] = Field(default_factory=dict)


class DeploymentOut(APIModel):
    id: str
    model_id: str
    user_id: str
    deployment_type: str
    endpoint_url: str | None = None
    api_key: str | None = None
    config: dict[str, Any] = Field(default_factory=dict)
    status: str
    request_count: int = 0
    created_at: datetime | None = None


class NotificationOut(APIModel):
    id: str
    user_id: str
    title: str
    message: str | None = None
    type: str
    read: bool = False
    created_at: datetime | None = None


class ProfileOut(APIModel):
    id: str
    full_name: str | None = None
    avatar_url: str | None = None
    created_at: datetime | None = None
    email: EmailStr | None = None


class ProfileUpdate(APIModel):
    full_name: str | None = None
    avatar_url: str | None = None


class DashboardStats(APIModel):
    total_models: int
    active_deployments: int
    running_flows: int
    drift_alerts_this_week: int
    recent_activity: list[dict[str, Any]]
    active_flows: list[dict[str, Any]]
    models_overview: list[dict[str, Any]]


class TeamMemberCreate(APIModel):
    email: EmailStr
    name: str
    role: str = "Editor"


class TeamMemberUpdate(APIModel):
    role: str | None = None
    status: str | None = None


class TeamMemberOut(APIModel):
    id: str
    user_id: str
    name: str
    email: EmailStr
    role: str
    status: str
    created_at: datetime | None = None


class NotificationSettingsUpdate(APIModel):
    destinations: dict[str, Any] = Field(default_factory=dict)
    matrix: dict[str, Any] = Field(default_factory=dict)


class NotificationSettingsOut(APIModel):
    user_id: str
    destinations: dict[str, Any] = Field(default_factory=dict)
    matrix: dict[str, Any] = Field(default_factory=dict)
    updated_at: datetime | None = None
