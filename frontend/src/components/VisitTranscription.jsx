import { useEffect, useRef, useState } from 'react'
import { EyeOff, FileAudio2, Mic, Save, ShieldCheck, Square, Trash2, Upload } from 'lucide-react'
import api from '../services/api'
import './VisitTranscription.css'

const clock = (seconds) => `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`

// Records in the browser's memory; nothing is sent until Stop, and then only to the local ClinNote API.
// Browser speech recognition is deliberately not used because it can send audio to an online service.
function useRecorder(onComplete, onRecordingChange) {
  const [recording, setRecording] = useState(false)
  const [seconds, setSeconds] = useState(0)
  const [error, setError] = useState('')
  const recorder = useRef(null)
  const discard = useRef(false)
  const complete = useRef(onComplete)
  // The latest handler, so Stop does not act on the screen as it was when recording began.
  complete.current = onComplete

  useEffect(() => {
    onRecordingChange?.(recording)
    if (!recording) return undefined
    setSeconds(0)
    const timer = setInterval(() => setSeconds((value) => value + 1), 1000)
    return () => clearInterval(timer)
  }, [recording])

  useEffect(() => () => {
    discard.current = true
    if (recorder.current?.state === 'recording') recorder.current.stop()
  }, [])

  async function start() {
    setError('')
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const chunks = []
      const media = new MediaRecorder(stream)
      media.ondataavailable = (event) => { if (event.data.size) chunks.push(event.data) }
      media.onstop = () => {
        stream.getTracks().forEach((track) => track.stop())
        setRecording(false)
        if (discard.current) return
        const type = media.mimeType || 'audio/webm'
        const extension = type.includes('mp4') ? 'm4a' : type.includes('ogg') ? 'ogg' : 'webm'
        complete.current(new File(chunks, `visit-recording.${extension}`, { type }))
      }
      discard.current = false
      recorder.current = media
      media.start()
      setRecording(true)
    } catch (e) {
      setError(e.name === 'NotAllowedError'
        ? 'Microphone access was blocked. Allow the microphone for this page and try again.'
        : 'No working microphone was found.')
    }
  }

  function stop(shouldDiscard = false) {
    discard.current = shouldDiscard
    if (recorder.current?.state === 'recording') recorder.current.stop()
  }

  return { recording, seconds, error, start, stop }
}

// Shows the doctor exactly what the AI is given in place of the transcript.
function MaskPreview({ patientId, text }) {
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => { setResult(null); setError('') }, [text])

  async function preview() {
    setBusy(true)
    setError('')
    try {
      setResult((await api.post('/ai/redact', { patient_id: patientId, text })).data)
    } catch (e) {
      setError(e.response?.data?.detail || 'Could not mask this transcript.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="mask-preview">
      <button type="button" className="btn secondary small" disabled={busy || !text.trim()} onClick={result ? () => setResult(null) : preview}>
        <EyeOff size={14} /> {busy ? 'Masking…' : result ? 'Hide masked text' : 'Preview what the AI sees'}
      </button>
      {error && <div className="error-box">{error}</div>}
      {result && (
        <div className="mask-result">
          <b>{result.count} personal detail(s) masked</b>
          <p>{result.masked}</p>
        </div>
      )}
    </div>
  )
}

export default function VisitTranscription({
  patientId,
  consultations,
  consultationId,
  onSelectConsultation,
  transcript,
  onTranscriptChange,
  onSave,
  onUpload,
  onTranscribe,
  onRecordingChange,
  stage,
  busy,
  locked,
}) {
  const consultation = consultations.find((item) => item.id === Number(consultationId))
  const recorder = useRecorder(onUpload, onRecordingChange)

  return (
    <div className="visit-transcription">
      <label className="visit-picker">
        Visit record
        <select
          value={consultationId || ''}
          disabled={busy || recorder.recording}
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

      <div className={`recorder ${recorder.recording ? 'is-recording' : ''}`}>
        {recorder.recording ? (
          <>
            <span className="recorder-live" role="status"><i /> Recording {clock(recorder.seconds)}</span>
            <button type="button" className="btn primary small" onClick={() => recorder.stop()}><Square size={13} /> Stop and fill report</button>
            <button type="button" className="btn secondary small" onClick={() => recorder.stop(true)}><Trash2 size={13} /> Discard</button>
          </>
        ) : (
          <button type="button" className="btn primary small" disabled={busy} onClick={recorder.start}><Mic size={15} /> Record discussion</button>
        )}
        <small>Tell the patient before recording.{locked && !recorder.recording && ' This visit is closed, so a new visit will be started.'}</small>
      </div>
      {recorder.error && <div className="error-box">{recorder.error}</div>}
      {stage && <div className="recorder-stage" role="status">{stage}</div>}

      {consultation?.audio_filename && (
        <div className="media-status">
          <p><FileAudio2 size={15} /> A recording for this visit is waiting to be transcribed.</p>
          <button type="button" className="btn secondary small" disabled={busy || locked} onClick={onTranscribe}>
            Retry transcription
          </button>
        </div>
      )}

      <label className="transcript-field">
        Transcript (editable)
        <textarea
          rows="12"
          disabled={locked || busy}
          value={transcript}
          onChange={(event) => onTranscriptChange(event.target.value)}
          placeholder="Record the discussion, upload a recording, or type the conversation here."
        />
      </label>

      <div className="transcript-actions">
        <label className="btn secondary small upload-control">
          <Upload size={15} />
          {busy ? 'Processing…' : 'Upload recording'}
          <input
            type="file"
            accept="audio/*,video/*,.m4a,.mp3,.wav,.ogg,.webm,.mp4,.mov,.mkv,.avi"
            disabled={busy || recorder.recording}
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
      <MaskPreview patientId={patientId} text={transcript} />
      <p className="local-ai-caption">
        <ShieldCheck size={13} /> Audio stays on this computer: Faster-Whisper transcribes it offline and the recording is then deleted. Personal details are masked before Ollama reads the text.
      </p>
    </div>
  )
}
