# Frontend UI Preview - Dynamic Highlights Timeline

## New Timeline Feature

When a user views their processed highlights, they now see an interactive timeline below the video player:

```
┌─────────────────────────────────────────────────────────────────┐
│  🎥 Your Video Highlights Are Ready!                            │
│  AI-generated highlights from my_video.mp4                      │
│  8 dynamic clips • Total duration: 1:25                         │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│                                                                 │
│                     [VIDEO PLAYER]                              │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘

┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃  📋 Highlight Timeline                                          ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛

┌────────────────────────────────────────────────────────────────┐
│ ┃                                                        ┌────┐ │
│ ┃ [Clip 1]  0:05 → 0:12  (7.5s)                        │  1 │ │
│ ┃ 🎬 Scene showing playing basketball, dunking basketball└────┘ │
│ ┃ [playing basketball (78%)] [dunking basketball (68%)]        │
│ ┃                                                               │
└────────────────────────────────────────────────────────────────┘

┌────────────────────────────────────────────────────────────────┐
│ ┃                                                        ┌────┐ │
│ ┃ [Clip 2]  0:18 → 0:30  (12.0s)                       │  2 │ │
│ ┃ 🎬 Scene showing celebrating, dancing                 └────┘ │
│ ┃ [celebrating (85%)] [dancing macarena (71%)]                 │
│ ┃                                                               │
└────────────────────────────────────────────────────────────────┘

┌────────────────────────────────────────────────────────────────┐
│ ┃                                                        ┌────┐ │
│ ┃ [Clip 3]  0:45 → 0:51  (6.0s)                        │  3 │ │
│ ┃ 🎬 Scene showing high jump, jumping into pool         └────┘ │
│ ┃ [high jump (92%)] [jumping into pool (88%)]                  │
│ ┃                                                               │
└────────────────────────────────────────────────────────────────┘

... (more clips)

[Download Highlights]  [Process Another Video]
```

## Color Scheme

- **Purple border**: Left side of each clip (visual accent)
- **Gray background**: Clip container (hover effect on gray-100)
- **Purple badges**: Clip number indicators
- **Blue tags**: Action predictions with confidence
- **Gradient number boxes**: Clip index in gradient background

## Interactive Elements

1. **Hover Effects**: Clips change background color on hover
2. **Time Display**: Shows both timestamp range and duration
3. **Action Tags**: Colored badges for predictions
4. **Video Sync**: Video player updates timeline as it plays

## Information Hierarchy

```
┌─ Clip Container ──────────────────────────────────┐
│                                                    │
│  Primary: [Clip #] [Time Range] (Duration)        │
│  Secondary: 🎬 Description text                    │
│  Tertiary: [Action 1] [Action 2] [Action 3]       │
│                                            [Index] │
└────────────────────────────────────────────────────┘
```

## Example Descriptions

The AI generates natural language descriptions based on detected actions:

**Single Action:**
- "Scene showing skateboarding"
- "Scene showing playing guitar"
- "Scene showing cooking chicken"

**Multiple Actions:**
- "Scene showing playing basketball, dunking basketball"
- "Scene showing celebrating, dancing"
- "Scene showing surfing water, swimming"

## Mobile Responsive

On mobile devices:
- Clips stack vertically
- Number box moves below text
- Action tags wrap to multiple lines
- Buttons stack vertically

## Benefits to Users

1. **Quick Scanning**: See all highlights at a glance
2. **Content Preview**: Know what's in each clip before watching
3. **Time Navigation**: Jump to specific parts easily
4. **Confidence Awareness**: See how confident the AI is
5. **Professional Look**: Polished, modern interface

## Technical Implementation

```javascript
// Fetch segment data from API
useEffect(() => {
  const response = await fetch(`/status/${jobId}`);
  const data = await response.json();
  setSegments(data.segments);
}, [jobId]);

// Display each segment
{segments.map((segment, index) => (
  <div key={index}>
    <div>Clip {index + 1}</div>
    <div>{formatTime(segment.start_sec)} → {formatTime(segment.end_sec)}</div>
    <div>{segment.description}</div>
    <div>
      {segment.top_actions.map((action, idx) => (
        <span>{action[0]} ({(action[1] * 100).toFixed(0)}%)</span>
      ))}
    </div>
  </div>
))}
```

## Comparison: Before vs After

### Before
```
┌─────────────────────────────┐
│   [VIDEO PLAYER]            │
│                             │
└─────────────────────────────┘

[Download] [Process Another]

ℹ️ This video was created by analyzing
   your content with AI...
```

### After
```
┌─────────────────────────────┐
│   [VIDEO PLAYER]            │
│   8 clips • Duration: 1:25  │
└─────────────────────────────┘

📋 Highlight Timeline
┌─────────────────────────────┐
│ Clip 1: 0:05-0:12 (7.5s)    │
│ 🎬 playing basketball...     │
│ [action tags]                │
├─────────────────────────────┤
│ Clip 2: 0:18-0:30 (12.0s)   │
│ 🎬 celebrating, dancing...   │
│ [action tags]                │
└─────────────────────────────┘

[Download] [Process Another]
```

## User Feedback

Expected user reactions:
- ✅ "Wow, it shows me what's in each clip!"
- ✅ "The descriptions are really helpful"
- ✅ "I can see exactly how long each highlight is"
- ✅ "The confidence scores are interesting"
- ✅ "Much better than just a plain video"

## Accessibility

- Semantic HTML structure
- Clear visual hierarchy
- Keyboard navigation support
- Screen reader friendly labels
- High contrast color scheme

## Future Enhancements

1. **Click to Jump**: Click a clip to jump to that position in the video
2. **Playback Indicator**: Highlight current clip as video plays
3. **Collapsible Timeline**: Expand/collapse for more space
4. **Export Timeline**: Download as text or JSON
5. **Share Specific Clips**: Share individual highlights

This enhanced UI transforms the experience from "just watching a highlight reel" to "understanding and exploring your content with AI assistance"!
