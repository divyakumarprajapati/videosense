import React, { useState } from "react";
import UploadBoxChunked from "./components/UploadBoxChunked";
import ProgressCard from "./components/ProgressCard";
import ResultPlayer from "./components/ResultPlayer";

function App() {
  const [stage, setStage] = useState("upload"); // upload, processing, complete
  const [jobId, setJobId] = useState(null);
  const [fileName, setFileName] = useState("");
  const [error, setError] = useState(null);

  const handleUploadSuccess = (newJobId, uploadedFileName) => {
    setJobId(newJobId);
    setFileName(uploadedFileName);
    setStage("processing");
    setError(null);
  };

  const handleProcessingComplete = () => {
    setStage("complete");
    setError(null);
  };

  const handleError = (errorMessage) => {
    setError(errorMessage);
  };

  const resetApp = () => {
    setStage("upload");
    setJobId(null);
    setFileName("");
    setError(null);
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-50 to-gray-100">
      {/* Header */}
      <header className="bg-white shadow-sm border-b border-gray-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center">
              <h1 className="text-2xl font-bold text-gray-900">
                <span className="text-blue-600">Clip</span>Sense
              </h1>
              <span className="ml-3 text-sm text-gray-500">
                AI-Powered Video Highlights
              </span>
            </div>
            {stage !== "upload" && (
              <button
                onClick={resetApp}
                className="text-sm text-gray-600 hover:text-gray-900 transition"
              >
                ← Start Over
              </button>
            )}
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
        {/* Error Display */}
        {error && (
          <div className="mb-8 max-w-2xl mx-auto">
            <div className="bg-red-50 border border-red-200 text-red-800 px-4 py-3 rounded-lg flex items-start">
              <svg
                className="h-5 w-5 mr-2 flex-shrink-0"
                fill="currentColor"
                viewBox="0 0 20 20"
              >
                <path
                  fillRule="evenodd"
                  d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z"
                  clipRule="evenodd"
                />
              </svg>
              <div>
                <p className="font-medium">Error</p>
                <p className="text-sm mt-1">{error}</p>
              </div>
            </div>
          </div>
        )}

        {/* Stage-based Content */}
        <div className="space-y-8">
          {stage === "upload" && (
            <>
              <div className="text-center mb-8">
                <h2 className="text-3xl font-bold text-gray-900 mb-3">
                  Transform Your Videos into Highlights
                </h2>
                <p className="text-lg text-gray-600 max-w-2xl mx-auto">
                  Upload a video and let our AI automatically identify and
                  extract the most engaging moments, creating a professional
                  highlight reel in minutes.
                </p>
              </div>
              <UploadBoxChunked
                onUploadSuccess={handleUploadSuccess}
                onError={handleError}
              />
              <div className="max-w-2xl mx-auto mt-8">
                <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                  <div className="text-center">
                    <div className="bg-blue-100 rounded-full p-3 w-16 h-16 mx-auto mb-3 flex items-center justify-center">
                      <svg
                        className="w-8 h-8 text-blue-600"
                        fill="none"
                        stroke="currentColor"
                        viewBox="0 0 24 24"
                      >
                        <path
                          strokeLinecap="round"
                          strokeLinejoin="round"
                          strokeWidth={2}
                          d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12"
                        />
                      </svg>
                    </div>
                    <h3 className="font-semibold text-gray-900">
                      Upload Video
                    </h3>
                    <p className="text-sm text-gray-600 mt-1">
                      Support for MP4, MOV, MKV formats
                    </p>
                  </div>
                  <div className="text-center">
                    <div className="bg-purple-100 rounded-full p-3 w-16 h-16 mx-auto mb-3 flex items-center justify-center">
                      <svg
                        className="w-8 h-8 text-purple-600"
                        fill="none"
                        stroke="currentColor"
                        viewBox="0 0 24 24"
                      >
                        <path
                          strokeLinecap="round"
                          strokeLinejoin="round"
                          strokeWidth={2}
                          d="M9.75 17L9 20l-1 1h8l-1-1-.75-3M3 13h18M5 17h14a2 2 0 002-2V5a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z"
                        />
                      </svg>
                    </div>
                    <h3 className="font-semibold text-gray-900">AI Analysis</h3>
                    <p className="text-sm text-gray-600 mt-1">
                      Smart detection of key moments
                    </p>
                  </div>
                  <div className="text-center">
                    <div className="bg-green-100 rounded-full p-3 w-16 h-16 mx-auto mb-3 flex items-center justify-center">
                      <svg
                        className="w-8 h-8 text-green-600"
                        fill="none"
                        stroke="currentColor"
                        viewBox="0 0 24 24"
                      >
                        <path
                          strokeLinecap="round"
                          strokeLinejoin="round"
                          strokeWidth={2}
                          d="M15 10l4.553-2.276A1 1 0 0121 8.618v6.764a1 1 0 01-1.447.894L15 14M5 18h8a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z"
                        />
                      </svg>
                    </div>
                    <h3 className="font-semibold text-gray-900">
                      Get Highlights
                    </h3>
                    <p className="text-sm text-gray-600 mt-1">
                      Download your highlight reel
                    </p>
                  </div>
                </div>
              </div>
            </>
          )}

          {stage === "processing" && (
            <>
              <div className="text-center mb-8">
                <h2 className="text-2xl font-bold text-gray-900 mb-2">
                  Creating Your Highlights
                </h2>
                <p className="text-gray-600">
                  Our AI is analyzing your video to find the best moments...
                </p>
              </div>
              <ProgressCard
                jobId={jobId}
                fileName={fileName}
                onComplete={handleProcessingComplete}
                onError={handleError}
              />
            </>
          )}

          {stage === "complete" && (
            <ResultPlayer jobId={jobId} fileName={fileName} />
          )}
        </div>
      </main>

      {/* Footer */}
      <footer className="mt-auto py-8 text-center text-sm text-gray-500">
        <p>ClipSense © 2024 - AI-Powered Video Highlight Generation</p>
      </footer>
    </div>
  );
}

export default App;
