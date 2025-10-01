# Memory Optimization Guide

This document describes the memory optimization improvements made to the video processing pipeline to support processing on memory-constrained devices like an M1 MacBook Pro with 8GB RAM.

## Overview

The original implementation using `EncodedVideo` with sliding windows could consume excessive memory when processing long videos (5-20 minutes). The optimized pipeline now includes:

1. **Streaming window processing** with immediate tensor cleanup
2. **Configurable memory-saver mode** with conservative defaults
3. **FFmpeg-based frame extraction** as an alternative to `EncodedVideo`
4. **Thread limiting** for PyTorch operations
5. **Real-time memory monitoring** with psutil

## Memory Optimization Features

### 1. Memory Saver Mode

Enable memory-constrained processing by using the `MEMORY_SAVER_CONFIG`:

```python
from settings import MEMORY_SAVER_CONFIG
from video_processing import process_video

# Use memory-optimized settings
process_video(job_id, video_path, jobs_dict, config=MEMORY_SAVER_CONFIG)
```

**Default Memory Saver Settings:**
- `num_frames=8` (reduced from 16)
- `frame_size=128` (reduced from 160)
- `stride_sec=2.5` (increased from 1.5)
- `device="cpu"` (forced CPU mode)
- `torch_num_threads=2` (limited threading)
- `torch_num_interop_threads=1` (limited inter-op threading)
- `use_ffmpeg_frame_extraction=True` (FFmpeg mode)
- `memory_log_interval=5` (log every 5 windows)

### 2. Custom Configuration

You can also create a custom configuration with memory_saver_mode:

```python
from settings import VideoProcessingConfig

config = VideoProcessingConfig(
    memory_saver_mode=True,  # Enables automatic optimizations
    num_frames=16,           # Will be capped to 8
    stride_sec=1.0,          # Will be increased to 2.0
    device="cuda"            # Will be forced to "cpu"
)
```

When `memory_saver_mode=True`, the config automatically applies conservative defaults that override specified values.

### 3. Streaming Window Processing

The pipeline now processes each window independently:

```
For each window:
  1. Decode/extract frames
  2. Run inference
  3. Store only the score (float)
  4. Delete tensors immediately
  5. Run gc.collect() periodically
```

This ensures that only one window's worth of frames is in memory at any time.

### 4. FFmpeg Frame Extraction

When `use_ffmpeg_frame_extraction=True`, the pipeline extracts frames using FFmpeg instead of loading the entire video with `EncodedVideo`:

**Benefits:**
- Lower peak memory usage
- No need to keep video file decoded in memory
- Per-window extraction minimizes memory footprint

**Trade-offs:**
- Slightly slower due to repeated FFmpeg calls
- More disk I/O (creates temporary frame files)

### 5. Thread Limiting

PyTorch thread counts are limited to reduce memory overhead:

```python
torch.set_num_threads(2)
torch.set_num_interop_threads(1)
os.environ['OMP_NUM_THREADS'] = '2'
os.environ['MKL_NUM_THREADS'] = '2'
```

This prevents PyTorch from spawning excessive worker threads that consume memory.

### 6. Memory Monitoring

Install `psutil` for real-time memory tracking:

```bash
pip install psutil
```

The pipeline logs memory usage every N windows (configurable via `memory_log_interval`):

```
INFO: Window 5/120: Memory usage: 2456.3 MB (delta: +234.1 MB)
INFO: Window 10/120: Memory usage: 2489.7 MB (delta: +267.5 MB)
```

## Usage Examples

### Example 1: Process with Memory Saver Config

```python
from settings import MEMORY_SAVER_CONFIG
from video_processing import process_video

process_video(
    job_id="job_123",
    video_path="/path/to/video.mp4",
    jobs_dict=jobs,
    config=MEMORY_SAVER_CONFIG
)
```

### Example 2: Custom Memory-Optimized Config

```python
from settings import VideoProcessingConfig

config = VideoProcessingConfig(
    memory_saver_mode=True,
    window_sec=4.0,
    stride_sec=3.0,
    top_n=5,
    memory_log_interval=10
)

process_video(job_id, video_path, jobs_dict, config=config)
```

### Example 3: Standard Config (High Memory Systems)

```python
from settings import DEFAULT_CONFIG

# Standard config for systems with >16GB RAM
process_video(job_id, video_path, jobs_dict, config=DEFAULT_CONFIG)
```

## Memory Usage Expectations

Based on testing configurations:

| Config Type | Est. Peak Memory | Video Length | Notes |
|-------------|------------------|--------------|-------|
| MEMORY_SAVER_CONFIG | ~3-4 GB | 10-20 min | Safe for 8GB systems |
| DEFAULT_CONFIG | ~6-8 GB | 10-20 min | Requires 16GB+ RAM |
| Custom (num_frames=8, ffmpeg) | ~2-3 GB | 10-20 min | Maximum optimization |

## Configuration Reference

### VideoProcessingConfig Parameters

**Window Parameters:**
- `window_sec` (float): Duration of each temporal window in seconds (default: 3.0)
- `stride_sec` (float): Stride between windows (default: 1.5)

**Model Parameters:**
- `model_name` (str): Model to use - "x3d_s" or "slowfast_r50" (default: "x3d_s")
- `device` (str): Device - "cuda" or "cpu" (default: "cuda")
- `num_frames` (int): Number of frames to sample per window (default: 16)
- `frame_size` (int): Input frame size (default: 160)

**Memory Optimization Parameters:**
- `memory_saver_mode` (bool): Enable conservative memory settings (default: False)
- `torch_num_threads` (int): PyTorch intra-op threads (default: 4)
- `torch_num_interop_threads` (int): PyTorch inter-op threads (default: 2)
- `memory_log_interval` (int): Log memory every N windows, 0=disabled (default: 10)
- `use_ffmpeg_frame_extraction` (bool): Use FFmpeg instead of EncodedVideo (default: False)

**Selection Parameters:**
- `top_n` (int): Number of top segments to keep (default: 10)
- `target_total_sec` (float): Target total duration of highlights (default: 60.0)
- `nms_iou_threshold` (float): IoU threshold for temporal NMS (default: 0.6)

## Troubleshooting

### Out of Memory Errors

If you still encounter OOM errors:

1. **Reduce num_frames**: Try `num_frames=4` or `num_frames=6`
2. **Increase stride_sec**: Use `stride_sec=3.0` or higher
3. **Enable FFmpeg extraction**: Set `use_ffmpeg_frame_extraction=True`
4. **Reduce top_n**: Process fewer segments (e.g., `top_n=5`)

### Slow Processing

If processing is too slow:

1. **Increase stride_sec**: Fewer windows = faster processing
2. **Use EncodedVideo**: Set `use_ffmpeg_frame_extraction=False` (if memory allows)
3. **Increase threads**: Set `torch_num_threads=4` (if memory allows)

### Memory Not Being Freed

Ensure:
1. `psutil` is installed for monitoring
2. Check `memory_log_interval > 0` to see memory trends
3. Verify garbage collection is running (automatic every N windows)

## Implementation Details

### Key Changes in `video_processing.py`

1. **Added `get_memory_usage_mb()`**: Real-time memory monitoring via psutil
2. **Added `setup_memory_optimizations()`**: Configure PyTorch thread limits and env vars
3. **Added `extract_frames_ffmpeg()`**: FFmpeg-based frame extraction
4. **Updated `sample_clip()`**: Support both EncodedVideo and FFmpeg modes
5. **Updated `predict_score()`**: Immediate tensor cleanup with `del` statements
6. **Updated `process_video()`**: 
   - Setup memory optimizations on start
   - Streaming window processing
   - Periodic `gc.collect()`
   - Memory logging
   - Proper cleanup in finally block

### Key Changes in `settings.py`

1. **Added memory optimization parameters** to `VideoProcessingConfig`
2. **Added `_apply_memory_saver_defaults()`**: Auto-apply conservative settings
3. **Added `MEMORY_SAVER_CONFIG`**: Pre-configured memory-optimized settings

## Performance Metrics

Expected processing times on M1 MacBook Pro 8GB (CPU only):

- **10-minute video**: ~15-25 minutes with MEMORY_SAVER_CONFIG
- **20-minute video**: ~30-50 minutes with MEMORY_SAVER_CONFIG

Times vary based on video resolution and complexity.

## Requirements

Updated dependencies in `requirements.txt`:

```
psutil==6.1.0  # For memory monitoring
```

Install with:
```bash
pip install -r requirements.txt
```

## Future Improvements

Potential additional optimizations:

1. **Batch processing**: Process multiple windows in mini-batches
2. **Model quantization**: Use INT8 quantized models
3. **Frame caching**: Cache decoded frames for overlapping windows
4. **Progressive loading**: Load model weights on-demand
5. **Distributed processing**: Split across multiple processes

## Summary

The memory-optimized pipeline allows processing 10-20 minute videos on an M1 MacBook Pro with 8GB RAM while staying under 4GB peak memory usage. The key is using `MEMORY_SAVER_CONFIG` or enabling `memory_saver_mode=True` in custom configurations.

For production use on memory-constrained devices, always start with `MEMORY_SAVER_CONFIG` and adjust parameters as needed based on monitoring logs.
