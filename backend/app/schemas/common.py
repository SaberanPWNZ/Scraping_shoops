from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict

T = TypeVar("T")


class Schema(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)


class Page(Schema, Generic[T]):
    total: int
    skip: int
    limit: int
    items: list[T]


class QueuedOut(Schema):
    queued: int


class QueuedRunOut(QueuedOut):
    run_id: str


class HealthOut(Schema):
    api: bool
    database: bool
    redis: bool
    celery: bool
    healthy: bool


class StatsOut(Schema):
    total_items: int
    active_partners: int
    completed_tasks: int
    total_links: int
    available_items: int
    dumping_count: int
