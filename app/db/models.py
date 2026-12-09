"""
SQLAlchemy models for Road Accident Detection System.
Defines the database schema for incidents, detections, alerts, and uploads.
"""
from sqlalchemy import (
    Column, String, Float, DateTime, Enum, JSON, Integer, Boolean, Text,
    BigInteger, ForeignKey, Index, func
)
from sqlalchemy.dialects.mysql import CHAR
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
import uuid

Base = declarative_base()


class Incident(Base):
    """Incident table - stores detected accident incidents"""
    __tablename__ = "incidents"
    
    id = Column(CHAR(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    timestamp = Column(DateTime, nullable=False, index=True)
    source_file = Column(String(255), nullable=False)
    media_type = Column(Enum("video", "image", name="media_type_enum"), nullable=False)
    confidence_score = Column(Float, nullable=False, index=True)
    annotated_media_path = Column(String(500))
    status = Column(
        Enum("pending", "confirmed", "dismissed", name="incident_status_enum"),
        default="pending",
        index=True
    )
    model_version = Column(String(100))
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    
    # Relationships
    detections = relationship("Detection", back_populates="incident", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="incident", cascade="all, delete-orphan")
    
    def to_dict(self):
        """Convert incident to dictionary"""
        return {
            "id": self.id,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "source_file": self.source_file,
            "media_type": self.media_type,
            "confidence_score": self.confidence_score,
            "annotated_media_path": self.annotated_media_path,
            "status": self.status,
            "model_version": self.model_version,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class Detection(Base):
    """Detection table - stores individual detection results within an incident"""
    __tablename__ = "detections"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    incident_id = Column(CHAR(36), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    bbox_coordinates = Column(JSON, nullable=False)  # [x1, y1, x2, y2]
    class_label = Column(String(50), nullable=False)
    confidence = Column(Float, nullable=False)
    frame_number = Column(Integer)
    created_at = Column(DateTime, default=func.now())
    
    # Relationships
    incident = relationship("Incident", back_populates="detections")
    
    def to_dict(self):
        """Convert detection to dictionary"""
        return {
            "id": self.id,
            "incident_id": self.incident_id,
            "bbox_coordinates": self.bbox_coordinates,
            "class_label": self.class_label,
            "confidence": self.confidence,
            "frame_number": self.frame_number,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Alert(Base):
    """Alert table - stores alerts generated for detected incidents"""
    __tablename__ = "alerts"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    incident_id = Column(CHAR(36), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    is_read = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime, default=func.now())
    
    # Relationships
    incident = relationship("Incident", back_populates="alerts")
    
    def to_dict(self):
        """Convert alert to dictionary"""
        return {
            "id": self.id,
            "incident_id": self.incident_id,
            "is_read": self.is_read,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "incident": self.incident.to_dict() if self.incident else None,
        }


class Upload(Base):
    """Upload table - tracks file upload progress and status"""
    __tablename__ = "uploads"
    
    upload_id = Column(CHAR(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    filename = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    file_size = Column(BigInteger, nullable=False)
    status = Column(
        Enum("uploading", "processing", "completed", "failed", name="upload_status_enum"),
        default="uploading"
    )
    progress = Column(Integer, default=0)
    error_message = Column(Text)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    
    def to_dict(self):
        """Convert upload to dictionary"""
        return {
            "upload_id": self.upload_id,
            "filename": self.filename,
            "file_path": self.file_path,
            "file_size": self.file_size,
            "status": self.status,
            "progress": self.progress,
            "error_message": self.error_message,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


# Create indexes for better query performance
Index("idx_incidents_timestamp", Incident.timestamp.desc())
Index("idx_incidents_confidence", Incident.confidence_score.desc())
Index("idx_detections_incident_id", Detection.incident_id)
Index("idx_alerts_incident_id", Alert.incident_id)
Index("idx_alerts_is_read", Alert.is_read)
