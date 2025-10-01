# Quick Start: Memory-Optimized Mode

## For M1 MacBook Pro 8GB RAM Users

### 1. Install Dependencies

```bash
cd backend
pip install -r requirements.txt
```

This includes `psutil==6.1.0` for memory monitoring.

### 2. Enable Memory Saver Mode

**Option A: Use the pre-configured MEMORY_SAVER_CONFIG**

```python
from settings import MEMORY_SAVER_CONFIG
from video_processing import process_video

process_video(job_id, video_path, jobs_dict, config=MEMORY_SAVER_CONFIG)
```

**Option B: Enable memory_saver_mode in custom config**

```python
from settings import VideoProcessingConfig

config = VideoProcessingConfig(
    memory_saver_mode=True,  # This is the key setting
    # Other parameters will be automatically optimized
)

process_video(job_id, video_path, jobs_dict, config=config)
```

### 3. Expected Results

- **Memory Usage**: ~3-4 GB peak for 10-20 min videos
- **Processing Time**: ~15-25 min for 10-min video (CPU only)
- **Output**: Highlight video successfully generated

### 4. Monitor Memory Usage

Check the logs for memory reports:

```
INFO: Initial memory usage: 856.2 MB
INFO: Processing 240 windows (use_ffmpeg=True)
INFO: Window 5/240: Memory usage: 2456.3 MB (delta: +1600.1 MB)
INFO: Window 10/240: Memory usage: 2489.7 MB (delta: +1633.5 MB)
...
INFO: Final memory: 1234.5 MB (peak delta: +378.3 MB)
```

### 5. Troubleshooting

**Still getting OOM errors?**

Try ultra-conservative settings:

```python
from settings import VideoProcessingConfig

config = VideoProcessingConfig(
    memory_saver_mode=True,
    num_frames=4,           # Reduce frames even more
    stride_sec=4.0,         # Process fewer windows
    top_n=5,                # Keep fewer segments
)
```

**Processing too slow?**

You can increase stride to process faster:

```python
config = VideoProcessingConfig(
    memory_saver_mode=True,
    stride_sec=3.0,  # Larger gaps between windows
)
```

### Configuration Summary

| Parameter | Default | Memory Saver | Ultra Conservative |
|-----------|---------|--------------|-------------------|
| num_frames | 16 | 8 | 4 |
| frame_size | 160 | 128 | 128 |
| stride_sec | 1.5 | 2.5 | 4.0 |
| torch_num_threads | 4 | 2 | 2 |
| use_ffmpeg_frame_extraction | False | True | True |
| memory_log_interval | 10 | 5 | 5 |

### API Integration

If using the FastAPI backend, you can modify `main.py` to use MEMORY_SAVER_CONFIG:

```python
from settings import MEMORY_SAVER_CONFIG

# In your processing endpoint:
process_video(job_id, video_path, jobs, config=MEMORY_SAVER_CONFIG)
```

Or expose it as an API parameter:

```python
from fastapi import Query

@app.post("/process")
async def process(
    memory_saver: bool = Query(default=False, description="Use memory-optimized mode")
):
    config = MEMORY_SAVER_CONFIG if memory_saver else DEFAULT_CONFIG
    process_video(job_id, video_path, jobs, config=config)
```

### Environment Variables

The pipeline automatically sets these when using memory saver mode:

```bash
OMP_NUM_THREADS=2
MKL_NUM_THREADS=2
```

No need to set them manually.

### Validation

To verify the setup works, run:

```python
from settings import MEMORY_SAVER_CONFIG

print(f"Memory saver enabled: {MEMORY_SAVER_CONFIG.memory_saver_mode}")
print(f"Using FFmpeg extraction: {MEMORY_SAVER_CONFIG.use_ffmpeg_frame_extraction}")
print(f"Frames per window: {MEMORY_SAVER_CONFIG.num_frames}")
print(f"Stride: {MEMORY_SAVER_CONFIG.stride_sec}s")
```

Expected output:
```
Memory saver enabled: True
Using FFmpeg extraction: True
Frames per window: 8
Stride: 2.5s
```

---

**Ready to process!** The pipeline will now safely handle 10-20 minute videos on your 8GB M1 MacBook Pro.
