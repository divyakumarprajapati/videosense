import React, { useState, useEffect } from 'react';
import { BACKEND_BASE, POLL_INTERVAL } from '../config';

export default function ProgressCard({ jobId, fileName, onComplete, onError }) {
  const [status, setStatus] = useState('queued');
  const [progress, setProgress] = useState(0);
  const [meta, setMeta] = useState({});

  useEffect(() => {
    if (!jobId) return;

    const pollStatus = async () => {
      try {
        const response = await fetch(`${BACKEND_BASE}/status/${jobId}`);
        
        if (!response.ok) {
          throw new Error('Failed to fetch status');
        }

        const data = await response.json();
        setStatus(data.status);
        setProgress(data.progress);
        setMeta(data.meta || {});

        if (data.status === 'done') {
          onComplete(data);
        } else if (data.status === 'error') {
          onError(data.meta?.error_message || 'Processing failed');
        }
      } catch (error) {
        onError(error.message);
      }
    };

    // Initial poll
    pollStatus();

    // Set up polling interval
    const interval = setInterval(pollStatus, POLL_INTERVAL);

    // Cleanup
    return () => clearInterval(interval);
  }, [jobId, onComplete, onError]);

  const getStatusColor = () => {
    switch (status) {
      case 'queued':
        return 'bg-gray-100 text-gray-800';
      case 'running':
        return 'bg-blue-100 text-blue-800';
      case 'done':
        return 'bg-green-100 text-green-800';
      case 'error':
        return 'bg-red-100 text-red-800';
      default:
        return 'bg-gray-100 text-gray-800';
    }
  };

  const getStatusText = () => {
    switch (status) {
      case 'queued':
        return 'Queued';
      case 'running':
        return 'Processing';
      case 'done':
        return 'Complete';
      case 'error':
        return 'Failed';
      default:
        return status;
    }
  };

  return (
    <div className="w-full max-w-2xl mx-auto bg-white rounded-lg shadow-md p-6">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h3 className="text-lg font-semibold text-gray-900">{fileName}</h3>
          <p className="text-sm text-gray-500">Job ID: {jobId}</p>
        </div>
        <span className={`px-3 py-1 rounded-full text-sm font-medium ${getStatusColor()}`}>
          {getStatusText()}
        </span>
      </div>

      {/* Progress bar */}
      <div className="mb-4">
        <div className="flex justify-between text-sm text-gray-600 mb-1">
          <span>Progress</span>
          <span>{progress}%</span>
        </div>
        <div className="w-full bg-gray-200 rounded-full h-2">
          <div
            className="bg-blue-500 h-2 rounded-full transition-all duration-300"
            style={{ width: `${progress}%` }}
          />
        </div>
      </div>

      {/* Additional info */}
      {status === 'running' && (
        <div className="text-sm text-gray-600">
          <p className="flex items-center">
            <svg className="animate-spin -ml-1 mr-2 h-4 w-4 text-blue-500" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
            </svg>
            Analyzing video content...
          </p>
        </div>
      )}

      {status === 'done' && meta.num_segments && (
        <div className="text-sm text-gray-600">
          <p className="flex items-center">
            <svg className="mr-2 h-4 w-4 text-green-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
            </svg>
            Found {meta.num_segments} highlight segments
          </p>
        </div>
      )}

      {status === 'error' && meta.error_message && (
        <div className="mt-3 p-3 bg-red-50 rounded-md">
          <p className="text-sm text-red-800">{meta.error_message}</p>
        </div>
      )}
    </div>
  );
}