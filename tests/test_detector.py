"""
Unit tests for YOLOv8 Accident Detector module.
Tests the AccidentDetector class and its methods.
"""
import pytest
import numpy as np
from unittest.mock import Mock, patch, MagicMock
from pathlib import Path

from app.core.detector import AccidentDetector


class TestAccidentDetector:
    """Test cases for AccidentDetector"""
    
    @pytest.fixture
    def detector(self):
        """Create a detector instance with mocked model"""
        with patch('app.core.detector.YOLO') as mock_yolo:
            # Setup mock model
            mock_model = MagicMock()
            mock_model.names = {0: 'car', 1: 'truck', 2: 'accident'}
            mock_yolo.return_value = mock_model
            
            detector = AccidentDetector(
                model_path='models/test_model.pt',
                fallback_model_path='models/yolov8n.pt',
                confidence_threshold=0.65
            )
            detector.model = mock_model
            return detector
    
    def test_initialization(self):
        """Test detector initialization"""
        with patch('app.core.detector.YOLO') as mock_yolo:
            mock_model = MagicMock()
            mock_yolo.return_value = mock_model
            
            detector = AccidentDetector(
                model_path='models/test.pt',
                fallback_model_path='models/fallback.pt'
            )
            
            assert detector.confidence_threshold == 0.65
            assert detector.model_type is None
    
    def test_detect_accident_with_accident_class(self, detector):
        """Test accident detection when accident class is detected"""
        # Create mock results
        mock_result = MagicMock()
        mock_box = MagicMock()
        mock_box.xyxy = [np.array([[100, 100, 200, 200]])]
        mock_box.conf = [np.array([0.8])]
        mock_box.cls = [np.array([2])]  # accident class
        mock_box.cls = [2]
        mock_result.boxes = [mock_box]
        mock_result.names = {0: 'car', 1: 'truck', 2: 'accident'}
        
        detector.model.predict.return_value = [mock_result]
        detector.model_type = 'accident'
        
        # Create test image
        test_image = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        
        # Run detection
        is_accident, detections, annotated = detector.detect_accident(test_image)
        
        assert is_accident == True
        assert len(detections) > 0
        assert detections[0]['class'] == 'accident'
        assert detections[0]['confidence'] >= 0.65
    
    def test_detect_accident_no_detection(self, detector):
        """Test when no accidents are detected"""
        # Mock empty results
        mock_result = MagicMock()
        mock_result.boxes = None
        detector.model.predict.return_value = [mock_result]
        
        test_image = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        
        is_accident, detections, annotated = detector.detect_accident(test_image)
        
        assert is_accident == False
        assert len(detections) == 0
        assert annotated is None
    
    def test_detect_accident_general_model_heuristics(self, detector):
        """Test accident detection with general model using heuristics"""
        # Setup general model
        detector.model_type = 'general'
        detector.model.names = {0: 'car', 1: 'truck', 2: 'person'}
        
        # Create mock results with two vehicles close together
        mock_result = MagicMock()
        mock_box1 = MagicMock()
        mock_box1.xyxy = [np.array([[100, 100, 200, 200]])]
        mock_box1.conf = [np.array([0.9])]
        mock_box1.cls = [0]  # car
        
        mock_box2 = MagicMock()
        mock_box2.xyxy = [np.array([[150, 150, 250, 250]])]  # Overlapping
        mock_box2.conf = [np.array([0.85])]
        mock_box2.cls = [1]  # truck
        
        mock_result.boxes = [mock_box1, mock_box2]
        mock_result.names = {0: 'car', 1: 'truck', 2: 'person'}
        
        detector.model.predict.return_value = [mock_result]
        
        test_image = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        
        is_accident, detections, annotated = detector.detect_accident(test_image)
        
        # Should detect accident based on vehicle proximity heuristic
        assert len(detections) == 2
    
    def test_annotate_image(self, detector):
        """Test image annotation functionality"""
        test_image = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        
        detections = [
            {
                'bbox': [100, 100, 200, 200],
                'confidence': 0.85,
                'class': 'accident'
            }
        ]
        
        annotated = detector._annotate_image(test_image.copy(), detections, True)
        
        # Check that image was modified
        assert not np.array_equal(test_image, annotated)
        assert annotated.shape == test_image.shape
    
    def test_get_model_info(self, detector):
        """Test getting model information"""
        detector.model_type = 'accident'
        info = detector.get_model_info()
        
        assert info['status'] == 'loaded'
        assert info['type'] == 'accident'
        assert 'path' in info
