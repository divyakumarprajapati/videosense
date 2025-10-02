# Long-Form Highlights Configuration (30 sec - 5 min)

**Date**: 2025-10-02  
**Branch**: `cursor/improve-highlight-generation-for-dynamic-clips-f7a2`

## Summary

Configured the highlight generation system to produce **long-form dynamic highlights** ranging from **30 seconds to 5 minutes** per clip, instead of short 3-30 second clips.

## Configuration Changes

### Default Settings (`settings.py`)

```python
# Dynamic clip parameters
use_dynamic_clips: bool = True
min_clip_duration: float = 30.0   # 30 seconds minimum
max_clip_duration: float = 300.0  # 5 minutes (300s) maximum
merge_gap_threshold: float = 10.0 # 10 second gap for merging
```

### MEMORY_SAVER_CONFIG (Active Configuration)

```python
MEMORY_SAVER_CONFIG = VideoProcessingConfig(
    # Dynamic clip parameters for long-form highlights
    use_dynamic_clips=True,
    min_clip_duration=30.0,     # 30 seconds minimum per highlight
    max_clip_duration=300.0,    # 5 minutes maximum per highlight
    merge_gap_threshold=10.0,   # 10s gap threshold for aggressive merging
    target_total_sec=600.0,     # 10 minutes total (allows multiple long clips)
    top_n=5,                    # Fewer clips since they're much longer
    
    # Processing parameters
    stride_sec=2.0,             # Analyze every 2 seconds
    window_sec=3.0,             # 3-second analysis windows
    # ... other memory optimization settings
)
```

## Processing Logic Enhancements

### 1. Adaptive Score Threshold
- **For long-form highlights** (min ≥ 20s): Score threshold = **0.08**
- **For short clips** (min < 20s): Score threshold = **0.12**
- **Rationale**: Need more content to merge into 30+ second clips

### 2. Increased Candidate Pool
- **For long-form highlights**: Takes `top_n × 10` candidates (e.g., 5 × 10 = 50 segments)
- **For short clips**: Takes `top_n × 4` candidates
- **Rationale**: Need many small windows to merge into long clips

### 3. Lenient Duration Requirements
- **Standard**: Clips must be ≥ `min_clip_duration`
- **High-score clips** (≥0.3): Can be as short as 60% of minimum for long-form (≥20s min)
- **Example**: With 30s minimum, high-scored clips can be as short as 18s

### 4. Larger Merge Gap
- **Gap threshold**: 10 seconds (up from 2-3s)
- **Rationale**: Allows merging of interesting moments that are separated by brief lulls

## Expected Results

### Output Characteristics

**Number of Clips**: Typically 3-5 long highlights (instead of 10+ short clips)

**Clip Durations**: Variable lengths between 30 seconds and 5 minutes

**Total Duration**: Approximately 10 minutes of highlights total

**Example Output**:
```
Clip 1: 0:15 → 1:47 (1m 32s) - "Scene showing playing basketball, dunking basketball, celebrating"
Clip 2: 3:22 → 6:45 (3m 23s) - "Scene showing cooking, preparing food, eating"
Clip 3: 8:10 → 9:35 (1m 25s) - "Scene showing dancing, celebrating, applauding"
Clip 4: 12:40 → 13:52 (1m 12s) - "Scene showing exercising, running, jumping"
```

### Processing Flow

1. **Window Analysis**: Analyze video in 3-second windows every 2 seconds
2. **Scoring**: Score each window using AI model (400 Kinetics actions)
3. **Filtering**: Keep windows with score ≥ 0.08
4. **NMS**: Remove overlapping windows
5. **Candidate Selection**: Take top 50 candidates (5 clips × 10 multiplier)
6. **Merging**: Combine consecutive high-scoring windows within 10 seconds
7. **Final Selection**: Select top 5 merged clips totaling ~10 minutes

## Log Output Example

```
INFO - Segment selection config: dynamic=True, min=30.0s, max=300.0s, gap=10.0s
INFO - Merging 50 candidate segments with params: gap=10.0s, min=30.0s, max=300.0s
DEBUG - Starting merge with 50 segments
DEBUG -   Merged segment at 17.5s (gap: 2.0s, new duration: 20.5s)
DEBUG -   Merged segment at 25.0s (gap: 4.5s, new duration: 28.0s)
DEBUG -   Merged segment at 35.5s (gap: 7.5s, new duration: 38.5s)
...
INFO - After merging: 8 dynamic segments created
INFO -   Dynamic segment 1: 15.0-107.5s (duration: 92.5s, score: 0.689)
INFO -   Dynamic segment 2: 202.0-405.3s (duration: 203.3s, score: 0.742)
INFO -   Dynamic segment 3: 515.0-580.2s (duration: 65.2s, score: 0.621)
...
INFO - ============================================================
INFO - FINAL HIGHLIGHT CLIPS: 5 dynamic segments
INFO - ============================================================
INFO - Clip 1: 15.0-107.5s (Duration: 92.5s, Score: 0.689)
INFO -        Scene showing playing basketball, dunking basketball, celebrating
INFO - Clip 2: 202.0-405.3s (Duration: 203.3s, Score: 0.742)
INFO -        Scene showing cooking, preparing food, eating, dining
INFO - Clip 3: 515.0-580.2s (Duration: 65.2s, Score: 0.621)
INFO -        Scene showing dancing, celebrating
...
INFO - ============================================================
```

## Comparison: Before vs After

### Before (Short Clips)
```
Configuration:
  - Min: 2.5s, Max: 25s
  - Gap: 3s
  - Target: 90s total
  
Output:
  ❌ 10-15 short clips
  ❌ Durations: 3-20 seconds each
  ❌ Choppy, disconnected highlights
```

### After (Long-Form)
```
Configuration:
  - Min: 30s, Max: 300s (5 min)
  - Gap: 10s
  - Target: 600s total (10 min)
  
Output:
  ✅ 3-5 long clips
  ✅ Durations: 30 seconds to 5 minutes each
  ✅ Coherent, story-like highlights
  ✅ Captures full scenes/sequences
```

## Use Cases

This configuration is ideal for:

- **Event highlights**: Weddings, conferences, sports games
- **Tutorial excerpts**: Cooking shows, how-to videos
- **Vlog summaries**: Travel vlogs, daily vlogs
- **Presentation highlights**: Lectures, talks
- **Documentary clips**: Key scenes from longer documentaries

## Customization

You can adjust the parameters in `backend/settings.py`:

```python
# For even longer clips (1-10 minutes):
MEMORY_SAVER_CONFIG = VideoProcessingConfig(
    min_clip_duration=60.0,      # 1 minute minimum
    max_clip_duration=600.0,     # 10 minutes maximum
    merge_gap_threshold=15.0,    # 15 second gap
    target_total_sec=1200.0,     # 20 minutes total
    top_n=3,                     # Just 3 clips
)

# For medium clips (15-120 seconds):
MEMORY_SAVER_CONFIG = VideoProcessingConfig(
    min_clip_duration=15.0,      # 15 seconds minimum
    max_clip_duration=120.0,     # 2 minutes maximum
    merge_gap_threshold=5.0,     # 5 second gap
    target_total_sec=300.0,      # 5 minutes total
    top_n=8,                     # 8 clips
)
```

## Technical Details

### Files Modified

1. **`backend/settings.py`**:
   - Updated default clip duration parameters
   - Enhanced MEMORY_SAVER_CONFIG for long-form highlights
   - Added `top_n=5` to reduce number of clips

2. **`backend/video_processing.py`**:
   - Adaptive score threshold (0.08 for long-form)
   - Dynamic candidate pool multiplier (10× for long-form)
   - Lenient duration thresholds (60% of minimum for high-score)
   - Lower high-score threshold (0.3 instead of 0.4)

### Why These Changes Work

1. **Lower Score Threshold (0.08)**: 
   - Casts wider net for content to merge
   - Essential for building 30+ second clips

2. **10× Candidate Multiplier**:
   - 50 segments (5 clips × 10) provides enough material
   - Many small windows merge into few long clips

3. **10 Second Merge Gap**:
   - Bridges brief lulls in action
   - Creates more continuous narratives

4. **60% Minimum Allowance**:
   - High-scored 18s clips can be included (30s min × 0.6)
   - Prevents loss of great content just under threshold

## Verification

✅ All syntax checks passed  
✅ Configuration verified:
  - Min clip: 30.0s
  - Max clip: 300.0s (5 minutes)
  - Merge gap: 10.0s
  - Total target: 600.0s (10 minutes)
  - Top N clips: 5

## Next Steps

1. **Test with a video**: Process a new video to see long-form highlights
2. **Check logs**: Verify clips are 30s-5min in duration
3. **Adjust if needed**: Fine-tune parameters based on your content type
4. **Monitor output**: Ensure highlights are coherent and interesting

The system is now configured to produce **professional long-form highlights** that capture extended scenes and complete sequences!
