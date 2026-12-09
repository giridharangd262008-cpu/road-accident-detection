"""
Alerts API routes for Road Accident Detection System.
Handles alert retrieval, marking as read, and SSE streaming.
"""
import logging
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Path
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.core.config import get_settings
from app.db.database import get_db
from app.db.models import Alert, Incident
from app.core.sse import get_sse_manager

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/", summary="List alerts")
async def list_alerts(
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(20, ge=1, le=100, description="Items per page"),
    unread_only: bool = Query(False, description="Show only unread alerts"),
    db: Session = Depends(get_db)
):
    """
    List alerts with pagination and filtering.
    
    Args:
        page: Page number (1-indexed)
        limit: Number of items per page
        unread_only: Filter to unread alerts only
        db: Database session
        
    Returns:
        Paginated list of alerts
    """
    # Build query
    query = db.query(Alert)
    
    # Apply unread filter
    if unread_only:
        query = query.filter(Alert.is_read == False)
    
    # Order by most recent
    query = query.order_by(desc(Alert.created_at))
    
    # Get total count
    total = query.count()
    
    # Apply pagination
    offset = (page - 1) * limit
    alerts = query.offset(offset).limit(limit).all()
    
    return {
        "alerts": [alert.to_dict() for alert in alerts],
        "total": total,
        "page": page,
        "limit": limit,
        "pages": (total + limit - 1) // limit
    }


@router.get("/{alert_id}", summary="Get alert details")
async def get_alert(
    alert_id: int = Path(..., description="Alert ID"),
    db: Session = Depends(get_db)
):
    """
    Get detailed information about a specific alert.
    
    Args:
        alert_id: Alert ID
        db: Database session
        
    Returns:
        Alert details with incident information
    """
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    
    return alert.to_dict()


@router.patch("/{alert_id}/read", summary="Mark alert as read")
async def mark_alert_read(
    alert_id: int = Path(..., description="Alert ID"),
    db: Session = Depends(get_db)
):
    """
    Mark an alert as read.
    
    Args:
        alert_id: Alert ID
        db: Database session
        
    Returns:
        Updated alert
    """
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    
    alert.is_read = True
    db.commit()
    db.refresh(alert)
    
    # Broadcast update via SSE
    sse_manager = get_sse_manager()
    await sse_manager.broadcast("alert_read", {
        "alert_id": alert.id,
        "incident_id": alert.incident_id
    })
    
    return {
        "message": "Alert marked as read",
        "alert": alert.to_dict()
    }


@router.patch("/{alert_id}/unread", summary="Mark alert as unread")
async def mark_alert_unread(
    alert_id: int = Path(..., description="Alert ID"),
    db: Session = Depends(get_db)
):
    """
    Mark an alert as unread.
    
    Args:
        alert_id: Alert ID
        db: Database session
        
    Returns:
        Updated alert
    """
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    
    alert.is_read = False
    db.commit()
    db.refresh(alert)
    
    return {
        "message": "Alert marked as unread",
        "alert": alert.to_dict()
    }


@router.post("/mark-all-read", summary="Mark all alerts as read")
async def mark_all_read(db: Session = Depends(get_db)):
    """
    Mark all unread alerts as read.
    
    Args:
        db: Database session
        
    Returns:
        Success message with count of updated alerts
    """
    updated_count = db.query(Alert).filter(Alert.is_read == False).update({"is_read": True})
    db.commit()
    
    # Broadcast update via SSE
    sse_manager = get_sse_manager()
    await sse_manager.broadcast("all_alerts_read", {
        "updated_count": updated_count
    })
    
    return {
        "message": f"Marked {updated_count} alerts as read",
        "updated_count": updated_count
    }


@router.get("/unread-count", summary="Get unread alert count")
async def get_unread_count(db: Session = Depends(get_db)):
    """
    Get count of unread alerts.
    
    Args:
        db: Database session
        
    Returns:
        Unread alert count
    """
    count = db.query(Alert).filter(Alert.is_read == False).count()
    
    return {"unread_count": count}


@router.get("/stream", summary="SSE stream for real-time alerts")
async def stream_alerts():
    """
    Server-Sent Events (SSE) endpoint for real-time alert notifications.
    Clients can connect to this endpoint to receive instant alert updates.
    
    Returns:
        StreamingResponse with SSE events
    """
    sse_manager = get_sse_manager()
    queue = await sse_manager.connect()
    
    async def event_generator():
        try:
            async for event in sse_manager.event_generator(queue):
                yield event
        except Exception as e:
            logger.error(f"SSE connection error: {e}")
            await sse_manager.disconnect(queue)
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )


@router.delete("/{alert_id}", summary="Delete alert")
async def delete_alert(
    alert_id: int = Path(..., description="Alert ID"),
    db: Session = Depends(get_db)
):
    """
    Delete an alert.
    
    Args:
        alert_id: Alert ID
        db: Database session
        
    Returns:
        Success message
    """
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    
    db.delete(alert)
    db.commit()
    
    return {"message": "Alert deleted successfully"}
