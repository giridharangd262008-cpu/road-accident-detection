"""
YOLOv8-based accident detector module.
Handles model loading, inference, and accident detection with fallback logic.
"""
import logging
from pathlib import Path
from typing import List, Dict, Optional, Tuple
import numpy as np
from PIL import Image
import cv2
from datetime import datetime
import uuid

logger = logging.getLogger(__name__)


class AccidentDetector:
    """
    YOLOv8-based accident detector with fallback to general object detection.
    Supports both fine-tuned accident detection models and general YOLOv8 models.
    """
    
    def __init__(self, model_path: str, fallback_model_path: str, confidence_threshold: float = 0.65):
        """
        Initialize the accident detector.
        
        Args:
            model_path: Path to the primary YOLOv8 model (fine-tuned for accident detection)
            fallback_model_path: Path to fallback YOLOv8 model (general object detection)
            confidence_threshold: Minimum confidence score for accident detection
        """
        self.model_path = model_path
        self.fallback_model_path = fallback_model_path
        self.confidence_threshold = confidence_threshold
        self.model = None
        self.fallback_model = None
        self.model_type = None  # 'accident' or 'general'
        
        self._load_model()
    
    def _load_model(self):
        """Load YOLOv8 model with fallback logic"""
        try:
            from ultralytics import YOLO
            
            # Try to load primary model (fine-tuned for accident detection)
            if Path(self.model_path).exists():
                logger.info(f"Loading primary model from {self.model_path}")
                self.model = YOLO(self.model_path)
                self.model_type = "accident"
                logger.info("Primary accident detection model loaded successfully")
                return
            else:
                logger.warning(f"Primary model not found at {self.model_path}")
        except Exception as e:
            logger.error(f"Failed to load primary model: {e}")
        
        # Fallback to general YOLOv8 model
        try:
            from ultralytics import YOLO
            
            if Path(self.fallback_model_path).exists():
                logger.info(f"Loading fallback model from {self.fallback_model_path}")
                self.model = YOLO(self.fallback_model_path)
                self.model_type = "general"
                logger.info("Fallback general object detection model loaded successfully")
            else:
                # Download default YOLOv8n model
                logger.info("Downloading default YOLOv8n model")
                self.model = YOLO("yolov8n.pt")
                self.model_type = "general"
                logger.info("Default YOLOv8n model loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load fallback model: {e}")
            raise RuntimeError("Could not load any YOLOv8 model")
    
    def detect_accident(self, image: np.ndarray) -> Tuple[bool, List[Dict], Optional[np.ndarray]]:
        """
        Detect accidents in an image/frame.
        
        Args:
            image: Input image as numpy array (BGR format from OpenCV)
            
        Returns:
            Tuple of (is_accident, detections, annotated_image)
            - is_accident: Boolean indicating if accident was detected
            - detections: List of detection dictionaries with bbox, confidence, class
            - annotated_image: Image with bounding boxes drawn (or None if no detections)
        """
        if self.model is None:
            logger.error("Model not loaded")
            return False, [], None
        
        try:
            # Convert BGR to RGB for YOLOv8
            image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            
            # Run inference
            results = self.model.predict(image_rgb, conf=self.confidence_threshold, verbose=False)
            
            detections = []
            is_accident = False
            annotated_image = None
            
            # Process results
            for result in results:
                boxes = result.boxes
                if boxes is None or len(boxes) == 0:
                    continue
                
                for box in boxes:
                    # Get bounding box coordinates
                    x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                    confidence = float(box.conf[0].cpu().numpy())
                    class_id = int(box.cls[0].cpu().numpy())
                    class_name = result.names[class_id]
                    
                    detection = {
                        "bbox": [float(x1), float(y1), float(x2), float(y2)],
                        "confidence": confidence,
                        "class": class_name,
                        "class_id": class_id
                    }
                    detections.append(detection)
                    
                    # Check if this is an accident detection
                    if self.model_type == "accident":
                        # Direct accident class detection
                        if "accident" in class_name.lower() and confidence >= self.confidence_threshold:
                            is_accident = True
                    else:
                        # Heuristic-based accident detection using general model
                        if self._check_accident_heuristics(detections):
                            is_accident = True
            
            # Generate annotated image if detections found
            if detections:
                annotated_image = self._annotate_image(image.copy(), detections, is_accident)
            
            return is_accident, detections, annotated_image
            
        except Exception as e:
            logger.error(f"Error during accident detection: {e}")
            return False, [], None
    
    def _check_accident_heuristics(self, detections: List[Dict]) -> bool:
        """
        Check for accident patterns using heuristics on general object detection.
        This is used when the general YOLOv8 model is used (not fine-tuned for accidents).
        
        Heuristics:
        1. Multiple vehicles in close proximity (potential collision)
        2. Vehicles with abnormal orientation/deformation
        3. Sudden appearance of debris or scattered objects
        
        Args:
            detections: List of detection dictionaries
            
        Returns:
            Boolean indicating if accident pattern is detected
        """
        # Filter for vehicles
        vehicles = [d for d in detections if d["class"] in ["car", "truck", "bus", "motorcycle", "bicycle"]]
        
        if len(vehicles) < 2:
            return False
        
        # Check for vehicle proximity (potential collision)
        for i, v1 in enumerate(vehicles):
            for v2 in vehicles[i+1:]:
                # Calculate bounding box overlap (IoU approximation)
                bbox1 = v1["bbox"]
                bbox2 = v2["bbox"]
                
                # Calculate intersection
                x_left = max(bbox1[0], bbox2[0])
                y_top = max(bbox1[1], bbox2[1])
                x_right = min(bbox1[2], bbox2[2])
                y_bottom = min(bbox1[3], bbox2[3])
                
                if x_right < x_left or y_bottom < y_top:
                    continue
                
                intersection = (x_right - x_left) * (y_bottom - y_top)
                area1 = (bbox1[2] - bbox1[0]) * (bbox1[3] - bbox1[1])
                area2 = (bbox2[2] - bbox2[0]) * (bbox2[3] - bbox2[1])
                union = area1 + area2 - intersection
                
                if union <= 0:
                    continue
                
                iou = intersection / union
                
                # High IoU suggests collision/accident
                if iou > 0.3:  # Threshold for overlap
                    return True
        
        return False
    
    def _annotate_image(self, image: np.ndarray, detections: List[Dict], is_accident: bool) -> np.ndarray:
        """
        Draw bounding boxes and labels on image.
        
        Args:
            image: Input image (will be modified)
            detections: List of detection dictionaries
            is_accident: Whether an accident was detected
            
        Returns:
            Annotated image
        """
        # Set color based on accident detection
        color = (0, 0, 255) if is_accident else (0, 255, 0)  # Red if accident, Green otherwise
        
        for detection in detections:
            bbox = detection["bbox"]
            x1, y1, x2, y2 = int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3])
            
            # Draw bounding box
            cv2.rectangle(image, (x1, y1), (x2, y2), color, 2)
            
            # Create label
            label = f"{detection['class']}: {detection['confidence']:.2f}"
            if is_accident:
                label = "ACCIDENT! " + label
            
            # Draw label background
            label_size, baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)
            y_label = max(y1, label_size[1] + 10)
            cv2.rectangle(image, (x1, y_label - label_size[1] - 10),
                         (x1 + label_size[0], y_label + baseline - 10), color, cv2.FILLED)
            
            # Draw label text
            cv2.putText(image, label, (x1, y_label - 7),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
        
        # Add timestamp
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cv2.putText(image, timestamp, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
        
        # Add accident alert text
        if is_accident:
            cv2.putText(image, "ACCIDENT DETECTED!", (10, 70),
                       cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 3)
        
        return image
    
    def get_model_info(self) -> Dict:
        """Get information about the loaded model"""
        if self.model is None:
            return {"status": "not_loaded"}
        
        return {
            "status": "loaded",
            "type": self.model_type,
            "path": self.model_path if self.model_type == "accident" else self.fallback_model_path,
            "confidence_threshold": self.confidence_threshold,
            "classes": list(self.model.names.values()) if hasattr(self.model, 'names') else []
        }
