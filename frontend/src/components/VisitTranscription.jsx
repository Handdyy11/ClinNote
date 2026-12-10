import { FileAudio2, Save, Upload } from 'lucide-react'

export default function VisitTranscription({
  consultations,
  consultationId,
  onSelectConsultation,
  transcript,
  onTranscriptChange,
  onSave,
  onUpload,
  onTranscribe,
  busy,
  locked,
}) {
  const consultation = consultations.find((item) => item.id === Number(consultationId))

  return (
    <div className="visit-transcription">
      <label className="visit-picker">
        Visit record
        <select
          value={consultationId || ''}
          onChange={(event) => onSelectConsultation(event.target.value)}
        >
          <option value="">Select a visit</option>
          {consultations.map((item) => (
            <option key={item.id} value={item.id}>
              {new Date(item.consulted_at).toLocaleString()} · {item.status}
            </option>
          ))}
        </select>
      </label>

      {consultation?.audio_filename && (
        <div className="media-status">
          <p><FileAudio2 size={15} /> Recording stored locally: {consultation.audio_filename}</p>
          <button type="button" className="btn secondary small" disabled={busy || locked} onClick={onTranscribe}>
            Retry transcription
          </button>
        </div>
      )}

      <label className="transcript-field">
        Reviewed transcript
        <textarea
          rows="12"
          disabled={locked || busy}
          value={transcript}
          onChange={(event) => onTranscriptChange(event.target.value)}
          placeholder="Upload an audio/video visit recording to transcribe it offline, or enter a reviewed transcript here."
        />
      </label>

      <div className="transcript-actions">
        <label className="btn secondary small upload-control">
          <Upload size={15} />
          {busy ? 'Processing…' : 'Transcribe audio/video'}
          <input
            type="file"
            accept="audio/*,video/*,.m4a,.mp3,.wav,.ogg,.webm,.mp4,.mov,.mkv,.avi"
            disabled={locked || busy}
            onChange={(event) => {
              const file = event.target.files?.[0]
              if (file) onUpload(file)
              event.target.value = ''
            }}
          />
        </label>
        <button
          type="button"
          className="btn primary small"
          disabled={!consultationId || locked || busy || !transcript.trim()}
          onClick={onSave}
        >
          <Save size={15} />
          Save transcript
        </button>
      </div>
      <p className="local-ai-caption">
        Media is stored locally and transcribed with Faster-Whisper on this computer. Verify the transcript before using it.
      </p>
    </div>
  )
}