import { Routes, Route } from 'react-router-dom'
import ErrorBoundary from './components/ErrorBoundary.jsx'
import HomePage from './pages/HomePage.jsx'
import AnalysisWorkspace from './pages/AnalysisWorkspace.jsx'
import SpeakerProfilesPage from './pages/SpeakerProfilesPage.jsx'

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<HomePage />} />
      <Route path="/speaker-profiles" element={<SpeakerProfilesPage />} />
      <Route
        path="/files/:fileId/analysis"
        element={
          <ErrorBoundary>
            <AnalysisWorkspace />
          </ErrorBoundary>
        }
      />
    </Routes>
  )
}
