# Software Requirements Specification (SRS)
## Project: Background Voice Cleaner

### 1. Purpose
Background Voice Cleaner is a browser-based, local-first application that helps users detect and remove unwanted background human speech from audio and video recordings while keeping the original media intact.

### 2. Scope & Phased Delivery
The project is developed in five controlled phases:
1. **Phase 1:** Project Foundation & Architecture (current)
2. **Phase 2:** Media Upload, Storage & Audio Extraction Pipeline
3. **Phase 3:** AI Speech Detection & Speaker Diarization
4. **Phase 4:** Interactive Review UI & Waveform Timeline
5. **Phase 5:** Media Cutting, Export & Offline Packaging

### 3. Functional Requirements
1. **Media Upload:** Accept common audio and video file formats.
2. **Dominant Speaker Identification:** Automatically identify the primary/dominant speaker.
3. **Background Speech Detection:** Detect speech from non-dominant speakers, including overlapping speech where detectable, while ignoring non-speech background noise.
4. **Timestamped Intervals:** Display detected intervals with precise internal timestamps (UI may display rounded seconds).
5. **Confidence-Based Candidate Marking:**
   - High-confidence background/overlapping speech intervals are automatically marked as cut candidates.
   - Uncertain intervals are flagged for manual user review.
6. **Overlap Handling:** When main and background speakers speak simultaneously, the entire overlapping interval is marked for cutting, even if some main-speaker speech is lost.
7. **Human-in-the-Loop Review:** Users can review, approve, or reject proposed cuts before export.
8. **Non-Destructive Export:** Export a separate cleaned audio or video file; never modify or overwrite the original uploaded file.
9. **Offline Capability:** Support online and offline operation using local AI models and local processing after initial setup.
10. **Out of Scope:** Speech-to-text transcription is not required.

### 4. Non-Functional Requirements
- **Local-First & Privacy:** Media and AI inference run locally without requiring paid cloud APIs.
- **Security:** Never expose arbitrary filesystem paths through API endpoints; use opaque media/job IDs.
- **Scalability for Large Files:** Plan for large media files via chunked processing and temporary workspace cleanup.
- **Accuracy Transparency:** Do not claim perfect detection accuracy; surface confidence levels to guide manual review.
