"""
Configuration settings for ClipSense backend
"""
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class VideoProcessingConfig:
    """Configuration for video processing pipeline"""
    # Window parameters
    window_sec: float = 3.0  # Duration of each temporal window in seconds
    stride_sec: float = 1.5  # Stride between windows (50% overlap)
    
    # Model parameters
    model_name: str = "x3d_s"  # Model to use (x3d_s, slowfast_r50)
    device: str = "cuda"  # Device: "cuda" or "cpu"
    num_frames: int = 16  # Number of frames to sample per window
    frame_size: int = 160  # Input frame size (will be center-cropped to model size)
    
    # Selection parameters
    top_n: int = 10  # Number of top segments to keep
    target_total_sec: float = 60.0  # Target total duration of highlights
    nms_iou_threshold: float = 0.6  # IoU threshold for temporal NMS
    
    # Scoring parameters
    interest_class_allowlist: List[int] = None  # Kinetics class indices, None = use max prob
    use_entropy_score: bool = False  # If True, use (1 - entropy) instead of max prob
    
    # FFmpeg parameters
    ffmpeg_preset: str = "fast"  # FFmpeg encoding preset
    
    def __post_init__(self):
        if self.interest_class_allowlist is None:
            self.interest_class_allowlist = []


# Default configuration
DEFAULT_CONFIG = VideoProcessingConfig()

# File upload settings
ALLOWED_EXTENSIONS = {".mp4", ".mov", ".mkv", ".avi"}
MAX_FILE_SIZE_MB = 500
UPLOAD_DIR = "./uploaded_videos"
PROCESSED_DIR = "./processed_videos"
TMP_DIR = "./tmp"

# API settings
API_HOST = "0.0.0.0"
API_PORT = 8000
CORS_ORIGINS = ["http://localhost:5173", "http://localhost:3000"]