"""
Video processing pipeline using PyTorchVideo
"""
import os
import gc
import torch
import numpy as np
from typing import List, Tuple, Optional, Dict
from dataclasses import dataclass
import logging
import subprocess
import tempfile

# Import compatibility patch
import torchvision_compat

from pytorchvideo.data.encoded_video import EncodedVideo
from pytorchvideo.transforms import (
    UniformTemporalSubsample,
    ShortSideScale,
    Normalize,
)
from torchvision.transforms import Compose
from pytorchvideo.models.hub import x3d_s, slowfast_r50

from models import VideoSegment, ProcessingJob, JobStatus
from settings import VideoProcessingConfig, DEFAULT_CONFIG
from utils_ffmpeg import stitch_segments, get_video_duration

# Memory monitoring
try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False
    logging.warning("psutil not available, memory monitoring disabled")


logger = logging.getLogger(__name__)

# Track if PyTorch settings have been initialized
_PYTORCH_INITIALIZED = False


def get_memory_usage_mb() -> float:
    """
    Get current process RSS memory usage in MB
    
    Returns:
        Memory usage in MB, or -1 if psutil unavailable
    """
    if not PSUTIL_AVAILABLE:
        return -1.0
    
    process = psutil.Process(os.getpid())
    return process.memory_info().rss / (1024 * 1024)


def initialize_pytorch(config: VideoProcessingConfig) -> None:
    """
    Initialize PyTorch settings at application startup.
    This must be called before any video processing occurs.
    
    Args:
        config: Processing configuration
    """
    global _PYTORCH_INITIALIZED
    
    if _PYTORCH_INITIALIZED:
        logger.warning("PyTorch already initialized, skipping re-initialization")
        return
    
    # Set environment variables FIRST (before any PyTorch operations)
    os.environ['OMP_NUM_THREADS'] = str(config.torch_num_threads)
    os.environ['MKL_NUM_THREADS'] = str(config.torch_num_threads)
    os.environ['OPENBLAS_NUM_THREADS'] = str(config.torch_num_threads)
    os.environ['VECLIB_MAXIMUM_THREADS'] = str(config.torch_num_threads)
    os.environ['NUMEXPR_NUM_THREADS'] = str(config.torch_num_threads)
    
    # Set PyTorch thread counts (can only be done once)
    torch.set_num_threads(config.torch_num_threads)
    torch.set_num_interop_threads(config.torch_num_interop_threads)
    
    # Disable gradient computation globally (we're doing inference only)
    torch.set_grad_enabled(False)
    
    _PYTORCH_INITIALIZED = True
    
    logger.info(
        f"PyTorch initialized: torch_threads={config.torch_num_threads}, "
        f"interop_threads={config.torch_num_interop_threads}"
    )


def setup_memory_optimizations(config: VideoProcessingConfig) -> None:
    """
    Configure PyTorch and system settings for memory efficiency.
    Safe to call multiple times - will only initialize PyTorch once.
    
    Args:
        config: Processing configuration
    """
    # Initialize PyTorch if not already done
    if not _PYTORCH_INITIALIZED:
        initialize_pytorch(config)


def extract_frames_ffmpeg(
    video_path: str,
    start_sec: float,
    end_sec: float,
    num_frames: int,
    target_size: int = 256
) -> Optional[torch.Tensor]:
    """
    Extract frames from video using FFmpeg (more memory efficient than EncodedVideo)
    
    Args:
        video_path: Path to video file
        start_sec: Start time in seconds
        end_sec: End time in seconds
        num_frames: Number of frames to extract
        target_size: Target frame size (short side)
        
    Returns:
        Tensor of shape (T, H, W, C) in range [0, 255], or None on failure
    """
    duration = end_sec - start_sec
    fps = num_frames / duration
    
    with tempfile.TemporaryDirectory() as temp_dir:
        # Extract frames to temporary directory
        output_pattern = os.path.join(temp_dir, "frame_%04d.jpg")
        
        # Scale so the short side is target_size, maintaining aspect ratio
        # -2 means maintain aspect ratio and make the dimension divisible by 2
        cmd = [
            "ffmpeg",
            "-ss", str(start_sec),
            "-t", str(duration),
            "-i", video_path,
            "-vf", f"fps={fps},scale='if(gt(a,1),{target_size},-2)':'if(gt(a,1),-2,{target_size})'",
            "-qscale:v", "2",  # High quality JPEG
            output_pattern,
            "-loglevel", "error"
        ]
        
        try:
            subprocess.run(cmd, check=True, capture_output=True)
            
            # Load frames
            frame_files = sorted([
                os.path.join(temp_dir, f) 
                for f in os.listdir(temp_dir) 
                if f.endswith('.jpg')
            ])
            
            if not frame_files:
                logger.warning(f"No frames extracted for window {start_sec}-{end_sec}")
                return None
            
            # Load frames as numpy arrays
            from PIL import Image
            frames = []
            for frame_file in frame_files[:num_frames]:
                img = Image.open(frame_file)
                # Convert to RGB if not already (handles grayscale, RGBA, etc.)
                if img.mode != 'RGB':
                    img = img.convert('RGB')
                frame = np.array(img)
                # Verify shape
                if len(frame.shape) != 3 or frame.shape[2] != 3:
                    logger.warning(f"Unexpected frame shape: {frame.shape}, expected (H, W, 3)")
                    continue
                frames.append(frame)
            
            if not frames:
                logger.warning(f"No valid frames loaded for window {start_sec}-{end_sec}")
                return None
            
            # Pad if needed
            while len(frames) < num_frames:
                frames.append(frames[-1] if frames else np.zeros((target_size, target_size, 3), dtype=np.uint8))
            
            # Stack into tensor - shape will be (T, H, W, C)
            frames_array = np.stack(frames[:num_frames])
            frames_tensor = torch.from_numpy(frames_array).float()
            
            logger.debug(f"Extracted frames tensor shape: {frames_tensor.shape}")
            
            return frames_tensor
            
        except subprocess.CalledProcessError as e:
            logger.warning(f"FFmpeg frame extraction failed: {e}")
            return None


def load_model(device: str = "cpu", model_name: str = "x3d_s") -> torch.nn.Module:
    """
    Load a pretrained video action recognition model
    
    Args:
        device: Device to load model on ("cpu" or "cuda")
        model_name: Model name ("x3d_s" or "slowfast_r50")
        
    Returns:
        Loaded model in eval mode
    """
    if model_name == "x3d_s":
        model = x3d_s(pretrained=True)
    elif model_name == "slowfast_r50":
        model = slowfast_r50(pretrained=True)
    else:
        raise ValueError(f"Unknown model: {model_name}")
    
    model = model.to(device)
    model.eval()
    return model


def enumerate_windows(
    duration_sec: float,
    window_sec: float,
    stride_sec: float
) -> List[Tuple[float, float]]:
    """
    Generate sliding windows over video duration
    
    Args:
        duration_sec: Total video duration in seconds
        window_sec: Window size in seconds
        stride_sec: Stride between windows in seconds
        
    Returns:
        List of (start_sec, end_sec) tuples
    """
    windows = []
    start = 0.0
    
    # Handle case where video is shorter than window
    if duration_sec <= window_sec:
        return [(0.0, duration_sec)]
    
    while start + window_sec <= duration_sec:
        windows.append((start, start + window_sec))
        start += stride_sec
    
    # Add final window if there's remaining content
    if start < duration_sec and duration_sec - start > stride_sec / 2:
        windows.append((max(0, duration_sec - window_sec), duration_sec))
    
    return windows


def get_video_transforms(model_name: str, num_frames: int, frame_size: Optional[int] = None) -> Compose:
    """
    Get video preprocessing transforms for the model
    
    Args:
        model_name: Model name
        num_frames: Number of frames to sample
        frame_size: Optional frame size override for memory efficiency
        
    Returns:
        Composed transforms
    """
    if model_name == "x3d_s":
        # X3D-S expects 13 frames, 160->182 side scale, 182x182 crop
        side_size = 182
        crop_size = 182
        mean = [0.45, 0.45, 0.45]
        std = [0.225, 0.225, 0.225]
        # X3D-S has minimum requirements due to kernel sizes (13, 5, 5)
        min_crop_size = 160  # Minimum spatial size to avoid kernel size issues
    else:
        # SlowFast and others typically use 256->256 side scale, 224x224 crop
        side_size = 256
        crop_size = 224
        mean = [0.45, 0.45, 0.45]
        std = [0.225, 0.225, 0.225]
        min_crop_size = 64  # More flexible minimum for other models
    
    # Override with custom frame size if provided (for memory efficiency)
    if frame_size is not None and frame_size < side_size:
        side_size = frame_size
        crop_size = frame_size
    
    # Enforce minimum crop size to prevent kernel size errors
    if crop_size < min_crop_size:
        logger.warning(f"Crop size {crop_size} is too small for {model_name}, using minimum {min_crop_size}")
        crop_size = min_crop_size
        side_size = max(side_size, min_crop_size)
    
    # Import Lambda for custom operations
    from torchvision.transforms import Lambda
    import torch.nn.functional as F
    
    def short_side_scale_video(x):
        """Short side scale for video tensor in (C, T, H, W) format"""
        c, t, h, w = x.shape
        if h < w:
            new_h = side_size
            new_w = int(w * (side_size / h))
        else:
            new_w = side_size
            new_h = int(h * (side_size / w))
        
        # Resize using interpolate
        # Need to reshape to (C*T, H, W) for 2D interpolation
        x_reshaped = x.view(c * t, h, w).unsqueeze(1)  # (C*T, 1, H, W)
        x_scaled = F.interpolate(x_reshaped, size=(new_h, new_w), mode='bilinear', align_corners=False)
        x_scaled = x_scaled.squeeze(1).view(c, t, new_h, new_w)
        return x_scaled
    
    def center_crop_video(x):
        """Center crop for video tensor in (C, T, H, W) format"""
        _, _, h, w = x.shape
        th, tw = crop_size, crop_size
        i = int(round((h - th) / 2.))
        j = int(round((w - tw) / 2.))
        return x[:, :, i:i+th, j:j+tw]
    
    def normalize_video(x):
        """Normalize video tensor in (C, T, H, W) format"""
        # Convert mean and std to tensors with shape (C, 1, 1, 1)
        mean_tensor = torch.tensor(mean).view(3, 1, 1, 1)
        std_tensor = torch.tensor(std).view(3, 1, 1, 1)
        return (x - mean_tensor) / std_tensor
    
    return Compose([
        UniformTemporalSubsample(num_frames),
        Lambda(short_side_scale_video),
        Lambda(center_crop_video),
        Lambda(normalize_video),
    ])


def sample_clip(
    encoded_video: Optional[EncodedVideo],
    start_sec: float,
    end_sec: float,
    transforms: Compose,
    video_path: Optional[str] = None,
    use_ffmpeg: bool = False,
    num_frames: int = 16
) -> torch.Tensor:
    """
    Sample and preprocess a video clip
    
    Args:
        encoded_video: PyTorchVideo encoded video object (None if using FFmpeg)
        start_sec: Start time in seconds
        end_sec: End time in seconds
        transforms: Video transforms to apply
        video_path: Path to video (required if use_ffmpeg=True)
        use_ffmpeg: Use FFmpeg for frame extraction instead of EncodedVideo
        num_frames: Number of frames to extract (used with FFmpeg)
        
    Returns:
        Preprocessed clip tensor of shape (C, T, H, W)
    """
    if use_ffmpeg:
        if video_path is None:
            raise ValueError("video_path required when use_ffmpeg=True")
        
        # Extract frames using FFmpeg
        video_tensor = extract_frames_ffmpeg(
            video_path, start_sec, end_sec, num_frames, target_size=256
        )
        
        if video_tensor is None:
            raise ValueError(f"Failed to decode clip from {start_sec} to {end_sec}")
        
        logger.debug(f"FFmpeg extracted tensor shape (T,H,W,C): {video_tensor.shape}")
        
        # video_tensor is (T, H, W, C), need to convert to (C, T, H, W)
        # But first, normalize to [0, 1] range as transforms expect
        video_tensor = video_tensor / 255.0
        
        # Convert to (C, T, H, W) format before applying transforms
        video_tensor = video_tensor.permute(3, 0, 1, 2)  # (C, T, H, W)
        logger.debug(f"After permute to (C,T,H,W): {video_tensor.shape}")
    else:
        # Use EncodedVideo (original method)
        if encoded_video is None:
            raise ValueError("encoded_video required when use_ffmpeg=False")
        
        # Get video data for the time window
        video_data = encoded_video.get_clip(start_sec, end_sec)
        
        if video_data is None or "video" not in video_data:
            raise ValueError(f"Failed to decode clip from {start_sec} to {end_sec}")
        
        # video_data["video"] is already in (T, H, W, C) format and [0, 1] range
        video_tensor = video_data["video"]  # (T, H, W, C)
        logger.debug(f"EncodedVideo tensor shape (T,H,W,C): {video_tensor.shape}")
        video_tensor = video_tensor.permute(3, 0, 1, 2)  # (C, T, H, W)
        logger.debug(f"After permute to (C,T,H,W): {video_tensor.shape}")
    
    # Apply transforms
    logger.debug(f"Before transforms: {video_tensor.shape}")
    video_tensor = transforms(video_tensor)
    logger.debug(f"After transforms: {video_tensor.shape}")
    
    return video_tensor


def compute_variance_score(clip_tensor: torch.Tensor) -> float:
    """
    Compute a simple variance-based interestingness score as fallback
    
    Args:
        clip_tensor: Video clip tensor (C, T, H, W)
        
    Returns:
        Score between 0 and 1
    """
    # Compute frame-to-frame differences
    if clip_tensor.shape[1] > 1:
        diffs = torch.abs(clip_tensor[:, 1:] - clip_tensor[:, :-1])
        # Average over all dimensions
        score = diffs.mean().item()
        # Normalize to [0, 1] range (assuming max diff is ~2 for normalized tensors)
        score = min(score / 0.5, 1.0)
    else:
        score = 0.0
    
    return score


def predict_score(
    model: torch.nn.Module,
    clip_tensor: torch.Tensor,
    config: VideoProcessingConfig,
    device: str = "cpu"
) -> float:
    """
    Predict interestingness score for a video clip
    
    Args:
        model: Video classification model
        clip_tensor: Preprocessed clip tensor (C, T, H, W)
        config: Processing configuration
        device: Device to run inference on
        
    Returns:
        Score between 0 and 1
    """
    try:
        # Add batch dimension and move to device
        clip_batch = clip_tensor.unsqueeze(0).to(device)
        
        # Run inference
        with torch.no_grad():
            if config.model_name == "slowfast_r50":
                # SlowFast requires two pathways
                slow_pathway = clip_batch
                fast_pathway = torch.nn.functional.interpolate(
                    clip_batch,
                    scale_factor=(1.0, 1.0, 1.0),  # Keep same size
                    mode='nearest'
                )
                logits = model([slow_pathway, fast_pathway])
                # Free intermediate tensors
                del slow_pathway, fast_pathway
            else:
                logits = model(clip_batch)
        
        # Convert to probabilities
        probs = torch.nn.functional.softmax(logits, dim=-1)
        probs_np = probs.cpu().numpy()[0]
        
        # Free tensors immediately
        del clip_batch, logits, probs
        
        # Calculate score based on config
        if config.use_entropy_score:
            # Use negative entropy as score
            entropy = -np.sum(probs_np * np.log(probs_np + 1e-8))
            max_entropy = np.log(len(probs_np))
            score = 1.0 - (entropy / max_entropy)
        elif config.interest_class_allowlist:
            # Use max probability from allowlist classes
            allowed_probs = probs_np[config.interest_class_allowlist]
            score = float(np.max(allowed_probs)) if len(allowed_probs) > 0 else 0.0
        else:
            # Use max probability across all classes
            score = float(np.max(probs_np))
        
        return score
        
    except Exception as e:
        logger.warning(f"Model inference failed, using variance score: {e}")
        # Fallback to variance-based score
        return compute_variance_score(clip_tensor)


def temporal_nms(
    segments: List[VideoSegment],
    iou_threshold: float = 0.6
) -> List[VideoSegment]:
    """
    Apply Non-Maximum Suppression over temporal dimension
    
    Args:
        segments: List of video segments sorted by score (descending)
        iou_threshold: IoU threshold for suppression
        
    Returns:
        List of selected segments after NMS
    """
    if not segments:
        return []
    
    selected = []
    
    for segment in segments:
        # Check IoU with all selected segments
        should_select = True
        
        for selected_seg in selected:
            # Calculate temporal IoU
            intersection_start = max(segment.start_sec, selected_seg.start_sec)
            intersection_end = min(segment.end_sec, selected_seg.end_sec)
            
            if intersection_start < intersection_end:
                intersection = intersection_end - intersection_start
                union = (segment.duration + selected_seg.duration - intersection)
                iou = intersection / union
                
                if iou > iou_threshold:
                    should_select = False
                    break
        
        if should_select:
            selected.append(segment)
    
    return selected


def select_segments(
    scored_segments: List[VideoSegment],
    nms_iou: float,
    top_n: int,
    target_total_sec: float
) -> List[VideoSegment]:
    """
    Select final segments using NMS and constraints
    
    Args:
        scored_segments: List of segments with scores
        nms_iou: IoU threshold for temporal NMS
        top_n: Maximum number of segments to keep
        target_total_sec: Target total duration
        
    Returns:
        List of selected segments
    """
    # Sort by score descending
    sorted_segments = sorted(scored_segments, key=lambda s: s.score, reverse=True)
    
    # Apply temporal NMS
    nms_segments = temporal_nms(sorted_segments, nms_iou)
    
    # Select segments respecting constraints
    selected = []
    total_duration = 0.0
    
    for segment in nms_segments:
        if len(selected) >= top_n:
            break
        
        if total_duration + segment.duration > target_total_sec * 1.5:  # Allow 50% overage
            break
        
        selected.append(segment)
        total_duration += segment.duration
    
    # Sort by time for output
    selected.sort(key=lambda s: s.start_sec)
    
    return selected


def process_video(
    job_id: str,
    video_path: str,
    jobs_dict: Dict[str, ProcessingJob],
    config: VideoProcessingConfig = DEFAULT_CONFIG
) -> None:
    """
    Main video processing pipeline with memory optimization
    
    Args:
        job_id: Unique job identifier
        video_path: Path to input video
        jobs_dict: Shared dictionary of jobs
        config: Processing configuration
    """
    job = jobs_dict[job_id]
    encoded_video = None
    
    try:
        # Update status
        job.status = JobStatus.RUNNING
        job.progress = 5
        
        # Setup memory optimizations
        setup_memory_optimizations(config)
        
        # Log initial memory
        initial_memory = get_memory_usage_mb()
        if initial_memory > 0:
            logger.info(f"Initial memory usage: {initial_memory:.1f} MB")
        
        # Check device availability
        device = config.device
        if device == "cuda" and not torch.cuda.is_available():
            logger.warning("CUDA not available, falling back to CPU")
            device = "cpu"
        
        # Load model
        logger.info(f"Loading model {config.model_name} on {device}")
        model = load_model(device, config.model_name)
        job.progress = 10
        
        # Get video duration
        duration = get_video_duration(video_path)
        logger.info(f"Video duration: {duration:.2f} seconds")
        
        # Create encoded video object only if not using FFmpeg
        if not config.use_ffmpeg_frame_extraction:
            encoded_video = EncodedVideo.from_path(video_path)
        
        # Generate windows
        windows = enumerate_windows(duration, config.window_sec, config.stride_sec)
        logger.info(f"Processing {len(windows)} windows (use_ffmpeg={config.use_ffmpeg_frame_extraction})")
        
        # Validate and adjust num_frames for model requirements
        effective_num_frames = config.num_frames
        if config.model_name == "x3d_s" and config.num_frames < 13:
            logger.warning(f"X3D-S requires minimum 13 frames, but config has {config.num_frames}. Adjusting to 13.")
            effective_num_frames = 13
        
        # Get transforms
        transforms = get_video_transforms(config.model_name, effective_num_frames, config.frame_size)
        
        # Process each window with aggressive memory management
        scored_segments = []
        for i, (start_sec, end_sec) in enumerate(windows):
            try:
                # Update progress
                progress = 10 + int((i / len(windows)) * 60)
                job.progress = progress
                
                # Sample clip
                clip_tensor = sample_clip(
                    encoded_video, 
                    start_sec, 
                    end_sec, 
                    transforms,
                    video_path=video_path,
                    use_ffmpeg=config.use_ffmpeg_frame_extraction,
                    num_frames=effective_num_frames
                )
                
                # Predict score
                score = predict_score(model, clip_tensor, config, device)
                
                # Free clip tensor immediately
                del clip_tensor
                
                # Create segment
                segment = VideoSegment(
                    start_sec=start_sec,
                    end_sec=end_sec,
                    score=score,
                    window_idx=i
                )
                scored_segments.append(segment)
                
                logger.debug(f"Window {i}: {start_sec:.2f}-{end_sec:.2f}s, score={score:.3f}")
                
                # Aggressive garbage collection and memory logging
                if config.memory_log_interval > 0 and (i + 1) % config.memory_log_interval == 0:
                    # Force garbage collection
                    gc.collect()
                    if torch.cuda.is_available():
                        torch.cuda.empty_cache()
                    
                    current_memory = get_memory_usage_mb()
                    if current_memory > 0:
                        logger.info(
                            f"Window {i+1}/{len(windows)}: Memory usage: {current_memory:.1f} MB "
                            f"(delta: {current_memory - initial_memory:+.1f} MB)"
                        )
                
                # Light cleanup after each window to prevent buildup
                if (i + 1) % 2 == 0:
                    gc.collect()
                
            except Exception as e:
                logger.warning(f"Failed to process window {i}: {e}")
                # Clean up on error
                gc.collect()
                continue
        
        # Final cleanup
        del model
        if encoded_video is not None:
            del encoded_video
        gc.collect()
        
        job.progress = 75
        
        # Select segments
        selected_segments = select_segments(
            scored_segments,
            config.nms_iou_threshold,
            config.top_n,
            config.target_total_sec
        )
        
        logger.info(f"Selected {len(selected_segments)} segments")
        job.num_segments = len(selected_segments)
        job.progress = 80
        
        # Extract time ranges
        time_ranges = [(s.start_sec, s.end_sec) for s in selected_segments]
        
        # Create output path
        output_filename = f"{job_id}.mp4"
        output_path = os.path.join("./processed_videos", output_filename)
        
        # Stitch segments
        logger.info("Stitching segments with FFmpeg")
        stitch_segments(
            video_path,
            time_ranges,
            output_path,
            "./tmp",
            cleanup=True
        )
        
        # Update job
        job.output_path = output_path
        job.status = JobStatus.DONE
        job.progress = 100
        
        # Final memory report
        final_memory = get_memory_usage_mb()
        if final_memory > 0:
            logger.info(
                f"Processing complete: {output_path} | "
                f"Final memory: {final_memory:.1f} MB (peak delta: {final_memory - initial_memory:+.1f} MB)"
            )
        else:
            logger.info(f"Processing complete: {output_path}")
        
    except Exception as e:
        logger.error(f"Processing failed for job {job_id}: {e}")
        job.status = JobStatus.ERROR
        job.error_message = str(e)
        job.progress = 0
    finally:
        # Ensure cleanup
        if encoded_video is not None:
            del encoded_video
        gc.collect()