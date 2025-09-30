# Chunk Upload API Documentation

The ClipSense backend now supports chunked file uploads for large video files. This allows for more reliable uploads, progress tracking, and the ability to resume failed uploads.

## API Endpoints

### 1. Initialize Chunk Upload Session

**POST** `/chunk/init`

Initialize a new chunk upload session.

**Request Body:**
```json
{
  "filename": "video.mp4",
  "total_size": 104857600,  // File size in bytes
  "chunk_size": 5242880      // Chunk size in bytes (default: 5MB)
}
```

**Response:**
```json
{
  "session_id": "abc123...",
  "chunk_size": 5242880,
  "total_chunks": 20
}
```

### 2. Upload Chunk

**POST** `/chunk/upload/{session_id}/{chunk_index}`

Upload a single chunk of the file.

**Parameters:**
- `session_id`: The session ID from initialization
- `chunk_index`: Zero-based index of the chunk (0 to total_chunks-1)

**Request Body:**
- Form data with file field containing the chunk data

**Response:**
```json
{
  "chunk_index": 5,
  "received_chunks": 6,
  "total_chunks": 20,
  "progress_percent": 30
}
```

### 3. Check Upload Status

**GET** `/chunk/status/{session_id}`

Get the current status of a chunk upload session.

**Response:**
```json
{
  "session_id": "abc123...",
  "filename": "video.mp4",
  "total_size": 104857600,
  "chunk_size": 5242880,
  "total_chunks": 20,
  "received_chunks": 15,
  "missing_chunks": [16, 17, 18, 19],
  "status": "active",
  "progress_percent": 75,
  "created_at": "2025-09-29T20:00:00"
}
```

### 4. Finalize Upload

**POST** `/chunk/finalize/{session_id}`

Finalize the upload after all chunks have been uploaded. This assembles the chunks and starts video processing.

**Response:**
```json
{
  "job_id": "xyz789...",
  "filename": "video.mp4"
}
```

## Configuration

- **Default chunk size**: 5MB
- **Maximum chunk size**: 50MB
- **Session timeout**: 24 hours
- **Maximum file size**: Configurable (default: 500MB)

## Example Usage (Python)

```python
import os
import requests

def upload_video_chunked(file_path):
    file_size = os.path.getsize(file_path)
    filename = os.path.basename(file_path)
    chunk_size = 5 * 1024 * 1024  # 5MB
    
    # 1. Initialize session
    init_resp = requests.post('http://localhost:8000/chunk/init', json={
        'filename': filename,
        'total_size': file_size,
        'chunk_size': chunk_size
    })
    session_data = init_resp.json()
    session_id = session_data['session_id']
    total_chunks = session_data['total_chunks']
    
    # 2. Upload chunks
    with open(file_path, 'rb') as f:
        for i in range(total_chunks):
            chunk = f.read(chunk_size)
            files = {'file': chunk}
            resp = requests.post(
                f'http://localhost:8000/chunk/upload/{session_id}/{i}',
                files=files
            )
            print(f"Uploaded chunk {i+1}/{total_chunks}")
    
    # 3. Finalize upload
    finalize_resp = requests.post(
        f'http://localhost:8000/chunk/finalize/{session_id}'
    )
    job_data = finalize_resp.json()
    
    return job_data['job_id']
```

## Benefits

1. **Reliability**: If a chunk fails, only that chunk needs to be re-uploaded
2. **Progress Tracking**: Real-time progress updates during upload
3. **Resume Support**: Can query missing chunks and upload only those
4. **Large File Support**: Can handle files larger than server memory
5. **Network Efficiency**: Smaller chunks work better on unstable connections

## Error Handling

- **400 Bad Request**: Invalid chunk index, wrong chunk size, or missing chunks
- **404 Not Found**: Session not found
- **410 Gone**: Session expired
- **413 Payload Too Large**: File or chunk size exceeds limits
- **500 Internal Server Error**: Server-side processing error

## Frontend Integration

The frontend has been updated with a new `UploadBoxChunked` component that automatically handles:
- File chunking
- Sequential chunk uploads
- Progress tracking with visual feedback
- Error handling and retry logic

The chunk upload is transparent to users - they simply select a file and the system handles the chunking automatically.