"""
Video processing module for frame extraction and processing.
Handles video file reading, frame sampling, and extraction.
"""
import cv2
import logging
from pathlib import Path
from typing import List, Optional, Generator
import numpy as np
from datetime import datetime

logger = logging.getLogger(__name__)


class VideoProcessor:
    """
    Video processor for extracting frames from video files.
    Supports configurable frame sampling rate for efficient processing.
    """
    
    def __init__(self, frame_sampling_rate: int = 5, max_frames: int = 1000):
        """
        Initialize video processor.
        
        Args:
            frame_sampling_rate: Process every Nth frame (default: 5)
            max_frames: Maximum number of frames to extract from a video
        """
        self.frame_sampling_rate = frame_sampling_rate
        self.max_frames = max_frames
    
    def extract_frames(self, video_path: str) -> Generator[tuple, None, None]:
        """
        Extract frames from video file with sampling.
        
        Args:
            video_path: Path to video file
            
        Yields:
            Tuple of (frame_number, timestamp, frame_image)
        """
        if not Path(video_path).exists():
            logger.error(f"Video file not found: {video_path}")
            return
        
        cap = cv2.VideoCapture(video_path)
        
        if not cap.isOpened():
            logger.error(f"Could not open video file: {video_path}")
            return
        
        try:
            fps = cap.get(cv2.CAP_PROP_FPS)
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            
            logger.info(f"Processing video: {video_path}, FPS: {fps}, Total frames: {total_frames}")
            
            frame_count = 0
            extracted_count = 0
            
            while True:
                ret, frame = cap.read()
                
                if not ret:
                    break
                
                # Sample frames based on sampling rate
                if frame_count % self.frame_sampling_rate == 0:
                    # Calculate timestamp
                    timestamp_seconds = frame_count / fps if fps > 0 else 0
                    timestamp = datetime.utcfromtimestamp(timestamp_seconds)
                    
                    yield frame_count, timestamp, frame
                    
                    extracted_count += 1
                    
                    # Check max frames limit
                    if extracted_count >= self.max_frames:
                        logger.info(f"Reached maximum frame limit ({self.max_frames})")
                        break
                
                frame_count += 1
            
            logger.info(f"Extracted {extracted_count} frames from {frame_count} total frames")
            
        except Exception as e:
            logger.error(f"Error processing video {video_path}: {e}")
        finally:
            cap.release()
    
    def get_video_info(self, video_path: str) -> Optional[dict]:
        """
        Get video file information.
        
        Args:
            video_path: Path to video file
            
        Returns:
            Dictionary with video metadata or None if error
        """
        if not Path(video_path).exists():
            return None
        
        cap = cv2.VideoCapture(video_path)
        
        if not cap.isOpened():
            logger.error(f"Could not open video file: {video_path}")
            return None
        
        try:
            fps = cap.get(cv2.CAP_PROP_FPS)
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            duration = total_frames / fps if fps > 0 else 0
            
            return {
                "fps": fps,
                "total_frames": total_frames,
                "width": width,
                "height": height,
                "duration_seconds": duration,
                "duration_formatted": self._format_duration(duration)
            }
        except Exception as e:
            logger.error(f"Error getting video info: {e}")
            return None
        finally:
            cap.release()
    
    def _format_duration(self, seconds: float) -> str:
        """Format duration in seconds to HH:MM:SS"""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    
    def save_frame(self, frame: np.ndarray, output_path: str) -> bool:
        """
        Save a frame to disk.
        
        Args:
            frame: Image frame as numpy array
            output_path: Path to save the frame
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Create directory if it doesn't exist
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            
            # Save frame
            success = cv2.imwrite(output_path, frame)
            
            if success:
                logger.debug(f"Frame saved to {output_path}")
                return True
            else:
                logger.error(f"Failed to save frame to {output_path}")
                return False
        except Exception as e:
            logger.error(f"Error saving frame: {e}")
            return False
    
    def extract_key_frames(self, video_path: str, num_frames: int = 10) -> List[tuple]:
        """
        Extract evenly spaced key frames from video.
        
        Args:
            video_path: Path to video file
            num_frames: Number of key frames to extract
            
        Returns:
            List of tuples (frame_number, timestamp, frame_image)
        """
        if not Path(video_path).exists():
            return []
        
        cap = cv2.VideoCapture(video_path)
        
        if not cap.isOpened():
            logger.error(f"Could not open video file: {video_path}")
            return []
        
        try:
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            fps = cap.get(cv2.CAP_PROP_FPS)
            
            if total_frames <= 0:
                return []
            
            # Calculate frame indices to extract
            indices = np.linspace(0, total_frames - 1, num_frames, dtype=int)
            key_frames = []
            
            for idx in indices:
                cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
                ret, frame = cap.read()
                
                if ret:
                    timestamp_seconds = idx / fps if fps > 0 else 0
                    timestamp = datetime.utcfromtimestamp(timestamp_seconds)
                    key_frames.append((idx, timestamp, frame))
            
            return key_frames
        except Exception as e:
            logger.error(f"Error extracting key frames: {e}")
            return []
        finally:
            cap.release()
