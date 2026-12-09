"""
Incidents API routes for Road Accident Detection System.
Handles CRUD operations for incident records.
"""
import logging
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Path
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy import desc, asc

from app.core.config import get_settings
from app.db.database import get_db
from app.db.models import Incident, Detection, Alert

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/", summary="List all incidents")
async def list_incidents(
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(10, ge=1, le=100, description="Items per page"),
    sort_by: str = Query("timestamp", description="Sort field: timestamp, confidence"),
    order: str = Query("desc", description="Sort order: asc, desc"),
    status: Optional[str] = Query(None, description="Filter by status: pending, confirmed, dismissed"),
    db: Session = Depends(get_db)
):
    """
    List all incidents with pagination, sorting, and filtering.
    
    Args:
        page: Page number (1-indexed)
        limit: Number of items per page
        sort_by: Field to sort by (timestamp or confidence)
        order: Sort order (asc or desc)
        status: Filter by incident status
        db: Database session
        
    Returns:
        Paginated list of incidents
    """
    # Build query
    query = db.query(Incident)
    
    # Apply status filter
    if status:
        query = query.filter(Incident.status == status)
    
    # Apply sorting
    if sort_by == "timestamp":
        sort_column = Incident.timestamp
    elif sort_by == "confidence":
        sort_column = Incident.confidence_score
    else:
        sort_column = Incident.timestamp
    
    if order == "desc":
        query = query.order_by(desc(sort_column))
    else:
        query = query.order_by(asc(sort_column))
    
    # Get total count
    total = query.count()
    
    # Apply pagination
    offset = (page - 1) * limit
    incidents = query.offset(offset).limit(limit).all()
    
    return {
        "incidents": [incident.to_dict() for incident in incidents],
        "total": total,
        "page": page,
        "limit": limit,
        "pages": (total + limit - 1) // limit
    }


@router.get("/{incident_id}", summary="Get incident details")
async def get_incident(
    incident_id: str = Path(..., description="Incident ID (UUID)"),
    db: Session = Depends(get_db)
):
    """
    Get detailed information about a specific incident.
    
    Args:
        incident_id: Incident UUID
        db: Database session
        
    Returns:
        Incident details with detections
    """
    incident = db.query(Incident).filter(Incident.id == incident_id).first()
    
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")
    
    # Get detections for this incident
    detections = db.query(Detection).filter(Detection.incident_id == incident_id).all()
    
    # Get alert for this incident
    alert = db.query(Alert).filter(Alert.incident_id == incident_id).first()
    
    return {
        "incident": incident.to_dict(),
        "detections": [det.to_dict() for det in detections],
        "alert": alert.to_dict() if alert else None
    }


@router.patch("/{incident_id}", summary="Update incident status")
async def update_incident_status(
    incident_id: str = Path(..., description="Incident ID (UUID)"),
    status: str = Query(..., description="New status: pending, confirmed, dismissed"),
    db: Session = Depends(get_db)
):
    """
    Update the status of an incident.
    
    Args:
        incident_id: Incident UUID
        status: New status
        db: Database session
        
    Returns:
        Updated incident
    """
    if status not in ["pending", "confirmed", "dismissed"]:
        raise HTTPException(
            status_code=400,
            detail="Invalid status. Must be: pending, confirmed, or dismissed"
        )
    
    incident = db.query(Incident).filter(Incident.id == incident_id).first()
    
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")
    
    incident.status = status
    db.commit()
    db.refresh(incident)
    
    return {
        "message": "Incident status updated successfully",
        "incident": incident.to_dict()
    }


@router.delete("/{incident_id}", summary="Delete incident")
async def delete_incident(
    incident_id: str = Path(..., description="Incident ID (UUID)"),
    db: Session = Depends(get_db)
):
    """
    Delete an incident and all related records.
    
    Args:
        incident_id: Incident UUID
        db: Database session
        
    Returns:
        Success message
    """
    incident = db.query(Incident).filter(Incident.id == incident_id).first()
    
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")
    
    # Delete related records (cascade should handle this, but being explicit)
    db.query(Detection).filter(Detection.incident_id == incident_id).delete()
    db.query(Alert).filter(Alert.incident_id == incident_id).delete()
    
    # Delete incident
    db.delete(incident)
    db.commit()
    
    return {"message": "Incident deleted successfully"}


@router.get("/stats/summary", summary="Get incident statistics")
async def get_incident_stats(db: Session = Depends(get_db)):
    """
    Get summary statistics about incidents.
    
    Args:
        db: Database session
        
    Returns:
        Statistics object
    """
    from sqlalchemy import func
    
    # Total incidents
    total = db.query(Incident).count()
    
    # Incidents by status
    status_counts = db.query(
        Incident.status,
        func.count(Incident.id).label("count")
    ).group_by(Incident.status).all()
    
    status_stats = {status: count for status, count in status_counts}
    
    # Incidents by media type
    media_counts = db.query(
        Incident.media_type,
        func.count(Incident.id).label("count")
    ).group_by(Incident.media_type).all()
    
    media_stats = {media: count for media, count in media_counts}
    
    # Average confidence
    avg_confidence = db.query(func.avg(Incident.confidence_score)).scalar() or 0
    
    # Recent incidents (last 24 hours)
    from datetime import datetime, timedelta
    yesterday = datetime.utcnow() - timedelta(days=1)
    recent_count = db.query(Incident).filter(Incident.timestamp >= yesterday).count()
    
    return {
        "total_incidents": total,
        "by_status": status_stats,
        "by_media_type": media_stats,
        "average_confidence": round(avg_confidence, 2),
        "recent_24h": recent_count
    }
