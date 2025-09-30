"""
Chunk upload utilities for handling large video uploads
"""
import os
import shutil
import hashlib
from pathlib import Path
from typing import Optional
from datetime import datetime, timedelta

from models import ChunkUploadSession, ChunkUploadStatus
from settings import TMP_DIR, ALLOWED_EXTENSIONS, MAX_FILE_SIZE_MB


# Chunk upload configuration
DEFAULT_CHUNK_SIZE = 5 * 1024 * 1024  # 5MB chunks
SESSION_TIMEOUT_HOURS = 24  # Sessions expire after 24 hours
MAX_CHUNK_SIZE = 50 * 1024 * 1024  # Maximum 50MB per chunk


def create_upload_session(
    filename: str,
    total_size: int,
    chunk_size: int = DEFAULT_CHUNK_SIZE
) -> ChunkUploadSession:
    """
    Create a new chunk upload session
    
    Args:
        filename: Name of the file being uploaded
        total_size: Total size of the file in bytes
        chunk_size: Size of each chunk in bytes
        
    Returns:
        ChunkUploadSession object
        
    Raises:
        ValueError: If file extension not allowed or size exceeds limit
    """
    # Validate file extension
    file_ext = Path(filename).suffix.lower()
    if file_ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"Invalid file type. Allowed: {', '.join(ALLOWED_EXTENSIONS)}")
    
    # Validate file size
    file_size_mb = total_size / (1024 * 1024)
    if file_size_mb > MAX_FILE_SIZE_MB:
        raise ValueError(f"File too large. Maximum size: {MAX_FILE_SIZE_MB}MB")
    
    # Validate chunk size
    if chunk_size > MAX_CHUNK_SIZE:
        raise ValueError(f"Chunk size too large. Maximum: {MAX_CHUNK_SIZE / (1024*1024)}MB")
    
    # Generate session ID
    session_id = hashlib.sha256(f"{filename}{total_size}{datetime.utcnow()}".encode()).hexdigest()[:16]
    
    # Calculate total chunks
    total_chunks = (total_size + chunk_size - 1) // chunk_size
    
    # Create temp directory for this session
    temp_dir = os.path.join(TMP_DIR, f"chunk_upload_{session_id}")
    os.makedirs(temp_dir, exist_ok=True)
    
    # Create session
    session = ChunkUploadSession(
        session_id=session_id,
        filename=filename,
        total_size=total_size,
        chunk_size=chunk_size,
        total_chunks=total_chunks,
        received_chunks=[],
        status=ChunkUploadStatus.ACTIVE,
        created_at=datetime.utcnow(),
        file_extension=file_ext,
        temp_dir=temp_dir
    )
    
    return session


def save_chunk(
    session: ChunkUploadSession,
    chunk_index: int,
    chunk_data: bytes
) -> bool:
    """
    Save a chunk to disk
    
    Args:
        session: Upload session
        chunk_index: Index of the chunk (0-based)
        chunk_data: Chunk data
        
    Returns:
        True if chunk saved successfully
        
    Raises:
        ValueError: If chunk index invalid or already received
    """
    # Validate chunk index
    if chunk_index < 0 or chunk_index >= session.total_chunks:
        raise ValueError(f"Invalid chunk index: {chunk_index}")
    
    if chunk_index in session.received_chunks:
        raise ValueError(f"Chunk {chunk_index} already received")
    
    # Validate chunk size (last chunk can be smaller)
    expected_size = session.chunk_size
    if chunk_index == session.total_chunks - 1:
        # Last chunk
        expected_size = session.total_size - (chunk_index * session.chunk_size)
    
    if len(chunk_data) != expected_size:
        raise ValueError(f"Invalid chunk size. Expected {expected_size}, got {len(chunk_data)}")
    
    # Save chunk to file
    chunk_path = os.path.join(session.temp_dir, f"chunk_{chunk_index:06d}")
    with open(chunk_path, 'wb') as f:
        f.write(chunk_data)
    
    # Update received chunks
    session.received_chunks.append(chunk_index)
    
    return True


def assemble_chunks(
    session: ChunkUploadSession,
    output_path: str
) -> bool:
    """
    Assemble all chunks into final file
    
    Args:
        session: Upload session
        output_path: Path to save assembled file
        
    Returns:
        True if assembly successful
        
    Raises:
        ValueError: If not all chunks received
    """
    if not session.is_complete:
        missing = [i for i in range(session.total_chunks) if i not in session.received_chunks]
        raise ValueError(f"Missing chunks: {missing}")
    
    # Sort chunks by index
    session.received_chunks.sort()
    
    # Assemble file
    with open(output_path, 'wb') as output_file:
        for chunk_index in range(session.total_chunks):
            chunk_path = os.path.join(session.temp_dir, f"chunk_{chunk_index:06d}")
            with open(chunk_path, 'rb') as chunk_file:
                output_file.write(chunk_file.read())
    
    # Verify file size
    actual_size = os.path.getsize(output_path)
    if actual_size != session.total_size:
        os.remove(output_path)
        raise ValueError(f"File size mismatch. Expected {session.total_size}, got {actual_size}")
    
    return True


def cleanup_session(session: ChunkUploadSession) -> None:
    """
    Clean up temporary files for a session
    
    Args:
        session: Upload session to clean up
    """
    if os.path.exists(session.temp_dir):
        shutil.rmtree(session.temp_dir)


def is_session_expired(session: ChunkUploadSession) -> bool:
    """
    Check if a session has expired
    
    Args:
        session: Upload session
        
    Returns:
        True if session has expired
    """
    expiry_time = session.created_at + timedelta(hours=SESSION_TIMEOUT_HOURS)
    return datetime.utcnow() > expiry_time


def get_chunk_info(total_size: int, chunk_size: int = DEFAULT_CHUNK_SIZE) -> dict:
    """
    Get chunk upload information for a file
    
    Args:
        total_size: Total file size in bytes
        chunk_size: Size of each chunk
        
    Returns:
        Dictionary with chunk information
    """
    total_chunks = (total_size + chunk_size - 1) // chunk_size
    
    return {
        "chunk_size": chunk_size,
        "total_chunks": total_chunks,
        "last_chunk_size": total_size - ((total_chunks - 1) * chunk_size)
    }