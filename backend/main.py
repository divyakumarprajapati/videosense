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

from models import ProcessingJob, JobStatus, ChunkUploadSession, ChunkUploadStatus
from settings import (
    ALLOWED_EXTENSIONS,
    MAX_FILE_SIZE_MB,
    UPLOAD_DIR,
    PROCESSED_DIR,
    TMP_DIR,
    CORS_ORIGINS,
    DEFAULT_CONFIG,
    MEMORY_SAVER_CONFIG
)
from video_processing import process_video, initialize_pytorch
from utils_ffmpeg import validate_ffmpeg_installation
from chunk_upload import (
    create_upload_session,
    save_chunk,
    assemble_chunks,
    cleanup_session,
    is_session_expired,
    get_chunk_info
)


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
    
    # Initialize PyTorch settings early to avoid issues with multiple video processing
    logger.info("Initializing PyTorch settings...")
    initialize_pytorch(MEMORY_SAVER_CONFIG)
    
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
CHUNK_SESSIONS: Dict[str, ChunkUploadSession] = {}


# Response models
class UploadResponse(BaseModel):
    job_id: str


class ChunkInitRequest(BaseModel):
    filename: str
    total_size: int
    chunk_size: int = 5 * 1024 * 1024  # 5MB default


class ChunkInitResponse(BaseModel):
    session_id: str
    chunk_size: int
    total_chunks: int
    
    
class ChunkUploadResponse(BaseModel):
    chunk_index: int
    received_chunks: int
    total_chunks: int
    progress_percent: int


class ChunkFinalizeResponse(BaseModel):
    job_id: str
    filename: str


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
        "endpoints": [
            "/upload",
            "/chunk/init",
            "/chunk/upload/{session_id}/{chunk_index}",
            "/chunk/finalize/{session_id}",
            "/chunk/status/{session_id}",
            "/status/{job_id}",
            "/result/{job_id}"
        ]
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


@app.post("/chunk/init", response_model=ChunkInitResponse)
async def init_chunk_upload(request: ChunkInitRequest):
    """
    Initialize a chunk upload session
    
    Args:
        request: Chunk initialization request with filename, total_size, chunk_size
        
    Returns:
        Session information including session_id and chunk details
    """
    try:
        # Create upload session
        session = create_upload_session(
            filename=request.filename,
            total_size=request.total_size,
            chunk_size=request.chunk_size
        )
        
        # Store session
        CHUNK_SESSIONS[session.session_id] = session
        
        logger.info(f"Created chunk upload session {session.session_id} for {request.filename}")
        
        return ChunkInitResponse(
            session_id=session.session_id,
            chunk_size=session.chunk_size,
            total_chunks=session.total_chunks
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to create chunk session: {e}")
        raise HTTPException(status_code=500, detail="Failed to initialize upload")


@app.post("/chunk/upload/{session_id}/{chunk_index}", response_model=ChunkUploadResponse)
async def upload_chunk(
    session_id: str,
    chunk_index: int,
    file: UploadFile = File(...)
):
    """
    Upload a single chunk
    
    Args:
        session_id: Upload session ID
        chunk_index: Index of the chunk (0-based)
        file: Chunk data
        
    Returns:
        Upload progress information
    """
    # Validate session
    if session_id not in CHUNK_SESSIONS:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = CHUNK_SESSIONS[session_id]
    
    # Check if session expired
    if is_session_expired(session):
        session.status = ChunkUploadStatus.EXPIRED
        raise HTTPException(status_code=410, detail="Session expired")
    
    # Check if session already completed
    if session.status != ChunkUploadStatus.ACTIVE:
        raise HTTPException(status_code=400, detail=f"Session is {session.status.value}")
    
    try:
        # Read chunk data
        chunk_data = await file.read()
        
        # Save chunk
        save_chunk(session, chunk_index, chunk_data)
        
        logger.info(f"Saved chunk {chunk_index} for session {session_id}")
        
        return ChunkUploadResponse(
            chunk_index=chunk_index,
            received_chunks=len(session.received_chunks),
            total_chunks=session.total_chunks,
            progress_percent=session.progress_percent
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to save chunk: {e}")
        raise HTTPException(status_code=500, detail="Failed to save chunk")


@app.post("/chunk/finalize/{session_id}", response_model=ChunkFinalizeResponse)
async def finalize_chunk_upload(
    session_id: str,
    background_tasks: BackgroundTasks
):
    """
    Finalize chunk upload and start processing
    
    Args:
        session_id: Upload session ID
        
    Returns:
        Job ID for the processing task
    """
    # Validate session
    if session_id not in CHUNK_SESSIONS:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = CHUNK_SESSIONS[session_id]
    
    # Check if all chunks received
    if not session.is_complete:
        missing = [i for i in range(session.total_chunks) if i not in session.received_chunks]
        raise HTTPException(
            status_code=400,
            detail=f"Missing chunks: {missing}"
        )
    
    try:
        # Generate job ID
        job_id = str(uuid.uuid4())
        
        # Assemble chunks into final file
        final_path = os.path.join(UPLOAD_DIR, f"{job_id}{session.file_extension}")
        assemble_chunks(session, final_path)
        
        # Create processing job
        job = ProcessingJob(
            job_id=job_id,
            status=JobStatus.QUEUED,
            original_path=final_path
        )
        JOBS[job_id] = job
        
        # Start background processing
        background_tasks.add_task(
            process_video_wrapper,
            job_id,
            final_path
        )
        
        # Update session status
        session.status = ChunkUploadStatus.COMPLETED
        
        # Clean up chunks
        cleanup_session(session)
        
        logger.info(f"Finalized chunk upload for session {session_id}, job {job_id}")
        
        return ChunkFinalizeResponse(
            job_id=job_id,
            filename=session.filename
        )
        
    except Exception as e:
        logger.error(f"Failed to finalize upload: {e}")
        session.status = ChunkUploadStatus.FAILED
        raise HTTPException(status_code=500, detail="Failed to finalize upload")


@app.get("/chunk/status/{session_id}")
async def get_chunk_status(session_id: str):
    """
    Get chunk upload session status
    
    Args:
        session_id: Upload session ID
        
    Returns:
        Session status and progress information
    """
    if session_id not in CHUNK_SESSIONS:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = CHUNK_SESSIONS[session_id]
    
    # Check expiry
    if is_session_expired(session) and session.status == ChunkUploadStatus.ACTIVE:
        session.status = ChunkUploadStatus.EXPIRED
    
    return session.to_dict()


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
            MEMORY_SAVER_CONFIG  # Use memory-optimized config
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