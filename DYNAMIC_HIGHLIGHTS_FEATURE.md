# Dynamic Highlights Feature - Implementation Summary

## Overview

The ClipSense video highlight generator has been enhanced with two major features:
1. **Dynamic-sized highlights** - Variable-length clips (3-20 seconds) based on content
2. **AI-generated descriptions** - Parallel analysis describing what's happening in each clip

## What Changed

### 1. Dynamic Clip Detection

**Before:** Fixed 3-second windows with 1.5-second stride
**After:** Dynamic clips ranging from 3-20 seconds based on content continuity

#### Implementation Details

- **Smart Merging Algorithm** (`merge_consecutive_segments`):
  - Analyzes consecutive high-scoring windows
  - Merges adjacent segments if gap ≤ 2 seconds
  - Respects minimum (3s) and maximum (20s) duration constraints
  - Aggregates action predictions across merged windows

- **Score-Based Selection**:
  - Filters segments by score threshold (default 0.25)
  - Applies temporal NMS to avoid overlapping highlights
  - Dynamically determines clip boundaries based on content

### 2. AI-Generated Descriptions

**Feature:** Each highlight now includes:
- **Description**: Natural language summary (e.g., "Scene showing playing basketball, dunking basketball")
- **Top Actions**: Top 3 predicted actions with confidence scores from Kinetics-400 model
- **Timestamps**: Start time, end time, and duration for each clip

#### Implementation Details

- **Action Classification**:
  - Uses PyTorchVideo X3D-S model (pretrained on Kinetics-400)
  - Extracts top 3 action predictions per window
  - Returns confidence scores for each prediction

- **Description Generation**:
  - Aggregates actions across merged segments
  - Creates readable descriptions from action labels
  - Handles single vs. multiple action scenarios

## Code Changes

### Backend Changes

#### 1. `backend/models.py`
- Added `description` field to `VideoSegment`
- Added `top_actions` field for action predictions
- Added `segments` list to `ProcessingJob` for detailed results
- Added `to_dict()` methods for JSON serialization

#### 2. `backend/video_processing.py`
- Added 400 Kinetics action labels (`KINETICS_LABELS`)
- Updated `predict_score()` to return action predictions
- Added `merge_consecutive_segments()` for dynamic clip merging
- Updated `select_segments()` with dynamic merging option
- Updated `process_video()` to store segment details with descriptions

#### 3. `backend/settings.py`
- Added dynamic clip configuration:
  - `use_dynamic_clips`: Enable/disable feature
  - `min_clip_duration`: Minimum clip length (3s)
  - `max_clip_duration`: Maximum clip length (20s)
  - `merge_gap_threshold`: Max gap for merging (2s)

### Frontend Changes

#### `frontend/src/components/ResultPlayer.jsx`
- Added segment data fetching from API
- Created interactive timeline UI showing:
  - Clip number and duration
  - Timestamp range
  - AI-generated description
  - Top predicted actions with confidence
- Added visual clip indicators with gradient backgrounds
- Updated info text to reflect new features

## Usage

### For Users

The system now automatically:
1. Detects important moments in your video
2. Creates clips of varying lengths (3-20 seconds) based on content
3. Generates descriptions for each highlight
4. Displays an interactive timeline with all clip details

### For Developers

#### Configuration Example

```python
from settings import VideoProcessingConfig

config = VideoProcessingConfig(
    use_dynamic_clips=True,      # Enable dynamic clips
    min_clip_duration=3.0,       # Min 3 seconds
    max_clip_duration=20.0,      # Max 20 seconds
    merge_gap_threshold=2.0,     # Merge if gap ≤ 2s
    score_threshold=0.25,        # Min score for selection
    top_n=10,                    # Max number of clips
    target_total_sec=60.0        # Target total duration
)
```

#### API Response Format

```json
{
  "job_id": "...",
  "status": "done",
  "progress": 100,
  "segments": [
    {
      "start_sec": 5.0,
      "end_sec": 12.5,
      "duration": 7.5,
      "score": 0.89,
      "description": "Scene showing playing basketball, dunking basketball",
      "top_actions": [
        ["playing basketball", 0.78],
        ["dunking basketball", 0.68],
        ["dribbling basketball", 0.45]
      ]
    },
    ...
  ]
}
```

## Benefits

### 1. Better Content Representation
- Clips naturally follow content boundaries
- Important scenes aren't cut off prematurely
- Less interesting moments are shortened or skipped

### 2. Enhanced User Understanding
- Descriptions help users quickly identify relevant clips
- Action predictions provide context
- Timeline makes navigation easier

### 3. Improved Engagement
- Dynamic pacing feels more natural
- Viewers can quickly scan descriptions
- Professional-looking output with analysis

## Technical Details

### Algorithm Flow

1. **Window Analysis**:
   - Process 3-second windows with 1.5s stride (original)
   - Each window gets AI score + top 3 action predictions

2. **Dynamic Merging**:
   - Sort windows by time
   - Merge consecutive high-scoring windows if:
     - Gap ≤ 2 seconds
     - Combined duration ≤ 20 seconds
   - Aggregate action predictions across merged windows

3. **Description Generation**:
   - Extract most common actions from merged segment
   - Format as natural language description
   - Include top 3 actions with confidence scores

4. **Selection & Ranking**:
   - Apply score threshold filtering
   - Use temporal NMS for diversity
   - Select top N segments by score
   - Respect total duration constraint

### Performance Considerations

- No significant performance impact (same number of windows analyzed)
- Merging happens post-analysis (minimal overhead)
- Frontend fetches segment data once after processing

## Future Enhancements

Potential improvements:
1. **Scene Boundary Detection**: Use optical flow or frame difference for better boundaries
2. **Multi-label Descriptions**: Combine multiple actions more intelligently
3. **Custom Action Categories**: Allow users to specify types of content to highlight
4. **Clickable Timeline**: Jump to specific clips in the video player
5. **Export Descriptions**: Download clip descriptions as SRT/VTT subtitles

## Testing

To test the new features:

1. Upload a video with varied content (sports, activities, etc.)
2. Wait for processing to complete
3. View the result page with timeline
4. Verify:
   - Clips have varying durations
   - Descriptions match video content
   - Action predictions are relevant
   - Timeline displays correctly

## Troubleshooting

### No Descriptions Showing
- Check that `segments` field is populated in API response
- Verify frontend is fetching `/status/{job_id}` successfully
- Check browser console for errors

### Clips Too Short/Long
- Adjust `min_clip_duration` and `max_clip_duration` in settings
- Modify `merge_gap_threshold` to control merging aggressiveness

### Inaccurate Descriptions
- Kinetics-400 model works best with clear action content
- Consider adjusting `score_threshold` to filter low-confidence clips
- Model may not recognize domain-specific actions

## Conclusion

The dynamic highlights feature significantly improves the video summarization experience by:
- Creating more natural, content-aware clips
- Providing AI-generated analysis in parallel
- Enhancing user understanding through descriptions
- Maintaining performance while adding value

The implementation is backward-compatible and can be toggled via configuration.
