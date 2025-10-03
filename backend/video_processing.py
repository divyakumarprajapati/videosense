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
import json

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

# Kinetics-400 action labels (subset of most common/interesting actions)
KINETICS_LABELS = [
    "abseiling", "air drumming", "answering questions", "applauding", "applying cream",
    "archery", "arm wrestling", "arranging flowers", "assembling computer", "backflip (human)",
    "baking cookies", "balloon blowing", "bandaging", "barbequing", "bartending",
    "beatboxing", "bee keeping", "belly dancing", "bench pressing", "bending back",
    "bending metal", "biking through snow", "blasting sand", "blowing glass", "blowing leaves",
    "blowing nose", "blowing out candles", "bobsledding", "bookbinding", "bouncing on trampoline",
    "bowling", "braiding hair", "breading or breadcrumbing", "breakdancing", "brush painting",
    "brushing hair", "brushing teeth", "building cabinet", "building shed", "bungee jumping",
    "busking", "canoeing or kayaking", "capoeira", "carrying baby", "cartwheeling",
    "carving pumpkin", "catching fish", "catching or throwing baseball", "catching or throwing frisbee", "catching or throwing softball",
    "celebrating", "changing oil", "changing wheel", "checking tires", "cheerleading",
    "chopping wood", "clapping", "clay pottery making", "clean and jerk", "cleaning floor",
    "cleaning gutters", "cleaning pool", "cleaning shoes", "cleaning toilet", "cleaning windows",
    "climbing a rope", "climbing ladder", "climbing tree", "contact juggling", "cooking chicken",
    "cooking egg", "cooking on campfire", "cooking sausages", "counting money", "country line dancing",
    "cracking neck", "crawling baby", "crossing river", "crying", "curling hair",
    "cutting nails", "cutting pineapple", "cutting watermelon", "dancing ballet", "dancing charleston",
    "dancing gangnam style", "dancing macarena", "deadlifting", "decorating the christmas tree", "digging",
    "dining", "disc golfing", "diving cliff", "dodgeball", "doing aerobics",
    "doing laundry", "doing nails", "drawing", "dribbling basketball", "drinking",
    "drinking beer", "drinking shots", "driving car", "driving tractor", "drop kicking",
    "drumming fingers", "dunking basketball", "dying hair", "eating burger", "eating cake",
    "eating carrots", "eating chips", "eating doughnuts", "eating hotdog", "eating ice cream",
    "eating spaghetti", "eating watermelon", "egg hunting", "exercising arm", "exercising with an exercise ball",
    "extinguishing fire", "faceplanting", "feeding birds", "feeding fish", "feeding goats",
    "filling eyebrows", "finger snapping", "fixing hair", "flipping pancake", "flying kite",
    "folding clothes", "folding napkins", "folding paper", "front raises", "frying vegetables",
    "garbage collecting", "gargling", "getting a haircut", "getting a tattoo", "giving or receiving award",
    "golf chipping", "golf driving", "golf putting", "grinding meat", "grooming dog",
    "grooming horse", "gymnastics tumbling", "hammer throw", "headbanging", "headbutting",
    "high jump", "high kick", "hitting baseball", "hockey stop", "holding snake",
    "hopscotch", "hoverboarding", "hugging", "hula hooping", "hurdling",
    "hurling (sport)", "ice climbing", "ice fishing", "ice skating", "ironing",
    "javelin throw", "jetskiing", "jogging", "juggling balls", "juggling fire",
    "juggling soccer ball", "jumping into pool", "jumpstyle dancing", "kicking field goal", "kicking soccer ball",
    "kissing", "kitesurfing", "knitting", "krumping", "laughing",
    "laying bricks", "long jump", "lunge", "making a cake", "making a sandwich",
    "making bed", "making jewelry", "making pizza", "making snowman", "making sushi",
    "making tea", "marching", "massaging back", "massaging feet", "massaging legs",
    "massaging person's head", "milking cow", "mopping floor", "motorcycling", "moving furniture",
    "mowing lawn", "news anchoring", "opening bottle", "opening present", "paragliding",
    "parasailing", "parkour", "passing American football (in game)", "passing American football (not in game)", "peeling apples",
    "peeling potatoes", "petting animal (not cat)", "petting cat", "picking fruit", "planting trees",
    "plastering", "playing accordion", "playing badminton", "playing bagpipes", "playing basketball",
    "playing bass guitar", "playing cards", "playing cello", "playing chess", "playing clarinet",
    "playing controller", "playing cricket", "playing cymbals", "playing didgeridoo", "playing drums",
    "playing flute", "playing guitar", "playing harmonica", "playing harp", "playing ice hockey",
    "playing keyboard", "playing kickball", "playing monopoly", "playing organ", "playing paintball",
    "playing piano", "playing poker", "playing recorder", "playing saxophone", "playing squash or racquetball",
    "playing tennis", "playing trombone", "playing trumpet", "playing ukulele", "playing violin",
    "playing volleyball", "playing xylophone", "pole vault", "presenting weather forecast", "pull ups",
    "pumping fist", "pumping gas", "punching bag", "punching person (boxing)", "push up",
    "pushing car", "pushing cart", "pushing wheelchair", "reading book", "reading newspaper",
    "recording music", "riding a bike", "riding camel", "riding elephant", "riding mechanical bull",
    "riding mountain bike", "riding mule", "riding or walking with horse", "riding scooter", "riding unicycle",
    "ripping paper", "robot dancing", "rock climbing", "rock scissors paper", "roller skating",
    "running on treadmill", "sailing", "salsa dancing", "sanding floor", "scrambling eggs",
    "scuba diving", "setting table", "shaking hands", "shaking head", "sharpening knives",
    "sharpening pencil", "shaving head", "shaving legs", "shearing sheep", "shining shoes",
    "shooting basketball", "shooting goal (soccer)", "shot put", "shoveling snow", "shredding paper",
    "shuffling cards", "side kick", "sign language interpreting", "singing", "situp",
    "skateboarding", "ski jumping", "skiing (not slalom or crosscountry)", "skiing crosscountry", "skiing slalom",
    "skipping rope", "skydiving", "slacklining", "slapping", "sled dog racing",
    "smoking", "smoking hookah", "snatch weight lifting", "sneezing", "sniffing",
    "snorkeling", "snowboarding", "snowkiting", "snowmobiling", "somersaulting",
    "spinning poi", "spray painting", "spraying", "springboard diving", "squat",
    "sticking tongue out", "stomping grapes", "stretching arm", "stretching leg", "strumming guitar",
    "surfing crowd", "surfing water", "sweeping floor", "swimming backstroke", "swimming breast stroke",
    "swimming butterfly stroke", "swing dancing", "swinging legs", "swinging on something", "sword fighting",
    "tai chi", "taking a shower", "tango dancing", "tap dancing", "tapping guitar",
    "tapping pen", "tasting beer", "tasting food", "testifying", "texting",
    "throwing axe", "throwing ball", "throwing discus", "tickling", "tobogganing",
    "tossing coin", "tossing salad", "training dog", "trapezing", "trimming or shaving beard",
    "trimming trees", "triple jump", "tying bow tie", "tying knot (not on a tie)", "tying tie",
    "unboxing", "unloading truck", "using computer", "using remote controller (not gaming)", "using segway",
    "vault", "waiting in line", "walking the dog", "washing dishes", "washing feet",
    "washing hair", "washing hands", "water skiing", "water sliding", "watering plants",
    "waxing back", "waxing chest", "waxing eyebrows", "waxing legs", "weaving basket",
    "welding", "whistling", "windsurfing", "wrapping present", "wrestling",
    "writing", "yawning", "yoga", "zumba"
]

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
) -> Tuple[float, List[Tuple[str, float]]]:
    """
    Predict interestingness score for a video clip and get top action predictions
    
    Args:
        model: Video classification model
        clip_tensor: Preprocessed clip tensor (C, T, H, W)
        config: Processing configuration
        device: Device to run inference on
        
    Returns:
        Tuple of (score between 0 and 1, list of (action_name, confidence) tuples)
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
        
        # Get top 3 action predictions
        top_indices = np.argsort(probs_np)[-3:][::-1]
        top_actions = []
        for idx in top_indices:
            if idx < len(KINETICS_LABELS):
                action_name = KINETICS_LABELS[idx]
                confidence = float(probs_np[idx])
                top_actions.append((action_name, confidence))
        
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
        
        return score, top_actions
        
    except Exception as e:
        logger.warning(f"Model inference failed, using variance score: {e}")
        # Fallback to variance-based score
        return compute_variance_score(clip_tensor), []


def merge_consecutive_segments(
    segments: List[VideoSegment],
    max_gap_sec: float = 1.5,
    min_duration: float = 2.0,
    max_duration: float = 15.0
) -> List[VideoSegment]:
    """
    Merge consecutive high-scoring segments into dynamic-length clips
    
    Args:
        segments: List of video segments sorted by time
        max_gap_sec: Maximum gap between segments to merge
        min_duration: Minimum duration for merged segments
        max_duration: Maximum duration for merged segments
        
    Returns:
        List of merged segments with dynamic lengths
    """
    if not segments:
        return []
    
    # Sort by start time
    sorted_segments = sorted(segments, key=lambda s: s.start_sec)
    
    merged = []
    current_start = sorted_segments[0].start_sec
    current_end = sorted_segments[0].end_sec
    scores = [sorted_segments[0].score]
    actions_list = [sorted_segments[0].top_actions] if sorted_segments[0].top_actions else []
    
    logger.debug(f"Starting merge with {len(sorted_segments)} segments, min_duration={min_duration:.1f}s, max_duration={max_duration:.1f}s, max_gap={max_gap_sec:.1f}s")
    logger.debug(f"  First segment: {sorted_segments[0].start_sec:.1f}-{sorted_segments[0].end_sec:.1f}s (duration: {sorted_segments[0].duration:.1f}s, score: {sorted_segments[0].score:.3f})")
    
    for i in range(1, len(sorted_segments)):
        seg = sorted_segments[i]
        gap = seg.start_sec - current_end
        current_duration = current_end - current_start
        potential_duration = seg.end_sec - current_start
        
        # More aggressive merging: merge if gap is small OR if segments overlap
        # and we haven't exceeded max duration
        should_merge = (gap <= max_gap_sec or gap < 0) and potential_duration <= max_duration
        
        logger.debug(f"  Segment {i}: {seg.start_sec:.1f}-{seg.end_sec:.1f}s (gap: {gap:.1f}s, potential_duration: {potential_duration:.1f}s, should_merge: {should_merge})")
        
        if should_merge:
            # Extend to include this segment, but enforce max_duration as a hard cap
            new_end = max(current_end, seg.end_sec)  # Handle overlaps
            actual_duration = new_end - current_start
            
            # Double-check that we don't exceed max_duration after merging
            if actual_duration <= max_duration:
                current_end = new_end
                scores.append(seg.score)
                if seg.top_actions:
                    actions_list.append(seg.top_actions)
                logger.debug(f"    ✓ Merged into current segment (new duration: {actual_duration:.1f}s)")
            else:
                # This merge would exceed max_duration, so save current and start new
                logger.debug(f"    ✗ Merge would exceed max_duration ({actual_duration:.1f}s > {max_duration:.1f}s), saving current segment")
                # Save current merged segment (same logic as else block below)
                avg_score = sum(scores) / len(scores)
                is_high_score = avg_score >= 0.3
                current_dur = current_end - current_start
                
                if min_duration >= 20.0:
                    min_threshold = min_duration * 0.2
                else:
                    min_threshold = min_duration * 0.5
                
                if current_dur >= min_duration or (current_dur >= min_threshold and is_high_score):
                    top_actions = None
                    if actions_list:
                        all_actions = {}
                        for actions in actions_list:
                            for action, conf in actions[:1]:
                                if action not in all_actions:
                                    all_actions[action] = []
                                all_actions[action].append(conf)
                        action_scores = [(action, sum(confs)/len(confs)) for action, confs in all_actions.items()]
                        action_scores.sort(key=lambda x: x[1], reverse=True)
                        top_actions = action_scores[:3]
                    
                    description = None
                    if top_actions:
                        if len(top_actions) == 1:
                            description = f"Scene showing {top_actions[0][0]}"
                        else:
                            actions_str = ", ".join([a[0] for a in top_actions[:2]])
                            description = f"Scene showing {actions_str}"
                    
                    merged.append(VideoSegment(
                        start_sec=current_start,
                        end_sec=current_end,
                        score=avg_score,
                        window_idx=-1,
                        description=description,
                        top_actions=top_actions
                    ))
                    logger.debug(f"    ✓ Created merged segment: {current_start:.1f}-{current_end:.1f}s ({current_dur:.1f}s, score: {avg_score:.3f})")
                
                # Start new segment with current segment
                current_start = seg.start_sec
                current_end = seg.end_sec
                scores = [seg.score]
                actions_list = [seg.top_actions] if seg.top_actions else []
        else:
            # Save current merged segment
            # For long-form highlights (30s-5min), be more lenient with minimum
            avg_score = sum(scores) / len(scores)
            is_high_score = avg_score >= 0.3  # Slightly lower threshold for long clips
            current_dur = current_end - current_start
            
            # For long-form highlights (30s-5min), be more lenient
            # Allow clips down to 50% of minimum if highly scored
            # For very long form (30s+), be even more lenient - allow 20% of minimum
            if min_duration >= 20.0:  # Long-form mode (30s-5min)
                min_threshold = min_duration * 0.2  # 20% of minimum (e.g., 6s for 30s min)
            else:  # Short-form mode
                min_threshold = min_duration * 0.5
            
            logger.debug(f"    Evaluating segment: duration={current_dur:.1f}s, min={min_duration:.1f}s, threshold={min_threshold:.1f}s, score={avg_score:.3f}, high_score={is_high_score}")
            
            if current_dur >= min_duration or (current_dur >= min_threshold and is_high_score):
                # Get most common/highest confidence actions
                top_actions = None
                if actions_list:
                    # Flatten and get most confident actions
                    all_actions = {}
                    for actions in actions_list:
                        for action, conf in actions[:1]:  # Take top action from each
                            if action not in all_actions:
                                all_actions[action] = []
                            all_actions[action].append(conf)
                    # Get top 3 by average confidence
                    action_scores = [(action, sum(confs)/len(confs)) for action, confs in all_actions.items()]
                    action_scores.sort(key=lambda x: x[1], reverse=True)
                    top_actions = action_scores[:3]
                
                # Create description from top actions
                description = None
                if top_actions:
                    if len(top_actions) == 1:
                        description = f"Scene showing {top_actions[0][0]}"
                    else:
                        actions_str = ", ".join([a[0] for a in top_actions[:2]])
                        description = f"Scene showing {actions_str}"
                
                merged.append(VideoSegment(
                    start_sec=current_start,
                    end_sec=current_end,
                    score=avg_score,
                    window_idx=-1,  # Merged segment
                    description=description,
                    top_actions=top_actions
                ))
                logger.debug(f"    ✓ Created merged segment: {current_start:.1f}-{current_end:.1f}s ({current_dur:.1f}s, score: {avg_score:.3f})")
            else:
                logger.debug(f"    ✗ Skipped segment {current_start:.1f}-{current_end:.1f}s (duration {current_dur:.1f}s < min {min_duration:.1f}s, score {avg_score:.3f} not high enough)")
            
            # Start new segment
            current_start = seg.start_sec
            current_end = seg.end_sec
            scores = [seg.score]
            actions_list = [seg.top_actions] if seg.top_actions else []
    
    # Don't forget the last segment
    avg_score = sum(scores) / len(scores)
    is_high_score = avg_score >= 0.3
    current_dur = current_end - current_start
    
    # CRITICAL: Enforce max_duration as a hard cap for the final segment
    # If segment exceeds max_duration, split it into multiple segments
    if current_dur > max_duration:
        logger.warning(f"  Final segment exceeds max_duration ({current_dur:.1f}s > {max_duration:.1f}s), splitting into multiple segments")
        
        # Split into multiple max_duration segments
        num_splits = int(current_dur / max_duration) + (1 if current_dur % max_duration > min_duration else 0)
        logger.info(f"  Splitting final segment into {num_splits} segments of max {max_duration:.1f}s each")
        
        for split_idx in range(num_splits):
            split_start = current_start + (split_idx * max_duration)
            split_end = min(split_start + max_duration, current_end)
            split_dur = split_end - split_start
            
            # Only create segment if it meets minimum duration
            if split_dur >= min_duration or (split_dur >= min_duration * 0.2 and is_high_score):
                top_actions = None
                if actions_list:
                    all_actions = {}
                    for actions in actions_list:
                        for action, conf in actions[:1]:
                            if action not in all_actions:
                                all_actions[action] = []
                            all_actions[action].append(conf)
                    action_scores = [(action, sum(confs)/len(confs)) for action, confs in all_actions.items()]
                    action_scores.sort(key=lambda x: x[1], reverse=True)
                    top_actions = action_scores[:3]
                
                description = None
                if top_actions:
                    if len(top_actions) == 1:
                        description = f"Scene showing {top_actions[0][0]}"
                    else:
                        actions_str = ", ".join([a[0] for a in top_actions[:2]])
                        description = f"Scene showing {actions_str}"
                
                merged.append(VideoSegment(
                    start_sec=split_start,
                    end_sec=split_end,
                    score=avg_score,
                    window_idx=-1,
                    description=description,
                    top_actions=top_actions
                ))
                logger.debug(f"    ✓ Created split segment {split_idx+1}/{num_splits}: {split_start:.1f}-{split_end:.1f}s ({split_dur:.1f}s, score: {avg_score:.3f})")
    else:
        # Segment is within max_duration, create normally
        # Same lenient logic for the final segment
        if min_duration >= 20.0:  # Long-form mode (30s-5min)
            min_threshold = min_duration * 0.2  # 20% of minimum (e.g., 6s for 30s min)
        else:  # Short-form mode
            min_threshold = min_duration * 0.5
        
        logger.debug(f"  Final segment evaluation: duration={current_dur:.1f}s, min={min_duration:.1f}s, threshold={min_threshold:.1f}s, score={avg_score:.3f}, high_score={is_high_score}")
        
        if current_dur >= min_duration or (current_dur >= min_threshold and is_high_score):
            avg_score = sum(scores) / len(scores)
            top_actions = None
            if actions_list:
                all_actions = {}
                for actions in actions_list:
                    for action, conf in actions[:1]:
                        if action not in all_actions:
                            all_actions[action] = []
                        all_actions[action].append(conf)
                action_scores = [(action, sum(confs)/len(confs)) for action, confs in all_actions.items()]
                action_scores.sort(key=lambda x: x[1], reverse=True)
                top_actions = action_scores[:3]
            
            description = None
            if top_actions:
                if len(top_actions) == 1:
                    description = f"Scene showing {top_actions[0][0]}"
                else:
                    actions_str = ", ".join([a[0] for a in top_actions[:2]])
                    description = f"Scene showing {actions_str}"
            
            merged.append(VideoSegment(
                start_sec=current_start,
                end_sec=current_end,
                score=avg_score,
                window_idx=-1,
                description=description,
                top_actions=top_actions
            ))
            logger.debug(f"    ✓ Created final merged segment: {current_start:.1f}-{current_end:.1f}s ({current_dur:.1f}s, score: {avg_score:.3f})")
        else:
            logger.debug(f"    ✗ Skipped final segment {current_start:.1f}-{current_end:.1f}s (duration {current_dur:.1f}s < min {min_duration:.1f}s, score {avg_score:.3f} not high enough)")
    
    logger.debug(f"Merge complete: created {len(merged)} segments from {len(sorted_segments)} candidates")
    
    # If we have zero merged segments but had input segments, be VERY lenient and create at least one
    if len(merged) == 0 and len(sorted_segments) > 0:
        logger.warning(f"No segments met duration requirements. Creating best-effort merged segment from all {len(sorted_segments)} candidates.")
        
        # Create one large segment spanning all candidates
        all_start = min(s.start_sec for s in sorted_segments)
        all_end = max(s.end_sec for s in sorted_segments)
        all_scores = [s.score for s in sorted_segments]
        avg_score = sum(all_scores) / len(all_scores)
        fallback_duration = all_end - all_start
        
        # Collect all actions
        all_actions = {}
        for seg in sorted_segments:
            if seg.top_actions:
                for action, conf in seg.top_actions[:1]:
                    if action not in all_actions:
                        all_actions[action] = []
                    all_actions[action].append(conf)
        
        top_actions = None
        if all_actions:
            action_scores = [(action, sum(confs)/len(confs)) for action, confs in all_actions.items()]
            action_scores.sort(key=lambda x: x[1], reverse=True)
            top_actions = action_scores[:3]
        
        description = None
        if top_actions:
            if len(top_actions) == 1:
                description = f"Scene showing {top_actions[0][0]}"
            else:
                actions_str = ", ".join([a[0] for a in top_actions[:2]])
                description = f"Scene showing {actions_str}"
        
        logger.warning(f"Fallback segment would be: {all_start:.1f}-{all_end:.1f}s (duration: {fallback_duration:.1f}s, score: {avg_score:.3f})")
        
        # CRITICAL: Check if fallback segment exceeds max_duration and split if necessary
        if fallback_duration > max_duration:
            logger.warning(f"Fallback segment exceeds max_duration ({fallback_duration:.1f}s > {max_duration:.1f}s), splitting into multiple segments")
            
            # Split into multiple max_duration segments
            num_splits = int(np.ceil(fallback_duration / max_duration))
            logger.info(f"Splitting fallback segment into {num_splits} segments of max {max_duration:.1f}s each")
            
            for split_idx in range(num_splits):
                split_start = all_start + (split_idx * max_duration)
                split_end = min(split_start + max_duration, all_end)
                split_dur = split_end - split_start
                
                # Create segment (no minimum duration check for fallback splits)
                merged.append(VideoSegment(
                    start_sec=split_start,
                    end_sec=split_end,
                    score=avg_score,
                    window_idx=-1,
                    description=description,
                    top_actions=top_actions
                ))
                logger.warning(f"Created fallback split {split_idx+1}/{num_splits}: {split_start:.1f}-{split_end:.1f}s (duration: {split_dur:.1f}s, score: {avg_score:.3f})")
        else:
            # Fallback segment fits within max_duration, create as-is
            merged.append(VideoSegment(
                start_sec=all_start,
                end_sec=all_end,
                score=avg_score,
                window_idx=-1,
                description=description,
                top_actions=top_actions
            ))
            logger.warning(f"Created fallback segment: {all_start:.1f}-{all_end:.1f}s (duration: {fallback_duration:.1f}s, score: {avg_score:.3f})")
    
    return merged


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
    target_total_sec: float,
    use_dynamic_merging: bool = True,
    score_threshold: float = 0.10,
    min_clip_duration: float = 3.0,
    max_clip_duration: float = 20.0,
    merge_gap_threshold: float = 2.0
) -> List[VideoSegment]:
    """
    Select final segments using NMS and constraints with optional dynamic merging
    
    Args:
        scored_segments: List of segments with scores
        nms_iou: IoU threshold for temporal NMS
        top_n: Maximum number of segments to keep
        target_total_sec: Target total duration
        use_dynamic_merging: Whether to merge consecutive high-scoring segments
        score_threshold: Minimum score threshold for segment selection
        min_clip_duration: Minimum duration for merged clips (used when use_dynamic_merging=True)
        max_clip_duration: Maximum duration for merged clips (used when use_dynamic_merging=True)
        merge_gap_threshold: Maximum gap between segments to merge (used when use_dynamic_merging=True)
        
    Returns:
        List of selected segments
    """
    # Filter by score threshold first (lowered to capture more important moments)
    high_score_segments = [s for s in scored_segments if s.score >= score_threshold]
    
    if not high_score_segments:
        # If no segments meet threshold, take top scoring ones anyway
        high_score_segments = sorted(scored_segments, key=lambda s: s.score, reverse=True)[:top_n * 2]
    
    # Sort by score descending
    sorted_segments = sorted(high_score_segments, key=lambda s: s.score, reverse=True)
    
    # Apply temporal NMS
    nms_segments = temporal_nms(sorted_segments, nms_iou)
    
    if use_dynamic_merging:
        # Merge consecutive segments for dynamic-length highlights
        # For long-form highlights (30s-5min), we need many more candidates to merge into longer clips
        multiplier = 10 if min_clip_duration >= 20.0 else 4
        candidate_segments = nms_segments[:top_n * multiplier]
        
        logger.info(f"Merging {len(candidate_segments)} candidate segments with params: gap={merge_gap_threshold}s, min={min_clip_duration}s, max={max_clip_duration}s")
        
        merged_segments = merge_consecutive_segments(
            candidate_segments,
            max_gap_sec=merge_gap_threshold,
            min_duration=min_clip_duration,
            max_duration=max_clip_duration
        )
        
        logger.info(f"After merging: {len(merged_segments)} dynamic segments created")
        for i, seg in enumerate(merged_segments[:5]):  # Log first 5
            logger.info(f"  Dynamic segment {i+1}: {seg.start_sec:.1f}-{seg.end_sec:.1f}s (duration: {seg.duration:.1f}s, score: {seg.score:.3f})")
        
        # Sort merged segments by score
        merged_segments.sort(key=lambda s: s.score, reverse=True)
        
        # Select top segments
        selected = []
        total_duration = 0.0
        
        for i, segment in enumerate(merged_segments):
            if len(selected) >= top_n:
                break
            
            # CRITICAL: Enforce max_clip_duration even for single segments
            # This prevents clips longer than 5 minutes from being included
            if segment.duration > max_clip_duration:
                logger.warning(f"Skipping segment {i+1} (duration: {segment.duration:.1f}s) - exceeds max_clip_duration ({max_clip_duration:.1f}s)")
                continue
            
            # Special handling for fallback segments (when we only have 1 merged segment)
            # If this is the only segment available, include it regardless of target_total_sec
            is_only_segment = len(merged_segments) == 1
            
            # Allow overage to ensure important clips aren't excluded
            # Skip duration check if this is the only segment (fallback case)
            if not is_only_segment and total_duration + segment.duration > target_total_sec * 2.0:  # Increased to 100% overage
                logger.debug(f"Skipping segment {i+1} (duration: {segment.duration:.1f}s) - would exceed target duration")
                break
            
            selected.append(segment)
            total_duration += segment.duration
            
            if is_only_segment:
                logger.info(f"Including only available segment (fallback) with duration {segment.duration:.1f}s")
        
        logger.info(f"Selected {len(selected)} final segments with total duration {total_duration:.1f}s")
        
        # Sort by time for output
        selected.sort(key=lambda s: s.start_sec)
        
    else:
        # Original behavior: fixed-size segments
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
                
                # Predict score and get action predictions
                score, top_actions = predict_score(model, clip_tensor, config, device)
                
                # Free clip tensor immediately
                del clip_tensor
                
                # Create segment with action predictions
                segment = VideoSegment(
                    start_sec=start_sec,
                    end_sec=end_sec,
                    score=score,
                    window_idx=i,
                    top_actions=top_actions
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
        
        # Select segments with dynamic merging based on config
        logger.info(f"\nSegment selection config: dynamic={config.use_dynamic_clips}, min={config.min_clip_duration}s, max={config.max_clip_duration}s, gap={config.merge_gap_threshold}s")
        
        # Lower score threshold for longer highlights to ensure we get enough content
        # For 30s-5min clips, we need to be more inclusive
        score_threshold = 0.08 if config.min_clip_duration >= 20.0 else 0.12
        
        selected_segments = select_segments(
            scored_segments,
            config.nms_iou_threshold,
            config.top_n,
            config.target_total_sec,
            use_dynamic_merging=config.use_dynamic_clips,
            score_threshold=score_threshold,
            min_clip_duration=config.min_clip_duration,
            max_clip_duration=config.max_clip_duration,
            merge_gap_threshold=config.merge_gap_threshold
        )
        
        logger.info(f"\n{'='*60}")
        logger.info(f"FINAL HIGHLIGHT CLIPS: {len(selected_segments)} dynamic segments")
        logger.info(f"{'='*60}")
        for i, seg in enumerate(selected_segments, 1):
            logger.info(f"Clip {i}: {seg.start_sec:.1f}-{seg.end_sec:.1f}s (Duration: {seg.duration:.1f}s, Score: {seg.score:.3f})")
            logger.info(f"       {seg.description}")
        logger.info(f"{'='*60}\n")
        
        job.num_segments = len(selected_segments)
        job.segments = selected_segments  # Store segment details with descriptions
        job.progress = 80
        
        # Extract time ranges
        time_ranges = [(s.start_sec, s.end_sec) for s in selected_segments]
        
        # Check if we have segments to process
        if not time_ranges:
            raise ValueError("No highlight segments found. Please adjust selection parameters or try a different video.")
        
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