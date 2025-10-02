import React, { useState, useEffect } from 'react';
import { BACKEND_BASE } from '../config';

export default function ResultPlayer({ jobId, fileName }) {
  const [isDownloading, setIsDownloading] = useState(false);
  const [segments, setSegments] = useState([]);
  const [currentTime, setCurrentTime] = useState(0);
  const videoUrl = `${BACKEND_BASE}/result/${jobId}`;

  // Fetch segment information
  useEffect(() => {
    const fetchSegments = async () => {
      try {
        const response = await fetch(`${BACKEND_BASE}/status/${jobId}`);
        const data = await response.json();
        if (data.segments && data.segments.length > 0) {
          setSegments(data.segments);
        }
      } catch (error) {
        console.error('Failed to fetch segments:', error);
      }
    };
    fetchSegments();
  }, [jobId]);

  const handleDownload = async () => {
    setIsDownloading(true);
    try {
      const response = await fetch(videoUrl);
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `highlights_${fileName}`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
    } catch (error) {
      console.error('Download failed:', error);
    } finally {
      setIsDownloading(false);
    }
  };

  const formatTime = (seconds) => {
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins}:${secs.toString().padStart(2, '0')}`;
  };

  return (
    <div className="w-full max-w-4xl mx-auto">
      <div className="bg-white rounded-lg shadow-lg overflow-hidden">
        <div className="bg-gradient-to-r from-blue-500 to-purple-600 text-white p-4">
          <h2 className="text-xl font-bold">Your Video Highlights Are Ready!</h2>
          <p className="text-sm opacity-90 mt-1">AI-generated highlights from {fileName}</p>
          {segments.length > 0 && (
            <p className="text-sm opacity-75 mt-1">
              {segments.length} dynamic clips • Total duration: {formatTime(segments.reduce((sum, s) => sum + s.duration, 0))}
            </p>
          )}
        </div>

        <div className="p-6">
          {/* Video Player */}
          <div className="mb-6 bg-black rounded-lg overflow-hidden shadow-inner">
            <video
              controls
              className="w-full"
              src={videoUrl}
              preload="metadata"
              onTimeUpdate={(e) => setCurrentTime(e.target.currentTime)}
            >
              Your browser does not support the video tag.
            </video>
          </div>

          {/* Segment Timeline */}
          {segments.length > 0 && (
            <div className="mb-6">
              <h3 className="text-lg font-semibold mb-3 flex items-center">
                <svg className="w-5 h-5 mr-2 text-purple-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" />
                </svg>
                Highlight Timeline
              </h3>
              <div className="space-y-3">
                {segments.map((segment, index) => (
                  <div
                    key={index}
                    className="border-l-4 border-purple-500 pl-4 py-2 bg-gray-50 rounded-r-lg hover:bg-gray-100 transition-colors"
                  >
                    <div className="flex items-start justify-between">
                      <div className="flex-1">
                        <div className="flex items-center gap-2 mb-1">
                          <span className="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium bg-purple-100 text-purple-800">
                            Clip {index + 1}
                          </span>
                          <span className="text-sm text-gray-600">
                            {formatTime(segment.start_sec)} → {formatTime(segment.end_sec)}
                          </span>
                          <span className="text-xs text-gray-500">
                            ({segment.duration.toFixed(1)}s)
                          </span>
                        </div>
                        {segment.description && (
                          <p className="text-sm text-gray-700 mt-1">
                            <span className="font-medium">🎬</span> {segment.description}
                          </p>
                        )}
                        {segment.top_actions && segment.top_actions.length > 0 && (
                          <div className="flex flex-wrap gap-1 mt-2">
                            {segment.top_actions.map((action, idx) => (
                              <span
                                key={idx}
                                className="inline-flex items-center px-2 py-0.5 rounded text-xs bg-blue-50 text-blue-700"
                              >
                                {action[0]} ({(action[1] * 100).toFixed(0)}%)
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                      <div className="ml-3">
                        <div className="w-16 h-16 bg-gradient-to-br from-purple-400 to-blue-500 rounded-lg flex items-center justify-center text-white font-bold text-lg shadow-md">
                          {index + 1}
                        </div>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Action Buttons */}
          <div className="flex flex-col sm:flex-row gap-3">
            <button
              onClick={handleDownload}
              disabled={isDownloading}
              className="flex-1 bg-blue-500 hover:bg-blue-600 text-white font-medium py-3 px-6 rounded-lg transition duration-200 disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center"
            >
              {isDownloading ? (
                <>
                  <svg className="animate-spin -ml-1 mr-3 h-5 w-5 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                  </svg>
                  Downloading...
                </>
              ) : (
                <>
                  <svg className="mr-2 h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                  </svg>
                  Download Highlights
                </>
              )}
            </button>

            <button
              onClick={() => window.location.reload()}
              className="flex-1 bg-gray-200 hover:bg-gray-300 text-gray-800 font-medium py-3 px-6 rounded-lg transition duration-200 flex items-center justify-center"
            >
              <svg className="mr-2 h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
              </svg>
              Process Another Video
            </button>
          </div>

          {/* Info Box */}
          <div className="mt-6 p-4 bg-blue-50 rounded-lg">
            <div className="flex">
              <svg className="h-5 w-5 text-blue-400 mr-2 flex-shrink-0" fill="currentColor" viewBox="0 0 20 20">
                <path fillRule="evenodd" d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7-4a1 1 0 11-2 0 1 1 0 012 0zM9 9a1 1 0 000 2v3a1 1 0 001 1h1a1 1 0 100-2v-3a1 1 0 00-1-1H9z" clipRule="evenodd" />
              </svg>
              <div className="text-sm text-blue-800">
                <p className="font-medium mb-1">About Your Highlights</p>
                <p>This video was created by analyzing your content with AI to identify the most interesting moments. The highlights are automatically detected with dynamic durations and include AI-generated descriptions of the content.</p>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}