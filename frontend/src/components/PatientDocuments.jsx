import { useState } from 'react'
import { Eye, Trash2, Upload } from 'lucide-react'
import api from '../services/api'
import './PatientDocuments.css'

const CATEGORIES = ['Blood report', 'Urine report', 'Imaging report', 'Prescription', 'Discharge summary', 'Other report']
const today = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10)
export const reportDate = (value) => new Date(`${value}T00:00:00`).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })

export function findingsText(item) {
  return [
    item.abnormal.length ? `outside reference range: ${item.abnormal.join('; ')}` : '',
    item.impression ? `impression: ${item.impression}` : '',
  ].filter(Boolean).join(' | ')
}

// The file needs the sign-in token, so it is fetched here rather than linked to.
export async function openDocumentFile(item) {
  const response = await api.get(`/documents/${item.id}/file`, { responseType: 'blob' })
  const url = URL.createObjectURL(response.data)
  const link = document.createElement('a')
  link.href = url
  // PDFs, photos and text open in a new tab; Word files have to be downloaded.
  if (/\.docx$/i.test(item.title)) link.download = item.title
  else link.target = '_blank'
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 60000)
}

export default function PatientDocuments({ patientId, documents, onChange, onAddToReport, canAdd }) {
  const [category, setCategory] = useState(CATEGORIES[0])
  const [date, setDate] = useState(today)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function upload(file) {
    setBusy(true)
    setError('')
    try {
      const form = new FormData()
      form.append('file', file)
      form.append('category', category)
      if (date) form.append('report_date', date)
      await api.post(`/patients/${patientId}/documents`, form)
      await onChange()
    } catch (e) {
      const detail = e.response?.data?.detail
      setError(typeof detail === 'string' ? detail : 'Could not upload this report.')
    } finally {
      setBusy(false)
    }
  }

  async function open(item) {
    setError('')
    try {
      await openDocumentFile(item)
    } catch {
      setError('Could not open this report.')
    }
  }

  async function remove(item) {
    if (!window.confirm(`Delete "${item.title}" from this patient's record?`)) return
    setError('')
    try {
      await api.delete(`/documents/${item.id}`)
      await onChange()
    } catch {
      setError('Could not delete this report.')
    }
  }

  return (
    <div className="patient-documents">
      <div className="patient-panel-section-title">Medical reports</div>
      {documents.length === 0 && <p className="patient-panel-empty">No reports uploaded.</p>}
      {documents.map((item) => (
        <div className="document-item" key={item.id}>
          <div className="document-head">
            <div>
              <b>{item.category}</b>
              <span>{reportDate(item.report_date)} · {item.title}</span>
            </div>
            <button type="button" title="Open report" aria-label={`Open ${item.title}`} onClick={() => open(item)}><Eye size={13} /></button>
            <button type="button" title="Delete report" aria-label={`Delete ${item.title}`} onClick={() => remove(item)}><Trash2 size={13} /></button>
          </div>
          {item.abnormal.map((line) => <span className="document-flag" key={line}>{line}</span>)}
          {item.impression && <span><em>Impression:</em> {item.impression}</span>}
          {!item.readable && <span className="document-flag">{item.note} The AI cannot use this file.</span>}
          {item.readable && !item.abnormal.length && !item.impression && <span>No out-of-range results found. Open the report to check.</span>}
          {canAdd && findingsText(item) && (
            <button type="button" className="document-add" onClick={() => onAddToReport(item)}>Add to report</button>
          )}
        </div>
      ))}

      <div className="document-upload">
        <select aria-label="Report type" value={category} onChange={(event) => setCategory(event.target.value)}>
          {CATEGORIES.map((name) => <option key={name}>{name}</option>)}
        </select>
        <input aria-label="Report date" type="date" value={date} max={today()} onChange={(event) => setDate(event.target.value)} />
        <label className="btn primary small upload-control">
          <Upload size={14} /> {busy ? 'Reading report…' : 'Upload report'}
          <input
            type="file"
            accept=".pdf,.png,.jpg,.jpeg,.webp,.docx,.txt"
            disabled={busy}
            onChange={(event) => {
              const file = event.target.files?.[0]
              if (file) upload(file)
              event.target.value = ''
            }}
          />
        </label>
        <small>PDF, photo, Word or text. Read on this computer.</small>
      </div>
      {error && <div className="error-box">{error}</div>}
    </div>
  )
}
