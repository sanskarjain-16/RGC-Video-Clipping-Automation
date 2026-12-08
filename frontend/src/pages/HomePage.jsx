import { useCallback, useEffect, useState } from 'react';
import Header from '../components/Header.jsx';
import UploadZone from '../components/UploadZone.jsx';
import FileCard from '../components/FileCard.jsx';
import {
  analyzeFile,
  checkHealth,
  deleteFile,
  extractAudio,
  getAnalysis,
  getJobStatus,
  getModelsStatus,
  listFiles,
  uploadFile,
} from '../services/api.js';

export default function HomePage() {
  const [backendOnline, setBackendOnline] = useState(false);
  const [modelStatus, setModelStatus] = useState(null);
  const [files, setFiles] = useState([]);
  const [jobs, setJobs] = useState({});
  const [analyses, setAnalyses] = useState({});
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [error, setError] = useState('');

  const refreshFiles = useCallback(async () => {
    try {
      const data = await listFiles();
      setFiles(data.files || []);
    } catch (err) {
      setError(err.message);
    }
  }, []);

  useEffect(() => {
    checkHealth()
      .then(() => {
        setBackendOnline(true);
        refreshFiles();
        getModelsStatus().then(setModelStatus).catch(() => {});
      })
      .catch(() => {
        setBackendOnline(false);
      });
  }, [refreshFiles]);

  // Poll active jobs
  useEffect(() => {
    const activeJobs = Object.values(jobs).filter(
      (j) => j.status === 'pending' || j.status === 'processing'
    );
    if (activeJobs.length === 0) return;

    const timer = setInterval(async () => {
      for (const job of activeJobs) {
        try {
          const updated = await getJobStatus(job.job_id);
          setJobs((prev) => ({ ...prev, [updated.file_id]: updated }));
          if (updated.status === 'completed' || updated.status === 'failed') {
            refreshFiles();
            if (updated.status === 'completed' && updated.job_type === 'analysis') {
              getAnalysis(updated.file_id)
                .then((res) =>
                  setAnalyses((prev) => ({ ...prev, [updated.file_id]: res }))
                )
                .catch(() => {});
            }
          }
        } catch {
          // ignore transient poll errors
        }
      }
    }, 1500);

    return () => clearInterval(timer);
  }, [jobs, refreshFiles]);

  const handleUpload = async (file) => {
    setError('');
    setUploading(true);
    setUploadProgress(0);
    try {
      const uploaded = await uploadFile(file, setUploadProgress);
      await refreshFiles();
      if (uploaded.media_type === 'video') {
        const job = await extractAudio(uploaded.file_id);
        setJobs((prev) => ({ ...prev, [uploaded.file_id]: job }));
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  };

  const handleExtract = async (fileId) => {
    setError('');
    try {
      const job = await extractAudio(fileId);
      setJobs((prev) => ({ ...prev, [fileId]: job }));
    } catch (err) {
      setError(err.message);
    }
  };

  const handleAnalyze = async (fileId) => {
    setError('');
    try {
      const job = await analyzeFile(fileId);
      setJobs((prev) => ({ ...prev, [fileId]: job }));
    } catch (err) {
      setError(err.message);
    }
  };

  const handleDelete = async (fileId) => {
    setError('');
    try {
      await deleteFile(fileId);
      setFiles((prev) => prev.filter((f) => f.file_id !== fileId));
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <Header backendOnline={backendOnline} modelStatus={modelStatus} />

      <main className="mx-auto max-w-6xl space-y-8 px-6 py-8">
        <UploadZone
          onFileSelected={handleUpload}
          uploading={uploading}
          uploadProgress={uploadProgress}
          error={error}
        />

        <section className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold text-white">
              Local Projects ({files.length})
            </h2>
          </div>

          {files.length === 0 ? (
            <div className="rounded-2xl border border-slate-800 bg-slate-900/40 p-8 text-center text-sm text-slate-400">
              No media uploaded yet. Upload an audio or video file above to get started.
            </div>
          ) : (
            <div className="space-y-4">
              {files.map((file) => (
                <FileCard
                  key={file.file_id}
                  file={file}
                  job={jobs[file.file_id]}
                  analysis={analyses[file.file_id]}
                  onExtract={handleExtract}
                  onAnalyze={handleAnalyze}
                  onDelete={handleDelete}
                />
              ))}
            </div>
          )}
        </section>
      </main>
    </div>
  );
}
