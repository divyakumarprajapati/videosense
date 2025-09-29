"""
ClipSense Backend - FastAPI application for video highlight generation
"""
__all__ = ["__version__", "app"]
__version__ = "1.0.0"

import os
import uuid
import asyncio
import logging
from pathlib import Path
from typing import Dict
from contextlib import asynccontextmanager

from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# Import compatibility patch before pytorchvideo
import torchvision_compat

from models import ProcessingJob, JobStatus
from settings import (
    ALLOWED_EXTENSIONS,
    MAX_FILE_SIZE_MB,
    UPLOAD_DIR,
    PROCESSED_DIR,
    TMP_DIR,
    CORS_ORIGINS,
    DEFAULT_CONFIG
)
from video_processing import process_video
from utils_ffmpeg import validate_ffmpeg_installation


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Create directories
for dir_path in [UPLOAD_DIR, PROCESSED_DIR, TMP_DIR]:
    os.makedirs(dir_path, exist_ok=True)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Validate environment on startup"""
    if not validate_ffmpeg_installation():
        logger.error("FFmpeg not found! Please install FFmpeg and FFprobe.")
        raise RuntimeError("FFmpeg is required but not installed")
    
    logger.info("ClipSense backend started successfully")
    yield

# Initialize FastAPI app
app = FastAPI(
    title="ClipSense API",
    description="Video highlight generation using PyTorchVideo",
    version="1.0.0",
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory job storage
JOBS: Dict[str, ProcessingJob] = {}


# Response models
class UploadResponse(BaseModel):
    job_id: str


class StatusResponse(BaseModel):
    job_id: str
    status: str
    progress: int
    meta: dict




@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "ClipSense API",
        "version": "1.0.0",
        "endpoints": ["/upload", "/status/{job_id}", "/result/{job_id}"]
    }


@app.post("/upload", response_model=UploadResponse)
async def upload_video(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):
    """
    Upload a video file for processing
    
    Args:
        file: Video file to process
        
    Returns:
        Job ID for tracking progress
    """
    # Validate file extension
    file_ext = Path(file.filename).suffix.lower()
    if file_ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Allowed: {', '.join(ALLOWED_EXTENSIONS)}"
        )
    
    # Generate unique job ID
    job_id = str(uuid.uuid4())
    
    # Save uploaded file
    upload_path = os.path.join(UPLOAD_DIR, f"{job_id}{file_ext}")
    
    try:
        # Read and save file
        contents = await file.read()
        
        # Check file size
        file_size_mb = len(contents) / (1024 * 1024)
        if file_size_mb > MAX_FILE_SIZE_MB:
            raise HTTPException(
                status_code=413,
                detail=f"File too large. Maximum size: {MAX_FILE_SIZE_MB}MB"
            )
        
        # Save to disk
        with open(upload_path, "wb") as f:
            f.write(contents)
        
        logger.info(f"Uploaded file saved: {upload_path}")
        
        # Create job
        job = ProcessingJob(
            job_id=job_id,
            status=JobStatus.QUEUED,
            original_path=upload_path
        )
        JOBS[job_id] = job
        
        # Start background processing
        background_tasks.add_task(
            process_video_wrapper,
            job_id,
            upload_path
        )
        
        return UploadResponse(job_id=job_id)
        
    except Exception as e:
        # Clean up on error
        if os.path.exists(upload_path):
            os.remove(upload_path)
        logger.error(f"Upload failed: {e}")
        raise HTTPException(status_code=500, detail="Upload failed")


async def process_video_wrapper(job_id: str, video_path: str):
    """
    Wrapper to run video processing in background
    
    Args:
        job_id: Job identifier
        video_path: Path to video file
    """
    try:
        # Run processing in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            None,
            process_video,
            job_id,
            video_path,
            JOBS,
            DEFAULT_CONFIG
        )
    except Exception as e:
        logger.error(f"Background processing failed for {job_id}: {e}")
        if job_id in JOBS:
            JOBS[job_id].status = JobStatus.ERROR
            JOBS[job_id].error_message = str(e)


@app.get("/status/{job_id}", response_model=StatusResponse)
async def get_status(job_id: str):
    """
    Get processing status for a job
    
    Args:
        job_id: Job identifier
        
    Returns:
        Job status and metadata
    """
    if job_id not in JOBS:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = JOBS[job_id]
    return StatusResponse(
        job_id=job.job_id,
        status=job.status.value,
        progress=job.progress,
        meta={
            "original_path": job.original_path,
            "output_path": job.output_path,
            "num_segments": job.num_segments,
            "error_message": job.error_message
        }
    )


@app.get("/result/{job_id}")
async def get_result(job_id: str):
    """
    Download the processed video result
    
    Args:
        job_id: Job identifier
        
    Returns:
        Video file response
    """
    if job_id not in JOBS:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = JOBS[job_id]
    
    if job.status != JobStatus.DONE:
        raise HTTPException(
            status_code=400,
            detail=f"Job not complete. Status: {job.status.value}"
        )
    
    if not job.output_path or not os.path.exists(job.output_path):
        raise HTTPException(status_code=404, detail="Output file not found")
    
    return FileResponse(
        job.output_path,
        media_type="video/mp4",
        filename=f"highlights_{job_id}.mp4"
    )


@app.delete("/cleanup/{job_id}")
async def cleanup_job(job_id: str):
    """
    Clean up job files (optional endpoint)
    
    Args:
        job_id: Job identifier
    """
    if job_id not in JOBS:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = JOBS[job_id]
    
    # Remove files
    for file_path in [job.original_path, job.output_path]:
        if file_path and os.path.exists(file_path):
            try:
                os.remove(file_path)
                logger.info(f"Removed file: {file_path}")
            except Exception as e:
                logger.error(f"Failed to remove {file_path}: {e}")
    
    # Remove from jobs dict
    del JOBS[job_id]
    
    return {"message": "Job cleaned up successfully"}


def serve(host='0.0.0.0', port=8000):
    """Serve the application using uvicorn"""
    import uvicorn
    uvicorn.run("main:app", host=host, port=port, reload=True)


if __name__ == "__main__":
    from settings import API_HOST, API_PORT
    
    try:
        serve(host=API_HOST, port=API_PORT)
    except KeyboardInterrupt:
        print("Server stopped.")