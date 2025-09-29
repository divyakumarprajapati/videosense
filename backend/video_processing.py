"""
Video processing pipeline using PyTorchVideo
"""
import os
import torch
import numpy as np
from typing import List, Tuple, Optional, Dict
from dataclasses import dataclass
import logging

# Import compatibility patch
import torchvision_compat

from pytorchvideo.data.encoded_video import EncodedVideo
from pytorchvideo.transforms import (
    UniformTemporalSubsample,
    ShortSideScale,
    Normalize,
)
from torchvision.transforms import Compose, CenterCrop
from pytorchvideo.models.hub import x3d_s, slowfast_r50

from models import VideoSegment, ProcessingJob, JobStatus
from settings import VideoProcessingConfig, DEFAULT_CONFIG
from utils_ffmpeg import stitch_segments, get_video_duration


logger = logging.getLogger(__name__)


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


def get_video_transforms(model_name: str, num_frames: int) -> Compose:
    """
    Get video preprocessing transforms for the model
    
    Args:
        model_name: Model name
        num_frames: Number of frames to sample
        
    Returns:
        Composed transforms
    """
    if model_name == "x3d_s":
        # X3D-S expects 13 frames, 160->182 side scale, 182x182 crop
        side_size = 182
        crop_size = 182
        mean = [0.45, 0.45, 0.45]
        std = [0.225, 0.225, 0.225]
    else:
        # SlowFast and others typically use 256->256 side scale, 224x224 crop
        side_size = 256
        crop_size = 224
        mean = [0.45, 0.45, 0.45]
        std = [0.225, 0.225, 0.225]
    
    return Compose([
        UniformTemporalSubsample(num_frames),
        ShortSideScale(size=side_size),
        CenterCrop(crop_size),
        Normalize(mean=mean, std=std),
    ])


def sample_clip(
    encoded_video: EncodedVideo,
    start_sec: float,
    end_sec: float,
    transforms: Compose
) -> torch.Tensor:
    """
    Sample and preprocess a video clip
    
    Args:
        encoded_video: PyTorchVideo encoded video object
        start_sec: Start time in seconds
        end_sec: End time in seconds
        transforms: Video transforms to apply
        
    Returns:
        Preprocessed clip tensor of shape (C, T, H, W)
    """
    # Get video data for the time window
    video_data = encoded_video.get_clip(start_sec, end_sec)
    
    if video_data is None or "video" not in video_data:
        raise ValueError(f"Failed to decode clip from {start_sec} to {end_sec}")
    
    # Apply transforms
    video_tensor = video_data["video"]  # (T, H, W, C)
    video_tensor = video_tensor.permute(3, 0, 1, 2)  # (C, T, H, W)
    video_tensor = transforms(video_tensor)
    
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
            else:
                logits = model(clip_batch)
        
        # Convert to probabilities
        probs = torch.nn.functional.softmax(logits, dim=-1)
        probs_np = probs.cpu().numpy()[0]
        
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
    Main video processing pipeline
    
    Args:
        job_id: Unique job identifier
        video_path: Path to input video
        jobs_dict: Shared dictionary of jobs
        config: Processing configuration
    """
    job = jobs_dict[job_id]
    
    try:
        # Update status
        job.status = JobStatus.RUNNING
        job.progress = 5
        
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
        
        # Create encoded video object
        video = EncodedVideo.from_path(video_path)
        
        # Generate windows
        windows = enumerate_windows(duration, config.window_sec, config.stride_sec)
        logger.info(f"Processing {len(windows)} windows")
        
        # Get transforms
        transforms = get_video_transforms(config.model_name, config.num_frames)
        
        # Process each window
        scored_segments = []
        for i, (start_sec, end_sec) in enumerate(windows):
            try:
                # Update progress
                progress = 10 + int((i / len(windows)) * 60)
                job.progress = progress
                
                # Sample clip
                clip_tensor = sample_clip(video, start_sec, end_sec, transforms)
                
                # Predict score
                score = predict_score(model, clip_tensor, config, device)
                
                # Create segment
                segment = VideoSegment(
                    start_sec=start_sec,
                    end_sec=end_sec,
                    score=score,
                    window_idx=i
                )
                scored_segments.append(segment)
                
                logger.debug(f"Window {i}: {start_sec:.2f}-{end_sec:.2f}s, score={score:.3f}")
                
            except Exception as e:
                logger.warning(f"Failed to process window {i}: {e}")
                continue
        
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
        
        logger.info(f"Processing complete: {output_path}")
        
    except Exception as e:
        logger.error(f"Processing failed for job {job_id}: {e}")
        job.status = JobStatus.ERROR
        job.error_message = str(e)
        job.progress = 0