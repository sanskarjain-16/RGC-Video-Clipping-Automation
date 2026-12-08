import { useRef, useState } from 'react';

const SUPPORTED_FORMATS =
  'WAV, MP3, M4A, AAC, FLAC, OGG, MP4, MOV, MKV, WEBM, AVI';

export default function UploadZone({ onFileSelected, uploading, uploadProgress, error }) {
  const inputRef = useRef(null);
  const [isDragging, setIsDragging] = useState(false);

  const handleFiles = (files) => {
    if (!files || files.length === 0 || uploading) return;
    onFileSelected(files[0]);
  };

  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6 shadow-xl">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setIsDragging(false);
          handleFiles(e.dataTransfer.files);
        }}
        className={`flex flex-col items-center justify-center rounded-xl border-2 border-dashed p-10 text-center transition-colors ${
          isDragging
            ? 'border-blue-400 bg-blue-500/10'
            : 'border-slate-700 bg-slate-950/60 hover:border-slate-600'
        }`}
      >
        <p className="text-base font-medium text-slate-100">
          Drag and drop an audio or video file here
        </p>
        <p className="mt-1 text-xs text-slate-400">
          Supported formats: {SUPPORTED_FORMATS}
        </p>
        <p className="mt-0.5 text-xs text-slate-500">Maximum file size: 2 GB</p>

        <input
          ref={inputRef}
          type="file"
          className="hidden"
          accept=".wav,.mp3,.m4a,.aac,.flac,.ogg,.mp4,.mov,.mkv,.webm,.avi"
          onChange={(e) => {
            handleFiles(e.target.files);
            e.target.value = '';
          }}
        />

        <button
          type="button"
          disabled={uploading}
          onClick={() => inputRef.current?.click()}
          className="mt-5 rounded-lg bg-gradient-to-r from-blue-600 to-violet-600 px-5 py-2.5 text-sm font-medium text-white shadow-md shadow-blue-600/20 transition hover:from-blue-500 hover:to-violet-500 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {uploading ? `Uploading... ${uploadProgress}%` : 'Browse Files'}
        </button>

        {uploading && (
          <div className="mt-5 w-full max-w-md">
            <div className="h-2 w-full overflow-hidden rounded-full bg-slate-800">
              <div
                className="h-full bg-gradient-to-r from-blue-500 to-violet-500 transition-all duration-200"
                style={{ width: `${uploadProgress}%` }}
              />
            </div>
          </div>
        )}
      </div>

      {error && (
        <div className="mt-4 rounded-lg border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
          {error}
        </div>
      )}
    </section>
  );
}
