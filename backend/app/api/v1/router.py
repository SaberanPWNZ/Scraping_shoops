"""API v1 router"""
from fastapi import APIRouter
from app.api.v1 import auth, users, items, tracking, partners, tasks

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(users.router, prefix="/users", tags=["Users"])
api_router.include_router(items.router, prefix="/items", tags=["Items"])
api_router.include_router(tracking.router, prefix="/tracking", tags=["Tracking"])
api_router.include_router(partners.router, prefix="/partners", tags=["Partners"])
api_router.include_router(tasks.router, prefix="/tasks", tags=["Tasks"])
