import { useEffect,useState } from 'react'
import { Link,useNavigate,useSearchParams } from 'react-router-dom'
import { ArrowLeft,Plus,Mic,FileText } from 'lucide-react'
import api from '../services/api'
export default function Consultations(){const [rows,setRows]=useState([]),[patients,setPatients]=useState([]),[err,setErr]=useState(''),[params]=useSearchParams(),[show,setShow]=useState(location.pathname.endsWith('/new')),[patient,setPatient]=useState(params.get('patient')||''),[notes,setNotes]=useState(''),[busy,setBusy]=useState(false),[message,setMessage]=useState(''),[when,setWhen]=useState(()=>new Date(Date.now()-new Date().getTimezoneOffset()*60000).toISOString().slice(0,16));const nav=useNavigate();async function load(){try{const [a,b]=await Promise.all([api.get('/consultations'),api.get('/patients')]);setRows(a.data);setPatients(b.data)}catch{setErr('Could not load consultations')}}useEffect(()=>{load()},[]);async function create(e){e.preventDefault();setBusy(true);try{const c=(await api.post('/consultations',{patient_id:Number(patient),notes,status:'pending',consulted_at:when})).data;nav(`/consultations/${c.id}`)}catch(e){setErr(e.response?.data?.detail||'Could not create consultation')}finally{setBusy(false)}}if(show)return <><Link to="/consultations" className="back-link"><ArrowLeft size={16}/> Back to consultations</Link><div className="narrow"><div className="page-heading"><div><div className="eyebrow">PATIENT VISIT</div><h1>New consultation</h1><p className="muted">Start a visit and capture its working notes.</p></div></div><form className="card form-card" onSubmit={create}><label>Patient<select required value={patient} onChange={e=>setPatient(e.target.value)}><option value="">Select a patient</option>{patients.map(p=><option value={p.id} key={p.id}>{p.full_name} · {p.patient_code}</option>)}</select></label><label>Consultation date and time<input type="datetime-local" required value={when} onChange={e=>setWhen(e.target.value)}/></label><label>Consultation notes<textarea rows="7" value={notes} onChange={e=>setNotes(e.target.value)} placeholder="Working notes for this visit…"/></label><div className="form-actions"><Link className="btn secondary" to="/consultations">Cancel</Link><button className="btn primary" disabled={!patient||busy}>{busy?'Saving…':'Create consultation'}</button></div></form></div></>;
return <><div className="page-heading"><div><div className="eyebrow">VISIT RECORDS</div><h1>Consultations</h1><p className="muted">Capture visit notes and manage consultation drafts.</p></div><Link className="btn primary" to="/consultations/new"><Plus size={16}/> New consultation</Link></div>{err&&<div className="error-box">{err}</div>}<div className="card table-card">{rows.length?<div className="table-scroll"><table><thead><tr><th>Patient</th><th>Date</th><th>Notes</th><th>Status</th><th></th></tr></thead><tbody>{rows.map(c=><tr key={c.id}><td><div className="patient-cell"><div className="patient-avatar">{c.patient?.full_name?.[0]||'P'}</div><Link to={`/patients/${c.patient_id}`}><b>{c.patient?.full_name||`Patient #${c.patient_id}`}</b></Link></div></td><td>{new Date(c.consulted_at).toLocaleString()}</td><td className="truncate">{c.notes||'—'}</td><td><span className={`status ${c.status}`}>{c.status}</span></td><td><Link className="row-link" to={`/consultations/${c.id}`}>Open →</Link></td></tr>)}</tbody></table></div>:<div className="empty"><div className="empty-icon"><FileText size={20}/></div><b>No consultations yet</b><span>Create a consultation linked to a patient record.</span><Link to="/consultations/new" className="btn secondary small">New consultation</Link></div>}</div>{message&&<div className="success-box">{message}</div>}</>}

export function ConsultationWorkspace() {
  const id = location.pathname.split('/').pop()
  const [data, setData] = useState(null)
  const [notes, setNotes] = useState('')
  const [transcript, setTranscript] = useState('')
  const [file, setFile] = useState(null)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function load() {
    try {
      const consultation = (await api.get(`/consultations/${id}`)).data
      setData(consultation)
      setNotes(consultation.notes || '')
      setTranscript(consultation.transcript?.text || '')
      setError('')
    } catch (e) {
      setError(e.response?.data?.detail || 'Consultation not found or access denied')
    }
  }

  useEffect(() => { load() }, [id])

  async function save() {
    try {
      await api.patch(`/consultations/${id}`, { notes })
      setNotice('Notes saved.')
      await load()
    } catch (e) {
      setError(e.response?.data?.detail || 'Could not save notes')
    }
  }

  async function saveTranscript() {
    try {
      await api.put(`/consultations/${id}/transcript`, { text: transcript })
      setNotice('Transcript saved.')
      await load()
    } catch (e) {
      setError(e.response?.data?.detail || 'Could not save transcript')
    }
  }

  async function transcribe() {
    setBusy(true)
    setError('')
    try {
      const result = await api.post(`/consultations/${id}/transcribe`)
      setTranscript(result.data.text)
      setNotice('Transcription complete. Review the transcript before using it.')
      await load()
      setTranscript(result.data.text)
    } catch (e) {
      setError(e.response?.data?.detail || 'Could not transcribe the stored recording')
    } finally {
      setBusy(false)
    }
  }

  async function upload(event) {
    event.preventDefault()
    if (!file) return
    const body = new FormData()
    body.append('audio', file)
    setBusy(true)
    setError('')
    try {
      await api.post(`/consultations/${id}/audio`, body)
      await load()
      await transcribe()
    } catch (e) {
      setError(e.response?.data?.detail || 'Audio/video upload failed')
    } finally {
      setBusy(false)
    }
  }

  async function complete() {
    try {
      await api.patch(`/consultations/${id}`, { status: 'completed' })
      await load()
    } catch (e) {
      setError(e.response?.data?.detail || 'Could not complete consultation')
    }
  }

  if (error && !data) return <div className="error-box">{error}</div>
  if (!data) return <div className="loading">Loading consultation…</div>

  const locked = data.status === 'completed'
  return (
    <>
      <Link to="/consultations" className="back-link"><ArrowLeft size={16} /> Back to consultations</Link>
      <div className="page-heading">
        <div>
          <div className="eyebrow">CONSULTATION #{data.id}</div>
          <h1>{data.patient?.full_name || `Patient #${data.patient_id}`}</h1>
          <p className="muted">{new Date(data.consulted_at).toLocaleString()} · <span className={`status ${data.status}`}>{data.status}</span></p>
        </div>
        <Link className="btn secondary" to={`/patients/${data.patient_id}`}>Open patient chart</Link>
      </div>
      {error && <div className="error-box">{error}</div>}
      {notice && <div className="success-box">{notice}</div>}
      <div className="workspace-grid">
        <div className="left-stack">
          <section className="card form-card">
            <div className="section-head">
              <div><h2>Consultation notes</h2><p className="muted">Working documentation for this visit</p></div>
            </div>
            <textarea rows="10" disabled={locked} value={notes} onChange={(event) => setNotes(event.target.value)} placeholder="Enter consultation notes…" />
            {!locked && <div className="form-actions">
              <button type="button" className="btn primary" onClick={save}>Save notes</button>
              <button type="button" className="btn secondary" onClick={complete}>Mark completed</button>
            </div>}
          </section>
          <section className="card form-card">
            <div className="section-head">
              <div><h2>Transcript</h2><p className="muted">Offline transcription with Faster-Whisper. Review before saving.</p></div>
              <Mic size={18} className="muted" />
            </div>
            <textarea rows="8" disabled={locked || busy} value={transcript} onChange={(event) => setTranscript(event.target.value)} placeholder="Paste or type a reviewed transcript…" />
            {!locked && <button type="button" className="btn secondary" disabled={busy || !transcript.trim()} onClick={saveTranscript}>Save transcript</button>}
            <form className="upload-row" onSubmit={upload}>
              <input type="file" accept="audio/*,video/*,.m4a,.mp3,.wav,.ogg,.webm,.mp4,.mov,.mkv,.avi" disabled={locked || busy} onChange={(event) => setFile(event.target.files?.[0])} />
              {!locked && <button className="btn secondary small" disabled={!file || busy}>{busy ? 'Transcribing…' : 'Transcribe audio/video'}</button>}
            </form>
            {data.audio_filename && <div className="upload-row">
              <span className="muted truncate">Stored locally: {data.audio_filename}</span>
              {!locked && <button type="button" className="btn secondary small" disabled={busy} onClick={transcribe}>Retry transcription</button>}
            </div>}
          </section>
        </div>
        <aside className="right-stack">
          <div className="privacy-card">
            <div className="privacy-icon"><Mic size={18} /></div>
            <div><b>Local audio processing</b><p>Faster-Whisper runs on this computer. The first model download requires internet; cached transcription runs offline.</p></div>
          </div>
          <Link className="btn primary full" to={`/reports/new?patient=${data.patient_id}&consultation=${data.id}`}><FileText size={16} /> Create clinical report</Link>
        </aside>
      </div>
    </>
  )
}
