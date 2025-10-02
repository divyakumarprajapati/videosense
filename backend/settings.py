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
    
    # Dynamic clip parameters
    use_dynamic_clips: bool = True  # Enable dynamic-length clips instead of fixed windows
    min_clip_duration: float = 30.0  # Minimum clip duration in seconds (30 sec minimum)
    max_clip_duration: float = 300.0  # Maximum clip duration in seconds (5 minutes maximum)
    merge_gap_threshold: float = 10.0  # Maximum gap to merge consecutive clips (10s gap for longer highlights)
    
    # Memory optimization parameters
    memory_saver_mode: bool = False  # Enable conservative memory settings
    torch_num_threads: int = 4  # Number of PyTorch intra-op threads
    torch_num_interop_threads: int = 2  # Number of PyTorch inter-op threads
    memory_log_interval: int = 10  # Log memory usage every N windows (0 = disabled)
    use_ffmpeg_frame_extraction: bool = False  # Use FFmpeg instead of EncodedVideo for frame extraction
    
    def __post_init__(self):
        if self.interest_class_allowlist is None:
            self.interest_class_allowlist = []
        
        # Apply memory saver defaults if enabled
        if self.memory_saver_mode:
            self._apply_memory_saver_defaults()
    
    def _apply_memory_saver_defaults(self):
        """Apply conservative defaults for memory-constrained environments"""
        # Reduce frame sampling (but keep minimum for X3D-S model)
        if self.model_name == "x3d_s":
            # X3D-S requires minimum 13 frames due to kernel size
            if self.num_frames > 13:
                self.num_frames = 13
        else:
            # Other models can use fewer frames
            if self.num_frames > 8:
                self.num_frames = 8
        
        # Reduce frame size (but keep minimum for X3D-S model)
        if self.model_name == "x3d_s":
            # X3D-S requires minimum 160 spatial resolution due to kernel size
            if self.frame_size > 160:
                self.frame_size = 160
        else:
            # Other models can use smaller sizes
            if self.frame_size > 128:
                self.frame_size = 128
        
        # Increase stride to process fewer windows
        if self.stride_sec < 3.0:
            self.stride_sec = 3.0
        
        # Limit thread count (1 thread to prevent hanging)
        self.torch_num_threads = 1
        self.torch_num_interop_threads = 1
        
        # Force CPU for consistency
        self.device = "cpu"
        
        # Enable memory logging
        if self.memory_log_interval == 0:
            self.memory_log_interval = 3
        
        # Use FFmpeg for frame extraction (more memory efficient)
        self.use_ffmpeg_frame_extraction = True


# Default configuration
DEFAULT_CONFIG = VideoProcessingConfig()

# Memory-optimized configuration for M1 MacBook Pro 8GB
MEMORY_SAVER_CONFIG = VideoProcessingConfig(
    memory_saver_mode=True,
    num_frames=13,  # Minimum required for X3D-S model (was 8, but caused kernel size errors)
    frame_size=160,  # Minimum required for X3D-S model (was 128, but caused kernel size errors)
    stride_sec=2.0,  # Reduced from 3.0 to get more windows for better merging
    window_sec=3.0,
    device="cpu",
    torch_num_threads=1,  # Reduced to prevent hanging
    torch_num_interop_threads=1,
    memory_log_interval=3,  # More frequent logging
    use_ffmpeg_frame_extraction=True,
    # Dynamic clip parameters for variable-length highlights (30sec to 5min)
    use_dynamic_clips=True,
    min_clip_duration=30.0,  # 30 seconds minimum per highlight
    max_clip_duration=300.0,  # 5 minutes (300s) maximum per highlight
    merge_gap_threshold=10.0,  # 10 second gap threshold for merging clips
    target_total_sec=600.0,  # 10 minutes total highlights (allows multiple long clips)
    top_n=5  # Fewer clips since they're much longer
)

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