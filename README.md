# ClipSense - AI-Powered Video Highlight Generator

ClipSense automatically creates highlight reels from long videos using PyTorchVideo and pretrained 3D action recognition models. It analyzes video content to identify the most interesting moments and stitches them together into a concise highlight video.

## Features

- **AI-Powered Analysis**: Uses PyTorchVideo with X3D-S model (pretrained on Kinetics-400) to analyze video content
- **Dynamic Highlights**: Variable-length clips (3-20 seconds) that adapt to content boundaries
- **AI-Generated Descriptions**: Each highlight includes action descriptions and confidence scores
- **Interactive Timeline**: View all clips with timestamps, durations, and content analysis
- **Temporal Segmentation**: Sliding window approach with configurable overlap for comprehensive coverage
- **Smart Selection**: Temporal Non-Maximum Suppression (NMS) to avoid redundant segments
- **Fast Processing**: Supports both CPU and GPU processing
- **Beautiful UI**: Modern React frontend with real-time progress tracking
- **Local Storage**: All files stored locally, no cloud dependencies

## Tech Stack

- **Backend**: FastAPI (Python 3.10+)
- **Frontend**: React + Vite + Tailwind CSS
- **Video Processing**: PyTorchVideo, PyTorch, FFmpeg
- **Models**: X3D-S (default) or SlowFast-R50

## Prerequisites

- Python 3.10 or higher
- Node.js 16 or higher
- FFmpeg installed and available in PATH
- (Optional) NVIDIA GPU with CUDA support for faster processing

### Installing FFmpeg

**Ubuntu/Debian:**
```bash
sudo apt update
sudo apt install ffmpeg
```

**macOS:**
```bash
brew install ffmpeg
```

**Windows:**
Download from [ffmpeg.org](https://ffmpeg.org/download.html) and add to PATH.

## Installation & Setup

### Backend Setup

1. Navigate to the backend directory:
```bash
cd backend
```

2. Create a virtual environment:
```bash
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Start the backend server:
```bash
uvicorn main:app --reload
```

The backend will be available at `http://localhost:8000`

### Frontend Setup

1. Navigate to the frontend directory:
```bash
cd frontend
```

2. Install dependencies:
```bash
npm install
```

3. Start the development server:
```bash
npm run dev
```

The frontend will be available at `http://localhost:5173`

## Usage

1. Open the frontend in your browser (`http://localhost:5173`)
2. Upload a video file (MP4, MOV, MKV, or AVI)
3. Wait for the AI to process and analyze your video
4. Preview and download your generated highlight reel

## Configuration

Edit `backend/settings.py` to customize processing parameters:

```python
@dataclass
class VideoProcessingConfig:
    # Window parameters
    window_sec: float = 3.0          # Duration of each temporal window
    stride_sec: float = 1.5          # Stride between windows (50% overlap)
    
    # Model parameters
    model_name: str = "x3d_s"        # Model to use (x3d_s, slowfast_r50)
    device: str = "cuda"             # Device: "cuda" or "cpu"
    num_frames: int = 16             # Frames to sample per window
    
    # Dynamic clip parameters (NEW!)
    use_dynamic_clips: bool = True   # Enable variable-length clips
    min_clip_duration: float = 3.0   # Minimum clip duration in seconds
    max_clip_duration: float = 20.0  # Maximum clip duration in seconds
    merge_gap_threshold: float = 2.0 # Max gap to merge consecutive clips
    
    # Selection parameters
    top_n: int = 10                  # Number of top segments to keep
    target_total_sec: float = 60.0   # Target duration of highlights
    nms_iou_threshold: float = 0.6   # IoU threshold for temporal NMS
```

### Performance Tips

- **CPU Mode**: Set `device = "cpu"` in config if no GPU available
- **Faster Processing**: Reduce `num_frames` or increase `stride_sec`
- **Better Quality**: Decrease `stride_sec` for finer temporal resolution
- **Longer Highlights**: Increase `target_total_sec` and `top_n`

## API Endpoints

- `POST /upload` - Upload video for processing
- `GET /status/{job_id}` - Get processing status
- `GET /result/{job_id}` - Download processed highlights
- `DELETE /cleanup/{job_id}` - Clean up job files (optional)

## Project Structure

```
ClipSense/
├── backend/
│   ├── main.py                 # FastAPI application
│   ├── video_processing.py     # PyTorchVideo pipeline
│   ├── utils_ffmpeg.py         # FFmpeg utilities
│   ├── models.py               # Data models
│   ├── settings.py             # Configuration
│   ├── requirements.txt        # Python dependencies
│   ├── uploaded_videos/        # Input video storage
│   ├── processed_videos/       # Output video storage
│   └── tmp/                    # Temporary files
├── frontend/
│   ├── src/
│   │   ├── App.jsx            # Main React component
│   │   ├── components/
│   │   │   ├── UploadBox.jsx  # File upload component
│   │   │   ├── ProgressCard.jsx # Progress tracking
│   │   │   └── ResultPlayer.jsx # Video player
│   │   └── config.js          # Frontend config
│   ├── package.json           # Node dependencies
│   └── vite.config.js         # Vite configuration
└── README.md
```

## How It Works

1. **Video Upload**: User uploads a video through the web interface
2. **Temporal Segmentation**: Video is divided into overlapping windows (e.g., 3-second windows with 1.5-second stride)
3. **AI Analysis**: Each window is processed through the X3D-S model to:
   - Extract interestingness scores
   - Predict top 3 actions with confidence scores (from 400 Kinetics classes)
   - Generate content descriptions
4. **Dynamic Clip Detection**: Consecutive high-scoring windows are intelligently merged:
   - Creates variable-length clips (3-20 seconds)
   - Adapts to content boundaries
   - Aggregates action predictions
5. **Selection**: Top segments are selected using:
   - Score-based ranking with threshold filtering
   - Temporal NMS to avoid overlapping segments
   - Total duration constraints
6. **Stitching**: Selected segments are extracted and concatenated using FFmpeg
7. **Timeline Generation**: Interactive timeline with descriptions displayed in the UI

## Troubleshooting

### FFmpeg not found
- Ensure FFmpeg is installed and in your system PATH
- Test with: `ffmpeg -version`

### CUDA/GPU issues
- Set `device = "cpu"` in `backend/settings.py`
- Install CPU-only PyTorch if needed

### Out of memory
- Reduce `num_frames` in config
- Process shorter videos
- Use CPU mode for large videos

### Slow processing
- Enable GPU if available
- Increase `stride_sec` for faster (but less thorough) analysis
- Reduce video resolution before uploading

## Development

### Running Tests
```bash
cd backend
python -m pytest
```

### Building for Production
```bash
cd frontend
npm run build
```

## License

MIT License

## Acknowledgments

- PyTorchVideo team for the excellent video understanding library
- Kinetics-400 dataset for model pretraining
- FFmpeg for reliable video processing