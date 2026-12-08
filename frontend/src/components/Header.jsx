import { Link } from 'react-router-dom';

export default function Header({ backendOnline, modelStatus }) {
  const deviceLabel = modelStatus?.device ? modelStatus.device.toUpperCase() : 'CPU';
  return (
    <header className="border-b border-slate-800/80 bg-slate-950/90 backdrop-blur">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-4">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-blue-500 to-violet-600 font-bold text-white shadow-md shadow-blue-500/20">
            BV
          </div>
          <div>
            <h1 className="text-lg font-semibold tracking-tight text-white">
              Background Voice Cleaner
            </h1>
            <p className="text-xs text-slate-400">
              Local-First Media Preparation &amp; Audio Extraction
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <Link
            to="/"
            className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-800"
          >
            Projects
          </Link>
          <Link
            to="/speaker-profiles"
            className="rounded-lg border border-violet-500/40 bg-violet-500/10 px-3 py-1.5 text-xs font-medium text-violet-300 hover:bg-violet-500/20"
          >
            Speaker Profiles
          </Link>
          <span className="rounded-full border border-slate-700 bg-slate-900 px-3 py-1 text-xs font-medium text-slate-300">
            Local AI ({deviceLabel})
          </span>
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium ${
              backendOnline
                ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
                : 'bg-rose-500/10 text-rose-400 border border-rose-500/20'
            }`}
          >
            <span
              className={`h-2 w-2 rounded-full ${
                backendOnline ? 'bg-emerald-400' : 'bg-rose-400'
              }`}
            />
            {backendOnline ? 'Backend Online' : 'Backend Offline'}
          </span>
        </div>
      </div>
    </header>
  );
}
