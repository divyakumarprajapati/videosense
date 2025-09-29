"""
Data models for ClipSense
"""
from dataclasses import dataclass
from typing import Dict, Optional, Tuple
from enum import Enum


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
    
    @property
    def duration(self) -> float:
        return self.end_sec - self.start_sec
    
    @property
    def time_range(self) -> Tuple[float, float]:
        return (self.start_sec, self.end_sec)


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
            }
        }