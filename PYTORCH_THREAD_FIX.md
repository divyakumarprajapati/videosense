# PyTorch Thread Initialization Fix

## Problem

When uploading a second video for processing, the application was throwing the following error:

```
2025-10-02 16:43:20,232 - video_processing - ERROR - Processing failed for job 44c470e8-38a7-4c79-8d6e-e798bc42933b: 
Error: cannot set number of interop threads after parallel work has started or set_num_interop_threads called
```

## Root Cause

The issue occurred because:

1. `torch.set_num_interop_threads()` was being called inside `setup_memory_optimizations()` 
2. This function was invoked at the start of each video processing job in `process_video()`
3. PyTorch only allows setting thread configuration **once** before any parallel operations begin
4. When processing a second video, PyTorch had already been initialized and possibly executed parallel operations, causing the error

## Solution

The fix involves ensuring PyTorch thread settings are initialized only once at application startup:

### Changes Made

#### 1. `/workspace/backend/video_processing.py`

**Added global flag to track initialization:**
```python
# Track if PyTorch settings have been initialized
_PYTORCH_INITIALIZED = False
```

**Created new `initialize_pytorch()` function:**
```python
def initialize_pytorch(config: VideoProcessingConfig) -> None:
    """
    Initialize PyTorch settings at application startup.
    This must be called before any video processing occurs.
    """
    global _PYTORCH_INITIALIZED
    
    if _PYTORCH_INITIALIZED:
        logger.warning("PyTorch already initialized, skipping re-initialization")
        return
    
    # Set environment variables FIRST
    os.environ['OMP_NUM_THREADS'] = str(config.torch_num_threads)
    os.environ['MKL_NUM_THREADS'] = str(config.torch_num_threads)
    # ... other env vars
    
    # Set PyTorch thread counts (can only be done once)
    torch.set_num_threads(config.torch_num_threads)
    torch.set_num_interop_threads(config.torch_num_interop_threads)
    
    # Disable gradient computation globally
    torch.set_grad_enabled(False)
    
    _PYTORCH_INITIALIZED = True
```

**Updated `setup_memory_optimizations()` to be safe for multiple calls:**
```python
def setup_memory_optimizations(config: VideoProcessingConfig) -> None:
    """
    Configure PyTorch and system settings for memory efficiency.
    Safe to call multiple times - will only initialize PyTorch once.
    """
    # Initialize PyTorch if not already done
    if not _PYTORCH_INITIALIZED:
        initialize_pytorch(config)
```

#### 2. `/workspace/backend/main.py`

**Added import:**
```python
from video_processing import process_video, initialize_pytorch
```

**Modified application startup to initialize PyTorch early:**
```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Validate environment on startup"""
    if not validate_ffmpeg_installation():
        logger.error("FFmpeg not found! Please install FFmpeg and FFprobe.")
        raise RuntimeError("FFmpeg is required but not installed")
    
    # Initialize PyTorch settings early to avoid issues with multiple video processing
    logger.info("Initializing PyTorch settings...")
    initialize_pytorch(MEMORY_SAVER_CONFIG)
    
    logger.info("ClipSense backend started successfully")
    yield
```

## Benefits

1. **Prevents the error**: Thread settings are only configured once at startup
2. **Thread-safe**: Uses a global flag to ensure initialization happens only once
3. **Backwards compatible**: `setup_memory_optimizations()` still works and will initialize if needed
4. **Clean separation**: Startup initialization is clearly separated from per-job processing

## Testing

To verify the fix works:

1. Start the application (PyTorch will be initialized during startup)
2. Upload and process a first video successfully
3. Upload and process a second video - should work without the thread configuration error
4. Continue processing multiple videos - all should work correctly

## Key Takeaway

PyTorch's `torch.set_num_threads()` and `torch.set_num_interop_threads()` can only be called once per process, and must be set before any parallel operations begin. For web applications that process multiple requests, these settings should be configured at application startup, not per-request.
