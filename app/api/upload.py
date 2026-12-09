"""
Upload API routes for Road Accident Detection System.
Handles file uploads, validation, and processing initiation.
"""
import logging
import uuid
import os
from pathlib import Path
from datetime import datetime
from typing import Optional, List
import asyncio

from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, BackgroundTasks, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.database import get_db
from app.db.models import Upload, Incident, Detection, Alert
from app.core.detector import AccidentDetector
from app.core.processor import VideoProcessor
from app.core.sse import get_sse_manager

logger = logging.getLogger(__name__)
router = APIRouter()

# Allowed file extensions
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp"}
ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv"}
MAX_FILE_SIZE = 500 * 1024 * 1024  # 500MB


@router.post("/upload", summary="Upload media file for accident detection")
async def upload_file(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """
    Upload a video or image file for accident detection processing.
    
    Args:
        file: Uploaded file (video or image)
        db: Database session
        
    Returns:
        Upload ID and initial status
    """
    settings = get_settings()
    
    # Validate file extension
    file_ext = Path(file.filename).suffix.lower()
    if file_ext not in ALLOWED_IMAGE_EXTENSIONS and file_ext not in ALLOWED_VIDEO_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File type not allowed. Allowed types: images ({', '.join(ALLOWED_IMAGE_EXTENSIONS)}) and videos ({', '.join(ALLOWED_VIDEO_EXTENSIONS)})"
        )
    
    # Validate file size
    file_size = 0
    content = await file.read()
    file_size = len(content)
    
    if file_size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File size exceeds maximum limit of {MAX_FILE_SIZE / (1024*1024):.1f}MB"
        )
    
    # Generate upload ID and save file
    upload_id = str(uuid.uuid4())
    media_type = "video" if file_ext in ALLOWED_VIDEO_EXTENSIONS else "image"
    
    # Create upload directory if it doesn't exist
    upload_dir = Path(settings.MEDIA_DIR) / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    
    file_path = upload_dir / f"{upload_id}_{file.filename}"
    
    # Save file
    try:
        with open(file_path, "wb") as f:
            f.write(content)
        logger.info(f"File saved to {file_path}")
    except Exception as e:
        logger.error(f"Failed to save file: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save uploaded file"
        )
    
    # Create upload record in database
    upload_record = Upload(
        upload_id=upload_id,
        filename=file.filename,
        file_path=str(file_path),
        file_size=file_size,
        status="uploading"
    )
    db.add(upload_record)
    db.commit()
    db.refresh(upload_record)
    
    # Start background processing task
    background_tasks.add_task(
        process_media_background,
        upload_id=upload_id,
        file_path=str(file_path),
        media_type=media_type,
        filename=file.filename,
        db_session=db
    )
    
    # Update upload status
    upload_record.status = "processing"
    db.commit()
    
    return JSONResponse(
        status_code=status.HTTP_202_ACCEPTED,
        content={
            "upload_id": upload_id,
            "status": "processing",
            "filename": file.filename,
            "media_type": media_type,
            "message": "File uploaded successfully. Processing started."
        }
    )


@router.get("/upload/{upload_id}", summary="Get upload status")
async def get_upload_status(upload_id: str, db: Session = Depends(get_db)):
    """
    Get the status of an upload and its processing.
    
    Args:
        upload_id: Upload ID
        db: Database session
        
    Returns:
        Upload status information
    """
    upload = db.query(Upload).filter(Upload.upload_id == upload_id).first()
    
    if not upload:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Upload not found"
        )
    
    return {
        "upload_id": upload.upload_id,
        "filename": upload.filename,
        "status": upload.status,
        "progress": upload.progress,
        "error_message": upload.error_message,
        "created_at": upload.created_at.isoformat() if upload.created_at else None,
        "updated_at": upload.updated_at.isoformat() if upload.updated_at else None
    }


async def process_media_background(
    upload_id: str,
    file_path: str,
    media_type: str,
    filename: str,
    db_session: Session
):
    """
    Background task to process uploaded media file.
    
    Args:
        upload_id: Upload ID
        file_path: Path to uploaded file
        media_type: Type of media ('video' or 'image')
        filename: Original filename
        db_session: Database session (note: this won't work across threads in reality)
    """
    try:
        settings = get_settings()
        
        # Initialize detector and processor
        detector = AccidentDetector(
            model_path=settings.MODEL_PATH,
            fallback_model_path=settings.FALLBACK_MODEL_PATH,
            confidence_threshold=settings.CONFIDENCE_THRESHOLD
        )
        
        processor = VideoProcessor(
            frame_sampling_rate=settings.FRAME_SAMPLING_RATE,
            max_frames=settings.MAX_FRAMES_PER_VIDEO
        )
        
        # Update upload status
        upload = db_session.query(Upload).filter(Upload.upload_id == upload_id).first()
        if upload:
            upload.status = "processing"
            upload.progress = 10
            db_session.commit()
        
        # Process based on media type
        if media_type == "image":
            await process_image(
                file_path=file_path,
                filename=filename,
                detector=detector,
                upload_id=upload_id,
                db_session=db_session
            )
        else:  # video
            await process_video(
                file_path=file_path,
                filename=filename,
                detector=detector,
                processor=processor,
                upload_id=upload_id,
                db_session=db_session
            )
        
        # Update upload status to completed
        if upload:
            upload.status = "completed"
            upload.progress = 100
            db_session.commit()
        
        logger.info(f"Processing completed for upload {upload_id}")
        
    except Exception as e:
        logger.error(f"Error processing upload {upload_id}: {e}")
        
        # Update upload status to failed
        upload = db_session.query(Upload).filter(Upload.upload_id == upload_id).first()
        if upload:
            upload.status = "failed"
            upload.error_message = str(e)
            db_session.commit()


async def process_image(
    file_path: str,
    filename: str,
    detector: AccidentDetector,
    upload_id: str,
    db_session: Session
):
    """Process a single image for accident detection"""
    import cv2
    
    # Read image
    image = cv2.imread(file_path)
    if image is None:
        raise ValueError(f"Could not read image: {file_path}")
    
    # Run detection
    is_accident, detections, annotated_image = detector.detect_accident(image)
    
    if is_accident and detections:
        # Save annotated image
        processed_dir = Path(settings.MEDIA_DIR) / "processed"
        processed_dir.mkdir(parents=True, exist_ok=True)
        
        annotated_filename = f"annotated_{Path(filename).stem}.jpg"
        annotated_path = processed_dir / annotated_filename
        
        cv2.imwrite(str(annotated_path), annotated_image)
        
        # Create incident record
        incident = Incident(
            timestamp=datetime.utcnow(),
            source_file=filename,
            media_type="image",
            confidence_score=detections[0]["confidence"],
            annotated_media_path=str(annotated_path),
            model_version=detector.model_type
        )
        db_session.add(incident)
        db_session.commit()
        db_session.refresh(incident)
        
        # Create detection records
        for det in detections:
            detection = Detection(
                incident_id=incident.id,
                bbox_coordinates=det["bbox"],
                class_label=det["class"],
                confidence=det["confidence"],
                frame_number=0
            )
            db_session.add(detection)
        
        # Create alert
        alert = Alert(incident_id=incident.id)
        db_session.add(alert)
        db_session.commit()
        
        # Send SSE notification
        sse_manager = get_sse_manager()
        await sse_manager.broadcast("new_alert", {
            "alert_id": alert.id,
            "incident_id": incident.id,
            "confidence": incident.confidence_score,
            "source_file": filename
        })
        
        logger.info(f"Accident detected in image: {filename}")


async def process_video(
    file_path: str,
    filename: str,
    detector: AccidentDetector,
    processor: VideoProcessor,
    upload_id: str,
    db_session: Session
):
    """Process video file for accident detection"""
    import cv2
    
    # Get video info
    video_info = processor.get_video_info(file_path)
    if not video_info:
        raise ValueError(f"Could not read video: {file_path}")
    
    # Track last alert time for cooldown
    last_alert_time = None
    accident_cooldown = settings.ACCIDENT_COOLDOWN
    
    # Process frames
    frame_count = 0
    for frame_number, timestamp, frame in processor.extract_frames(file_path):
        frame_count += 1
        
        # Run detection
        is_accident, detections, annotated_image = detector.detect_accident(frame)
        
        if is_accident and detections:
            # Check cooldown
            current_time = datetime.utcnow()
            if last_alert_time is None or (current_time - last_alert_time).seconds >= accident_cooldown:
                # Save annotated frame
                processed_dir = Path(settings.MEDIA_DIR) / "processed"
                processed_dir.mkdir(parents=True, exist_ok=True)
                
                annotated_filename = f"annotated_{Path(filename).stem}_frame_{frame_number}.jpg"
                annotated_path = processed_dir / annotated_filename
                
                cv2.imwrite(str(annotated_path), annotated_image)
                
                # Create incident record
                incident = Incident(
                    timestamp=timestamp,
                    source_file=filename,
                    media_type="video",
                    confidence_score=detections[0]["confidence"],
                    annotated_media_path=str(annotated_path),
                    model_version=detector.model_type
                )
                db_session.add(incident)
                db_session.commit()
                db_session.refresh(incident)
                
                # Create detection records
                for det in detections:
                    detection = Detection(
                        incident_id=incident.id,
                        bbox_coordinates=det["bbox"],
                        class_label=det["class"],
                        confidence=det["confidence"],
                        frame_number=frame_number
                    )
                    db_session.add(detection)
                
                # Create alert
                alert = Alert(incident_id=incident.id)
                db_session.add(alert)
                db_session.commit()
                
                # Send SSE notification
                sse_manager = get_sse_manager()
                await sse_manager.broadcast("new_alert", {
                    "alert_id": alert.id,
                    "incident_id": incident.id,
                    "confidence": incident.confidence_score,
                    "source_file": filename,
                    "frame_number": frame_number
                })
                
                last_alert_time = current_time
                logger.info(f"Accident detected in video {filename} at frame {frame_number}")
        
        # Update progress
        if frame_count % 10 == 0:
            upload = db_session.query(Upload).filter(Upload.upload_id == upload_id).first()
            if upload:
                # Estimate progress based on frame count
                total_frames = video_info["total_frames"]
                progress = min(int((frame_count / total_frames) * 100), 95)
                upload.progress = progress
                db_session.commit()
