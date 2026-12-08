import { useCallback, useEffect, useState } from 'react';
import Header from '../components/Header.jsx';
import {
  checkHealth,
  deleteSpeakerProfile,
  enrollSpeakerProfile,
  getModelsStatus,
  listSpeakerProfiles,
  updateSpeakerProfile,
} from '../services/api.js';

export default function SpeakerProfilesPage() {
  const [backendOnline, setBackendOnline] = useState(false);
  const [modelStatus, setModelStatus] = useState(null);
  const [profiles, setProfiles] = useState([]);
  const [name, setName] = useState('');
  const [file, setFile] = useState(null);
  const [setAsDefault, setSetAsDefault] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [statusMsg, setStatusMsg] = useState('');
  const [editingId, setEditingId] = useState(null);
  const [editingName, setEditingName] = useState('');

  const loadProfiles = useCallback(async () => {
    try {
      const data = await listSpeakerProfiles();
      setProfiles(data.profiles || []);
    } catch (err) {
      setError(err.message);
    }
  }, []);

  useEffect(() => {
    checkHealth()
      .then(() => {
        setBackendOnline(true);
        loadProfiles();
        getModelsStatus().then(setModelStatus).catch(() => {});
      })
      .catch(() => setBackendOnline(false));
  }, [loadProfiles]);

  async function handleEnroll(e) {
    e.preventDefault();
    if (!name.trim() || !file) {
      setError('Please provide a speaker name and an audio sample (30-60s recommended).');
      return;
    }
    setSubmitting(true);
    setError('');
    setStatusMsg('');
    try {
      const created = await enrollSpeakerProfile(name.trim(), file, setAsDefault);
      setStatusMsg(
        created.enrollment_warning
          ? `Enrolled "${created.name}" (${created.speech_duration_seconds}s speech). Note: ${created.enrollment_warning}`
          : `Successfully enrolled "${created.name}" (${created.speech_duration_seconds}s speech).`
      );
      setName('');
      setFile(null);
      await loadProfiles();
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSetDefault(profileId) {
    setError('');
    try {
      await updateSpeakerProfile(profileId, { is_default_primary: true });
      await loadProfiles();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleRename(profileId) {
    if (!editingName.trim()) return;
    setError('');
    try {
      await updateSpeakerProfile(profileId, { name: editingName.trim() });
      setEditingId(null);
      setEditingName('');
      await loadProfiles();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDelete(profileId, profileName) {
    if (!window.confirm(`Delete speaker profile "${profileName}"?`)) return;
    setError('');
    try {
      await deleteSpeakerProfile(profileId);
      await loadProfiles();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <Header backendOnline={backendOnline} modelStatus={modelStatus} />

      <main className="mx-auto max-w-4xl space-y-8 px-6 py-8">
        <div>
          <h2 className="text-2xl font-bold text-white">Speaker Profiles</h2>
          <p className="mt-1 text-sm text-slate-400">
            Enroll your primary presenter&apos;s voice (30–60 seconds of clean speech recommended) so new recordings can identify the primary speaker vs. teammates. Raw audio is not stored—only normalized voice embeddings.
          </p>
        </div>

        {error && (
          <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
            {error}
          </div>
        )}
        {statusMsg && (
          <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-300">
            {statusMsg}
          </div>
        )}

        <form
          onSubmit={handleEnroll}
          className="space-y-4 rounded-2xl border border-slate-800 bg-slate-900/60 p-6"
        >
          <h3 className="text-base font-semibold text-white">Register New Voice Profile</h3>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-300">
                Speaker Name
              </label>
              <input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g., Sir - Primary Speaker"
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white placeholder-slate-500 focus:border-violet-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-300">
                Clean Audio Sample (.wav, .mp3, .m4a, .flac, .ogg)
              </label>
              <input
                type="file"
                accept=".wav,.mp3,.m4a,.aac,.flac,.ogg"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm text-slate-300 file:mr-3 file:rounded-md file:border-0 file:bg-violet-600 file:px-3 file:py-1 file:text-xs file:font-medium file:text-white hover:file:bg-violet-500"
              />
            </div>
          </div>

          <label className="flex items-center gap-2 text-xs text-slate-300">
            <input
              type="checkbox"
              checked={setAsDefault}
              onChange={(e) => setSetAsDefault(e.target.checked)}
              className="rounded border-slate-700 bg-slate-950 text-violet-500"
            />
            Set as default primary speaker
          </label>

          <button
            type="submit"
            disabled={submitting}
            className="rounded-lg bg-violet-600 px-4 py-2 text-sm font-medium text-white hover:bg-violet-500 disabled:opacity-50"
          >
            {submitting ? 'Extracting Voice Embedding...' : 'Enroll Speaker'}
          </button>
        </form>

        <section className="space-y-3">
          <h3 className="text-base font-semibold text-white">
            Registered Profiles ({profiles.length})
          </h3>
          {profiles.length === 0 ? (
            <div className="rounded-xl border border-slate-800 bg-slate-900/40 p-6 text-center text-sm text-slate-400">
              No speaker profiles registered yet. Enroll your primary presenter above.
            </div>
          ) : (
            <div className="space-y-3">
              {profiles.map((p) => (
                <div
                  key={p.profile_id}
                  className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-800 bg-slate-900/60 p-4"
                >
                  <div>
                    {editingId === p.profile_id ? (
                      <div className="flex items-center gap-2">
                        <input
                          type="text"
                          value={editingName}
                          onChange={(e) => setEditingName(e.target.value)}
                          className="rounded border border-slate-700 bg-slate-950 px-2 py-1 text-sm text-white"
                        />
                        <button
                          onClick={() => handleRename(p.profile_id)}
                          className="rounded bg-emerald-600 px-2.5 py-1 text-xs font-medium text-white"
                        >
                          Save
                        </button>
                        <button
                          onClick={() => setEditingId(null)}
                          className="rounded bg-slate-700 px-2.5 py-1 text-xs text-slate-200"
                        >
                          Cancel
                        </button>
                      </div>
                    ) : (
                      <div className="flex items-center gap-2">
                        <span className="font-medium text-white">{p.name}</span>
                        {p.is_default_primary && (
                          <span className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-[11px] font-medium text-emerald-300">
                            Default Primary
                          </span>
                        )}
                      </div>
                    )}
                    <p className="mt-1 text-xs text-slate-400">
                      Speech: {p.speech_duration_seconds}s · Embedding: {p.embedding_dim}-dim
                    </p>
                  </div>

                  <div className="flex items-center gap-2">
                    {!p.is_default_primary && (
                      <button
                        onClick={() => handleSetDefault(p.profile_id)}
                        className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
                      >
                        Set Default
                      </button>
                    )}
                    <button
                      onClick={() => {
                        setEditingId(p.profile_id);
                        setEditingName(p.name);
                      }}
                      className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
                    >
                      Rename
                    </button>
                    <button
                      onClick={() => handleDelete(p.profile_id, p.name)}
                      className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-1.5 text-xs font-medium text-rose-300 hover:bg-rose-500/20"
                    >
                      Delete
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </main>
    </div>
  );
}
