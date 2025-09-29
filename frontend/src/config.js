// API Configuration
export const BACKEND_BASE = import.meta.env.VITE_BACKEND_URL || 'http://localhost:8000';

// Polling interval for status updates (ms)
export const POLL_INTERVAL = 1500;

// Maximum file size (MB)
export const MAX_FILE_SIZE_MB = 500;

// Allowed file types
export const ALLOWED_FILE_TYPES = ['.mp4', '.mov', '.mkv', '.avi'];
export const ALLOWED_MIME_TYPES = ['video/mp4', 'video/quicktime', 'video/x-matroska', 'video/x-msvideo'];