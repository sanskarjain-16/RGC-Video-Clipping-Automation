const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, options);
  } catch {
    throw new Error('Backend server is unreachable. Make sure FastAPI is running.');
  }

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const data = await response.json();
      if (data?.detail) detail = data.detail;
    } catch {
      // ignore non-JSON error bodies
    }
    throw new Error(detail);
  }

  return response.json();
}

export function checkHealth() {
  return request('/health');
}

export function listFiles() {
  return request('/files');
}

export function getFile(fileId) {
  return request(`/files/${fileId}`);
}

export function extractAudio(fileId) {
  return request(`/files/${fileId}/extract-audio`, { method: 'POST' });
}

export function getJobStatus(jobId) {
  return request(`/jobs/${jobId}`);
}

export function deleteFile(fileId) {
  return request(`/files/${fileId}`, { method: 'DELETE' });
}

export function getModelsStatus() {
  return request('/models/status');
}

export function analyzeFile(fileId) {
  return request(`/files/${fileId}/analyze`, { method: 'POST' });
}

export function getAnalysis(fileId) {
  return request(`/files/${fileId}/analysis`);
}

export function getSpeakers(fileId) {
  return request(`/files/${fileId}/speakers`);
}

export function getWaveform(fileId, peaks = 800) {
  return request(`/files/${fileId}/waveform?peaks=${peaks}`);
}

export function getAudioUrl(fileId) {
  return `${API_BASE_URL}/files/${fileId}/audio`;
}

export function getOriginalMediaUrl(fileId) {
  return `${API_BASE_URL}/files/${fileId}/media`;
}

export function getReviews(fileId) {
  return request(`/files/${fileId}/reviews`);
}

export function updateReview(fileId, intervalId, status, acknowledgeOverlap = false) {
  return request(`/files/${fileId}/reviews/${intervalId}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status, acknowledge_overlap: acknowledgeOverlap }),
  });
}

export function bulkUpdateReviews(fileId, intervalIds, status, acknowledgeOverlap = false) {
  return request(`/files/${fileId}/reviews/bulk`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      interval_ids: intervalIds,
      status,
      acknowledge_overlap: acknowledgeOverlap,
    }),
  });
}

export function undoReview(fileId) {
  return request(`/files/${fileId}/reviews/undo`, { method: 'POST' });
}

export function redoReview(fileId) {
  return request(`/files/${fileId}/reviews/redo`, { method: 'POST' });
}

export function restoreReview(fileId, intervalId) {
  return request(`/files/${fileId}/reviews/${intervalId}/restore`, { method: 'POST' });
}

export function createManualInterval(fileId, start, end, reason = 'manual_selection') {
  return request(`/files/${fileId}/reviews/manual`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ start, end, reason }),
  });
}

export function listSpeakerProfiles() {
  return request('/speaker-profiles');
}

export function enrollSpeakerProfile(name, file, setAsDefault = false) {
  const form = new FormData();
  form.append('name', name);
  form.append('set_as_default', String(setAsDefault));
  form.append('file', file);
  return request('/speaker-profiles/enroll', {
    method: 'POST',
    body: form,
  });
}

export function updateSpeakerProfile(profileId, payload) {
  return request(`/speaker-profiles/${profileId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export function deleteSpeakerProfile(profileId) {
  return request(`/speaker-profiles/${profileId}`, {
    method: 'DELETE',
  });
}

export function updateIntervalBounds(fileId, intervalId, start, end) {
  return request(`/files/${fileId}/reviews/${intervalId}/bounds`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ start, end }),
  });
}

export function splitInterval(fileId, intervalId, splitTime) {
  return request(`/files/${fileId}/reviews/${intervalId}/split`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ split_time: splitTime }),
  });
}

export function mergeIntervals(fileId, intervalIds) {
  return request(`/files/${fileId}/reviews/merge`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ interval_ids: intervalIds }),
  });
}

export function deleteReviewInterval(fileId, intervalId) {
  return request(`/files/${fileId}/reviews/${intervalId}`, { method: 'DELETE' });
}

export function generateCutPlan(fileId) {
  return request(`/files/${fileId}/cut-plan/generate`, { method: 'POST' });
}

export function getCutPlan(fileId) {
  return request(`/files/${fileId}/cut-plan`);
}

export function deleteCutPlan(fileId) {
  return request(`/files/${fileId}/cut-plan`, { method: 'DELETE' });
}

export function startExport(fileId) {
  return request(`/files/${fileId}/export`, { method: 'POST' });
}

export function getLatestExport(fileId) {
  return request(`/files/${fileId}/export`);
}

export function getExportJob(fileId, jobId) {
  return request(`/files/${fileId}/export/${jobId}`);
}

export function getExportDownloadUrl(fileId, jobId) {
  return `${API_BASE_URL}/files/${fileId}/export/${jobId}/download`;
}

export function uploadFile(file, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', `${API_BASE_URL}/files/upload`);

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && typeof onProgress === 'function') {
        const percent = Math.round((event.loaded / event.total) * 100);
        onProgress(percent);
      }
    };

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          resolve(JSON.parse(xhr.responseText));
        } catch {
          reject(new Error('Invalid JSON response from server.'));
        }
      } else {
        let detail = `Upload failed (${xhr.status})`;
        try {
          const data = JSON.parse(xhr.responseText);
          if (data?.detail) detail = data.detail;
        } catch {
          // ignore
        }
        reject(new Error(detail));
      }
    };

    xhr.onerror = () => {
      reject(new Error('Network error while uploading. Is the backend running?'));
    };

    const formData = new FormData();
    formData.append('file', file);
    xhr.send(formData);
  });
}
