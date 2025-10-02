"""
FFmpeg utilities for video clipping and concatenation
"""
import os
import subprocess
import tempfile
from pathlib import Path
from typing import List, Tuple
import shutil


def get_video_duration(video_path: str) -> float:
    """
    Get video duration in seconds using ffprobe
    
    Args:
        video_path: Path to video file
        
    Returns:
        Duration in seconds
    """
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        video_path
    ]
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return float(result.stdout.strip())
    except (subprocess.CalledProcessError, ValueError) as e:
        raise RuntimeError(f"Failed to get video duration: {e}")


def trim_video_segment(
    input_path: str,
    output_path: str,
    start_sec: float,
    end_sec: float,
    copy_codec: bool = True
) -> None:
    """
    Trim a video segment using FFmpeg
    
    Args:
        input_path: Path to input video
        output_path: Path to output segment
        start_sec: Start time in seconds
        end_sec: End time in seconds
        copy_codec: If True, use codec copy (faster but less precise)
    """
    cmd = [
        "ffmpeg",
        "-y",  # Overwrite output
        "-ss", str(start_sec),
        "-to", str(end_sec),
        "-i", input_path,
    ]
    
    if copy_codec:
        cmd.extend(["-c", "copy"])
    else:
        # Re-encode for precise cuts
        cmd.extend(["-c:v", "libx264", "-preset", "fast", "-crf", "23"])
    
    cmd.append(output_path)
    
    try:
        subprocess.run(cmd, capture_output=True, check=True)
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"Failed to trim video: {e.stderr.decode()}")


def concatenate_videos(
    segment_paths: List[str],
    output_path: str,
    temp_dir: str
) -> None:
    """
    Concatenate multiple video segments using FFmpeg concat demuxer
    
    Args:
        segment_paths: List of paths to video segments
        output_path: Path to output video
        temp_dir: Directory for temporary files
    """
    if not segment_paths:
        raise ValueError("No video segments provided for concatenation")
    
    # Create concat list file
    concat_list_path = os.path.join(temp_dir, "concat_list.txt")
    
    with open(concat_list_path, "w") as f:
        for segment_path in segment_paths:
            # Use absolute paths and escape special characters
            abs_path = os.path.abspath(segment_path)
            # FFmpeg concat demuxer requires specific escaping
            escaped_path = abs_path.replace("\\", "/").replace("'", "'\\''")
            f.write(f"file '{escaped_path}'\n")
    
    cmd = [
        "ffmpeg",
        "-y",  # Overwrite output
        "-f", "concat",
        "-safe", "0",
        "-i", concat_list_path,
        "-c", "copy",  # Copy codecs for speed
        output_path
    ]
    
    try:
        subprocess.run(cmd, capture_output=True, check=True)
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"Failed to concatenate videos: {e.stderr.decode()}")


def stitch_segments(
    input_video_path: str,
    segments: List[Tuple[float, float]],
    output_path: str,
    temp_dir: str,
    cleanup: bool = True
) -> None:
    """
    Extract and stitch video segments into a single output video
    
    Args:
        input_video_path: Path to original video
        segments: List of (start_sec, end_sec) tuples
        output_path: Path to output video
        temp_dir: Directory for temporary files
        cleanup: Whether to clean up temporary files
    """
    if not segments:
        raise ValueError("No segments provided for stitching")
    
    # Create temp directory for this job
    job_temp_dir = os.path.join(temp_dir, f"stitch_{os.getpid()}")
    os.makedirs(job_temp_dir, exist_ok=True)
    
    try:
        segment_paths = []
        
        # Extract each segment
        for i, (start_sec, end_sec) in enumerate(segments):
            segment_path = os.path.join(job_temp_dir, f"segment_{i:04d}.mp4")
            trim_video_segment(
                input_video_path,
                segment_path,
                start_sec,
                end_sec,
                copy_codec=True
            )
            segment_paths.append(segment_path)
        
        # Concatenate all segments
        concatenate_videos(segment_paths, output_path, job_temp_dir)
        
    finally:
        # Cleanup temporary files
        if cleanup and os.path.exists(job_temp_dir):
            shutil.rmtree(job_temp_dir)


def validate_ffmpeg_installation() -> bool:
    """
    Check if FFmpeg and FFprobe are installed and accessible
    
    Returns:
        True if both are available, False otherwise
    """
    try:
        subprocess.run(["ffmpeg", "-version"], capture_output=True, check=True)
        subprocess.run(["ffprobe", "-version"], capture_output=True, check=True)
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False