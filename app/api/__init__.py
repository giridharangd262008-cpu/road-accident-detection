"""
API package for Road Accident Detection System.
Contains all API route definitions.
"""
from fastapi import APIRouter

# Import all routers
from app.api import upload, incidents, alerts

# Create a combined router if needed
api_router = APIRouter()

api_router.include_router(upload.router, prefix="/upload", tags=["upload"])
api_router.include_router(incidents.router, prefix="/incidents", tags=["incidents"])
api_router.include_router(alerts.router, prefix="/alerts", tags=["alerts"])
