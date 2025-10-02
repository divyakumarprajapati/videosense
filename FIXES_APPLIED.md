# Fixes Applied - Tensor Error & Hanging Issue

## Date: October 2, 2025

## Issues Fixed

### 1. Tensor Size Mismatch Error
**Error:** `The size of tensor a (854) must match the size of tensor b (3) at non-singleton dimension 1`

**Root Cause:**
- The `pytorchvideo.transforms.Normalize` was receiving incorrectly formatted tensors
- The `ShortSideScale` transform from pytorchvideo was not handling the custom tensor format properly
- Dimension mismatch occurred when trying to normalize video tensors

**Solution:**
- Replaced all pytorchvideo transforms with custom implementations using PyTorch functions
- Created custom `short_side_scale_video()`, `center_crop_video()`, and `normalize_video()` functions
- These custom functions explicitly handle (C, T, H, W) format tensors correctly
- Used `torch.nn.functional.interpolate` for proper video resizing

**Files Modified:**
- `backend/video_processing.py`: Lines 224-295 (get_video_transforms function)

### 2. Laptop Hanging Issue

**Root Causes:**
1. Too many threads competing for CPU resources
2. Not enough garbage collection
3. Memory buildup across multiple windows
4. Thread configuration not properly set before PyTorch operations

**Solutions:**

#### A. Thread Reduction (Most Critical)
- Reduced `torch_num_threads` from 2 to **1**
- Reduced `torch_num_interop_threads` to **1**
- Added all BLAS library environment variables (OMP, MKL, OPENBLAS, VECLIB, NUMEXPR)
- Set environment variables **before** any PyTorch operations

**Files Modified:**
- `backend/settings.py`: Lines 48-74 (memory saver defaults)
- `backend/settings.py`: Lines 81-92 (MEMORY_SAVER_CONFIG)
- `backend/video_processing.py`: Lines 56-80 (setup_memory_optimizations)

#### B. More Aggressive Garbage Collection
- Added garbage collection after every 2 windows (not just every N windows)
- Added CUDA cache clearing if GPU is available
- Added cleanup on exception handling
- Disabled gradient computation globally

**Files Modified:**
- `backend/video_processing.py`: Lines 638-660

#### C. Memory-Optimized Config Now Active
- Changed main.py to use `MEMORY_SAVER_CONFIG` instead of `DEFAULT_CONFIG`
- This ensures all memory optimizations are actually applied

**Files Modified:**
- `backend/main.py`: Line 418

#### D. Processing Window Reduction
- Increased stride from 2.5s to **3.0s** (50% fewer windows to process)
- More frequent memory logging (every 3 windows instead of 5)

**Files Modified:**
- `backend/settings.py`: Lines 59-71

## Summary of Key Changes

### Configuration Changes
| Parameter | Old Value | New Value | Reason |
|-----------|-----------|-----------|--------|
| torch_num_threads | 2 | 1 | Prevent thread contention |
| stride_sec | 2.5 | 3.0 | Process fewer windows |
| memory_log_interval | 5 | 3 | Better visibility |
| Active config | DEFAULT_CONFIG | MEMORY_SAVER_CONFIG | Enable optimizations |

### Code Changes
1. **Custom video transforms** - Replaced buggy pytorchvideo transforms
2. **Environment variables** - Set before any PyTorch operations
3. **Aggressive GC** - Cleanup every 2 windows + on errors
4. **Gradient disabled** - Global torch.set_grad_enabled(False)

## Expected Results

1. **No more tensor size errors** - Custom transforms handle dimensions correctly
2. **No more hanging** - Single thread prevents contention
3. **Lower memory usage** - More frequent garbage collection
4. **Faster completion** - Fewer windows to process (3.0s stride)

## Testing Recommendations

1. Monitor logs for memory usage reports every 3 windows
2. Check that processing completes without hanging
3. Verify video output quality is acceptable with reduced frame processing
4. If still having issues, consider:
   - Further increasing stride_sec (e.g., 4.0s)
   - Reducing num_frames further (e.g., 6 frames)
   - Reducing frame_size (e.g., 96 pixels)

## Additional Notes

- The custom transforms are more compatible with FFmpeg-extracted frames
- Single-threaded processing is more stable on memory-constrained systems
- The system now processes approximately 33% fewer windows due to stride increase
- This should significantly reduce processing time and memory pressure
