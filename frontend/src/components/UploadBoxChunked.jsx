import React, { useState, useRef } from 'react';
import { BACKEND_BASE, MAX_FILE_SIZE_MB, ALLOWED_FILE_TYPES, ALLOWED_MIME_TYPES } from '../config';

const CHUNK_SIZE = 5 * 1024 * 1024; // 5MB chunks

export default function UploadBoxChunked({ onUploadSuccess, onError }) {
  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [dragActive, setDragActive] = useState(false);
  const fileInputRef = useRef(null);

  const validateFile = (file) => {
    // Check file type
    const fileExtension = '.' + file.name.split('.').pop().toLowerCase();
    if (!ALLOWED_FILE_TYPES.includes(fileExtension)) {
      throw new Error(`Invalid file type. Allowed types: ${ALLOWED_FILE_TYPES.join(', ')}`);
    }

    // Check file size
    const fileSizeMB = file.size / (1024 * 1024);
    if (fileSizeMB > MAX_FILE_SIZE_MB) {
      throw new Error(`File too large. Maximum size: ${MAX_FILE_SIZE_MB}MB`);
    }

    return true;
  };

  const uploadChunk = async (sessionId, chunkIndex, chunk) => {
    const formData = new FormData();
    formData.append('file', chunk);

    const response = await fetch(
      `${BACKEND_BASE}/chunk/upload/${sessionId}/${chunkIndex}`,
      {
        method: 'POST',
        body: formData,
      }
    );

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || `Failed to upload chunk ${chunkIndex}`);
    }

    return response.json();
  };

  const handleChunkedUpload = async (file) => {
    try {
      validateFile(file);
      setIsUploading(true);
      setUploadProgress(0);

      // Step 1: Initialize chunk upload
      const initResponse = await fetch(`${BACKEND_BASE}/chunk/init`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          filename: file.name,
          total_size: file.size,
          chunk_size: CHUNK_SIZE,
        }),
      });

      if (!initResponse.ok) {
        const error = await initResponse.json();
        throw new Error(error.detail || 'Failed to initialize upload');
      }

      const { session_id, total_chunks } = await initResponse.json();

      // Step 2: Upload chunks
      for (let chunkIndex = 0; chunkIndex < total_chunks; chunkIndex++) {
        const start = chunkIndex * CHUNK_SIZE;
        const end = Math.min(start + CHUNK_SIZE, file.size);
        const chunk = file.slice(start, end);

        const chunkResult = await uploadChunk(session_id, chunkIndex, chunk);
        
        // Update progress
        const progress = chunkResult.progress_percent;
        setUploadProgress(progress);
      }

      // Step 3: Finalize upload
      const finalizeResponse = await fetch(
        `${BACKEND_BASE}/chunk/finalize/${session_id}`,
        {
          method: 'POST',
        }
      );

      if (!finalizeResponse.ok) {
        const error = await finalizeResponse.json();
        throw new Error(error.detail || 'Failed to finalize upload');
      }

      const { job_id } = await finalizeResponse.json();
      onUploadSuccess(job_id, file.name);
    } catch (error) {
      onError(error.message);
    } finally {
      setIsUploading(false);
      setUploadProgress(0);
    }
  };

  const handleUpload = async (file) => {
    // Use chunked upload for all files
    await handleChunkedUpload(file);
  };

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);

    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleUpload(e.dataTransfer.files[0]);
    }
  };

  const handleChange = (e) => {
    e.preventDefault();
    if (e.target.files && e.target.files[0]) {
      handleUpload(e.target.files[0]);
    }
  };

  const onButtonClick = () => {
    fileInputRef.current.click();
  };

  return (
    <div className="w-full max-w-2xl mx-auto">
      <div
        className={`relative border-2 border-dashed rounded-lg p-8 transition-all duration-200 ${
          dragActive 
            ? 'border-blue-500 bg-blue-50' 
            : 'border-gray-300 hover:border-gray-400 bg-white'
        } ${isUploading ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer'}`}
        onDragEnter={handleDrag}
        onDragLeave={handleDrag}
        onDragOver={handleDrag}
        onDrop={handleDrop}
        onClick={!isUploading ? onButtonClick : undefined}
      >
        <input
          ref={fileInputRef}
          type="file"
          className="hidden"
          accept={ALLOWED_MIME_TYPES.join(',')}
          onChange={handleChange}
          disabled={isUploading}
        />

        <div className="text-center">
          <svg
            className="mx-auto h-12 w-12 text-gray-400"
            stroke="currentColor"
            fill="none"
            viewBox="0 0 48 48"
            aria-hidden="true"
          >
            <path
              d="M28 8H12a4 4 0 00-4 4v20m32-12v8m0 0v8a4 4 0 01-4 4H12a4 4 0 01-4-4v-4m32-4l-3.172-3.172a4 4 0 00-5.656 0L28 28M8 32l9.172-9.172a4 4 0 015.656 0L28 28m0 0l4 4m4-24h8m-4-4v8m-12 4h.02"
              strokeWidth={2}
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>

          <p className="mt-2 text-sm text-gray-600">
            {isUploading ? (
              <span className="flex flex-col items-center justify-center">
                <span className="flex items-center mb-2">
                  <svg className="animate-spin -ml-1 mr-3 h-5 w-5 text-blue-500" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                  </svg>
                  Uploading...
                </span>
                {uploadProgress > 0 && (
                  <div className="w-full bg-gray-200 rounded-full h-2 max-w-xs">
                    <div 
                      className="bg-blue-600 h-2 rounded-full transition-all duration-300"
                      style={{ width: `${uploadProgress}%` }}
                    ></div>
                  </div>
                )}
                <span className="text-xs mt-1">{uploadProgress}%</span>
              </span>
            ) : (
              <>
                <span className="font-medium text-blue-600">Click to upload</span> or drag and drop
              </>
            )}
          </p>
          <p className="mt-1 text-xs text-gray-500">
            {ALLOWED_FILE_TYPES.join(', ')} up to {MAX_FILE_SIZE_MB}MB
          </p>
          <p className="mt-1 text-xs text-gray-400">
            Large files will be uploaded in chunks for reliability
          </p>
        </div>
      </div>
    </div>
  );
}