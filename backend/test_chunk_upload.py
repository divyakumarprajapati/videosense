#!/usr/bin/env python3
"""
Test script for chunk upload functionality
"""
import os
import sys
import time
import requests
import json
from pathlib import Path


API_BASE = "http://localhost:8000"
CHUNK_SIZE = 5 * 1024 * 1024  # 5MB chunks


def test_chunk_upload(video_path: str):
    """
    Test chunk upload with a video file
    
    Args:
        video_path: Path to video file
    """
    if not os.path.exists(video_path):
        print(f"Error: File not found: {video_path}")
        return
    
    file_size = os.path.getsize(video_path)
    filename = os.path.basename(video_path)
    
    print(f"Uploading {filename}")
    print(f"File size: {file_size:,} bytes")
    print(f"Chunk size: {CHUNK_SIZE:,} bytes")
    
    # Step 1: Initialize chunk upload
    print("\n1. Initializing chunk upload...")
    
    init_response = requests.post(
        f"{API_BASE}/chunk/init",
        json={
            "filename": filename,
            "total_size": file_size,
            "chunk_size": CHUNK_SIZE
        }
    )
    
    if init_response.status_code != 200:
        print(f"Error: {init_response.text}")
        return
    
    init_data = init_response.json()
    session_id = init_data["session_id"]
    total_chunks = init_data["total_chunks"]
    
    print(f"Session ID: {session_id}")
    print(f"Total chunks: {total_chunks}")
    
    # Step 2: Upload chunks
    print("\n2. Uploading chunks...")
    
    with open(video_path, 'rb') as f:
        for chunk_index in range(total_chunks):
            # Read chunk
            chunk_data = f.read(CHUNK_SIZE)
            
            # Upload chunk
            files = {'file': (f'chunk_{chunk_index}', chunk_data)}
            
            upload_response = requests.post(
                f"{API_BASE}/chunk/upload/{session_id}/{chunk_index}",
                files=files
            )
            
            if upload_response.status_code != 200:
                print(f"Error uploading chunk {chunk_index}: {upload_response.text}")
                return
            
            upload_data = upload_response.json()
            progress = upload_data["progress_percent"]
            
            print(f"Chunk {chunk_index + 1}/{total_chunks} uploaded - Progress: {progress}%")
    
    # Step 3: Check status
    print("\n3. Checking upload status...")
    
    status_response = requests.get(f"{API_BASE}/chunk/status/{session_id}")
    if status_response.status_code == 200:
        status_data = status_response.json()
        print(f"Upload status: {status_data['status']}")
        print(f"Received chunks: {status_data['received_chunks']}/{status_data['total_chunks']}")
    
    # Step 4: Finalize upload
    print("\n4. Finalizing upload...")
    
    finalize_response = requests.post(
        f"{API_BASE}/chunk/finalize/{session_id}"
    )
    
    if finalize_response.status_code != 200:
        print(f"Error finalizing: {finalize_response.text}")
        return
    
    finalize_data = finalize_response.json()
    job_id = finalize_data["job_id"]
    
    print(f"Upload finalized!")
    print(f"Processing job ID: {job_id}")
    
    # Step 5: Monitor processing
    print("\n5. Monitoring processing...")
    
    while True:
        job_response = requests.get(f"{API_BASE}/status/{job_id}")
        if job_response.status_code != 200:
            print(f"Error checking job status: {job_response.text}")
            break
        
        job_data = job_response.json()
        status = job_data["status"]
        progress = job_data["progress"]
        
        print(f"Status: {status} - Progress: {progress}%", end='\r')
        
        if status in ["done", "error"]:
            print()
            if status == "done":
                print(f"\nProcessing complete!")
                print(f"Download result: {API_BASE}/result/{job_id}")
            else:
                print(f"\nProcessing failed: {job_data['meta'].get('error_message', 'Unknown error')}")
            break
        
        time.sleep(2)


def main():
    """Main function"""
    if len(sys.argv) < 2:
        print("Usage: python test_chunk_upload.py <video_file>")
        print("\nExample: python test_chunk_upload.py sample_video.mp4")
        sys.exit(1)
    
    video_path = sys.argv[1]
    test_chunk_upload(video_path)


if __name__ == "__main__":
    main()