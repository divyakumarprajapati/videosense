"""
Data models for ClipSense
"""
from dataclasses import dataclass
from typing import Dict, Optional, Tuple, List
from enum import Enum
from datetime import datetime


class JobStatus(str, Enum):
    """Job processing status"""
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    ERROR = "error"


@dataclass
class VideoSegment:
    """Represents a video segment with timing and score"""
    start_sec: float
    end_sec: float
    score: float
    window_idx: int
    description: Optional[str] = None  # AI-generated description of what's happening
    top_actions: Optional[List[Tuple[str, float]]] = None  # Top predicted actions with confidence
    
    @property
    def duration(self) -> float:
        return self.end_sec - self.start_sec
    
    @property
    def time_range(self) -> Tuple[float, float]:
        return (self.start_sec, self.end_sec)
    
    def to_dict(self) -> Dict:
        """Convert to dictionary for API response"""
        return {
            "start_sec": self.start_sec,
            "end_sec": self.end_sec,
            "duration": self.duration,
            "score": self.score,
            "description": self.description,
            "top_actions": self.top_actions
        }


@dataclass
class ProcessingJob:
    """Represents a video processing job"""
    job_id: str
    status: JobStatus
    progress: int = 0
    original_path: Optional[str] = None
    output_path: Optional[str] = None
    num_segments: Optional[int] = None
    error_message: Optional[str] = None
    segments: Optional[List[VideoSegment]] = None  # Store segment details with descriptions
    
    def to_dict(self) -> Dict:
        """Convert to dictionary for API response"""
        return {
            "job_id": self.job_id,
            "status": self.status.value,
            "progress": self.progress,
            "meta": {
                "original_path": self.original_path,
                "output_path": self.output_path,
                "num_segments": self.num_segments,
                "error_message": self.error_message
            },
            "segments": [seg.to_dict() for seg in self.segments] if self.segments else []
        }


class ChunkUploadStatus(str, Enum):
    """Chunk upload session status"""
    ACTIVE = "active"
    COMPLETED = "completed"
    EXPIRED = "expired"
    FAILED = "failed"


@dataclass
class ChunkUploadSession:
    """Represents a chunk upload session"""
    session_id: str
    filename: str
    total_size: int
    chunk_size: int
    total_chunks: int
    received_chunks: List[int]
    status: ChunkUploadStatus
    created_at: datetime
    file_extension: str
    temp_dir: str
    
    @property
    def is_complete(self) -> bool:
        """Check if all chunks have been received"""
        return len(self.received_chunks) == self.total_chunks
    
    @property
    def progress_percent(self) -> int:
        """Calculate upload progress percentage"""
        if self.total_chunks == 0:
            return 0
        return int((len(self.received_chunks) / self.total_chunks) * 100)
    
    def to_dict(self) -> Dict:
        """Convert to dictionary for API response"""
        return {
            "session_id": self.session_id,
            "filename": self.filename,
            "total_size": self.total_size,
            "chunk_size": self.chunk_size,
            "total_chunks": self.total_chunks,
            "received_chunks": len(self.received_chunks),
            "missing_chunks": [i for i in range(self.total_chunks) if i not in self.received_chunks],
            "status": self.status.value,
            "progress_percent": self.progress_percent,
            "created_at": self.created_at.isoformat()
        }