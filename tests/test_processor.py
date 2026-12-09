"""
Unit tests for Video Processor module.
Tests the VideoProcessor class and its methods.
"""
import pytest
import numpy as np
from unittest.mock import Mock, patch, MagicMock
from pathlib import Path

from app.core.processor import VideoProcessor


class TestVideoProcessor:
    """Test cases for VideoProcessor"""
    
    @pytest.fixture
    def processor(self):
        """Create a processor instance"""
        return VideoProcessor(frame_sampling_rate=5, max_frames=100)
    
    @patch('app.core.processor.cv2.VideoCapture')
    def test_extract_frames_video_not_found(self, mock_video_capture, processor):
        """Test extract_frames when video file doesn't exist"""
        result = list(processor.extract_frames('nonexistent.mp4'))
        assert result == []
    
    @patch('app.core.processor.cv2.VideoCapture')
    def test_extract_frames_cannot_open(self, mock_video_capture, processor):
        """Test extract_frames when video cannot be opened"""
        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = False
        mock_video_capture.return_value = mock_cap
        
        result = list(processor.extract_frames('test.mp4'))
        assert result == []
        mock_cap.release.assert_called_once()
    
    @patch('app.core.processor.cv2.VideoCapture')
    def test_extract_frames_success(self, mock_video_capture, processor):
        """Test successful frame extraction"""
        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = True
        mock_cap.get.side_effect = lambda x: {cv2.CAP_PROP_FPS: 30.0, cv2.CAP_PROP_FRAME_COUNT: 100}.get(x, 0)
        mock_cap.read.side_effect = [
            (True, np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)),
            (True, np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)),
            (False, None)  # End of video
        ]
        mock_video_capture.return_value = mock_cap
        
        import cv2
        frames = list(processor.extract_frames('test.mp4'))
        
        assert len(frames) > 0
        assert all(len(f) == 3 for f in frames)  # (frame_number, timestamp, frame)
    
    @patch('app.core.processor.cv2.VideoCapture')
    def test_extract_frames_with_sampling(self, mock_video_capture, processor):
        """Test frame extraction with sampling rate"""
        processor.frame_sampling_rate = 10
        
        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = True
        mock_cap.get.side_effect = lambda x: {cv2.CAP_PROP_FPS: 30.0, cv2.CAP_PROP_FRAME_COUNT: 100}.get(x, 0)
        
        # Simulate reading 100 frames
        read_results = [(True, np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)) for _ in range(100)]
        read_results.append((False, None))
        mock_cap.read.side_effect = read_results
        
        import cv2
        frames = list(processor.extract_frames('test.mp4'))
        
        # With sampling rate of 10, should extract ~10 frames from 100
        assert len(frames) <= 10
    
    def test_get_video_info_not_found(self, processor):
        """Test get_video_info when file doesn't exist"""
        result = processor.get_video_info('nonexistent.mp4')
        assert result is None
    
    @patch('app.core.processor.cv2.VideoCapture')
    def test_get_video_info_success(self, mock_video_capture, processor):
        """Test successful video info extraction"""
        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = True
        mock_cap.get.side_effect = lambda x: {
            cv2.CAP_PROP_FPS: 30.0,
            cv2.CAP_PROP_FRAME_COUNT: 300,
            cv2.CAP_PROP_FRAME_WIDTH: 1920,
            cv2.CAP_PROP_FRAME_HEIGHT: 1080
        }.get(x, 0)
        mock_video_capture.return_value = mock_cap
        
        import cv2
        info = processor.get_video_info('test.mp4')
        
        assert info is not None
        assert info['fps'] == 30.0
        assert info['total_frames'] == 300
        assert info['width'] == 1920
        assert info['height'] == 1080
        assert 'duration_seconds' in info
        assert 'duration_formatted' in info
    
    def test_save_frame_success(self, processor, tmp_path):
        """Test successful frame saving"""
        test_frame = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        output_path = str(tmp_path / 'test_frame.jpg')
        
        with patch('app.core.processor.cv2.imwrite', return_value=True):
            result = processor.save_frame(test_frame, output_path)
        
        assert result == True
    
    def test_save_frame_failure(self, processor, tmp_path):
        """Test frame saving failure"""
        test_frame = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        output_path = str(tmp_path / 'test_frame.jpg')
        
        with patch('app.core.processor.cv2.imwrite', return_value=False):
            result = processor.save_frame(test_frame, output_path)
        
        assert result == False
    
    @patch('app.core.processor.cv2.VideoCapture')
    def test_extract_key_frames(self, mock_video_capture, processor):
        """Test key frame extraction"""
        mock_cap = MagicMock()
        mock_cap.isOpened.return_value = True
        mock_cap.get.side_effect = lambda x: {cv2.CAP_PROP_FPS: 30.0, cv2.CAP_PROP_FRAME_COUNT: 100}.get(x, 0)
        
        # Mock reading frames at specific positions
        mock_frame = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        mock_cap.read.return_value = (True, mock_frame)
        mock_cap.set.return_value = True
        
        import cv2
        key_frames = processor.extract_key_frames('test.mp4', num_frames=5)
        
        assert len(key_frames) <= 5
        if len(key_frames) > 0:
            assert all(len(f) == 3 for f in key_frames)  # (frame_number, timestamp, frame)
    
    def test_format_duration(self, processor):
        """Test duration formatting"""
        assert processor._format_duration(0) == "00:00:00"
        assert processor._format_duration(3661) == "01:01:01"  # 1 hour, 1 minute, 1 second
        assert processor._format_duration(59) == "00:00:59"
        assert processor._format_duration(3599) == "00:59:59"
