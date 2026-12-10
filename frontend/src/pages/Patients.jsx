import { useEffect,useState } from 'react'
import { Link,useNavigate,useParams } from 'react-router-dom'
import { Search,Plus,ArrowLeft,AlertTriangle,Send,Sparkles,Save,Check } from 'lucide-react'
import api, { explainApiError } from '../services/api'
import VisitTranscription from '../components/VisitTranscription'
import './PatientProfile.css'
export function Patients(){const [rows,setRows]=useState([]),[q,setQ]=useState(''),[err,setErr]=useState('');async function load(){try{setRows((await api.get('/patients',{params:{q:q||undefined}})).data);setErr('')}catch(e){setErr(explainApiError(e,'Could not load patients.'))}}useEffect(()=>{const t=setTimeout(load,200);return()=>clearTimeout(t)},[q]);return <><div className="page-heading"><div><div className="eyebrow">CARE DIRECTORY</div><h1>Patients</h1><p className="muted">Manage your patient records and clinical history.</p></div><Link className="btn primary" to="/patients/new"><Plus size={17}/> Add patient</Link></div><div className="card table-card"><div className="table-toolbar"><div className="searchbox"><Search size={17}/><input value={q} onChange={e=>setQ(e.target.value)} placeholder="Search by patient name or ID"/></div><span className="result-count">{rows.length} patients</span></div>{err&&<div className="error-box">{err}</div>}{rows.length?<div className="table-scroll"><table><thead><tr><th>Patient</th><th>Patient ID</th><th>Date of birth</th><th>Gender</th><th>Phone</th><th></th></tr></thead><tbody>{rows.map(p=><tr key={p.id}><td><Link className="patient-cell" to={`/patients/${p.id}`}><div className="patient-avatar">{p.full_name[0]}</div><b>{p.full_name}</b></Link></td><td><span className="code">{p.patient_code}</span></td><td>{p.date_of_birth}</td><td>{p.gender}</td><td>{p.phone||'—'}</td><td><Link className="row-link" to={`/patients/${p.id}`}>Open <span>→</span></Link></td></tr>)}</tbody></table></div>:<div className="empty"><b>No patients found</b><span>{q?'Try a different name or ID.':'Add your first patient to begin building a clinical record.'}</span>{!q&&<Link className="btn secondary small" to="/patients/new">Add patient</Link>}</div>}</div></>}
export function PatientForm(){const [form,setForm]=useState({full_name:'',date_of_birth:'',gender:'Not specified',phone:'',email:'',blood_group:'',emergency_contact:''}),[error,setError]=useState('');const nav=useNavigate();function change(k,v){setForm({...form,[k]:v})}async function submit(e){e.preventDefault();try{const r=await api.post('/patients',form);nav(`/patients/${r.data.id}`)}catch(e){setError(e.response?.data?.detail||'Could not save patient')}}return <><Link to="/patients" className="back-link"><ArrowLeft size={16}/> Back to patients</Link><div className="narrow"><div className="page-heading"><div><div className="eyebrow">PATIENT RECORD</div><h1>Add a patient</h1><p className="muted">Only synthetic patient information should be used in this development build.</p></div></div><form className="card form-card" onSubmit={submit}><h2>Personal information</h2><div className="form-grid"><label className="span-2">Full name<input required minLength="2" value={form.full_name} onChange={e=>change('full_name',e.target.value)}/></label><label>Date of birth<input type="date" required value={form.date_of_birth} onChange={e=>change('date_of_birth',e.target.value)}/></label><label>Gender<select value={form.gender} onChange={e=>change('gender',e.target.value)}><option>Not specified</option><option>Female</option><option>Male</option><option>Non-binary</option><option>Other</option></select></label><label>Phone<input value={form.phone} onChange={e=>change('phone',e.target.value)}/></label><label>Email<input type="email" value={form.email} onChange={e=>change('email',e.target.value)}/></label><label>Blood group<select value={form.blood_group} onChange={e=>change('blood_group',e.target.value)}><option value="">Unknown</option>{['A+','A-','B+','B-','AB+','AB-','O+','O-'].map(x=><option key={x}>{x}</option>)}</select></label><label>Emergency contact<input value={form.emergency_contact} onChange={e=>change('emergency_contact',e.target.value)} placeholder="Name · relationship · phone"/></label></div>{error&&<div className="error-box">{error}</div>}<div className="form-actions"><Link className="btn secondary" to="/patients">Cancel</Link><button className="btn primary">Save patient</button></div></form></div></>}
const reportFields = [
  ['chief_complaint', 'Chief complaint'],
  ['history_present_illness', 'History of present illness'],
  ['medical_history', 'Medical history'],
  ['clinical_findings', 'Clinical findings'],
  ['diagnosis', 'Diagnosis'],
  ['medications', 'Medications'],
  ['treatment_plan', 'Treatment plan'],
  ['advice', 'Advice'],
  ['follow_up', 'Follow-up'],
]

const emptyReport = () => Object.fromEntries(reportFields.map(([key]) => [key, '']))

export function PatientWorkspace() {
  const { id } = useParams()
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [tab, setTab] = useState('summary')
  const [summary, setSummary] = useState('')
  const [summaryError, setSummaryError] = useState('')
  const [summaryBusy, setSummaryBusy] = useState(false)
  const [allergy, setAllergy] = useState({ substance: '', reaction: '', severity: 'unknown' })
  const [history, setHistory] = useState({ title: '', category: 'condition', details: '' })
  const [consultationId, setConsultationId] = useState('')
  const [transcript, setTranscript] = useState('')
  const [mediaBusy, setMediaBusy] = useState(false)
  const [report, setReport] = useState(null)
  const [reportForm, setReportForm] = useState(emptyReport)
  const [reportBusy, setReportBusy] = useState(false)
  const [question, setQuestion] = useState('')
  const [assistantMessages, setAssistantMessages] = useState([])
  const [assistantBusy, setAssistantBusy] = useState(false)
  const selectedTranscript = data?.consultations.find(
    (item) => String(item.id) === String(consultationId),
  )?.transcript?.text || ''

  async function load() {
    try {
      const result = (await api.get(`/patients/${id}`)).data
      setData(result)
      setError('')
      setReport((current) => {
        if (current) return result.reports.find((item) => item.id === current.id) || current
        return result.reports.find((item) => item.status === 'draft') || result.reports[0] || null
      })
      setConsultationId((current) => (
        result.consultations.some((item) => String(item.id) === String(current))
          ? current
          : String(result.consultations.find((item) => item.status !== 'completed')?.id
            || result.consultations[0]?.id
            || '')
      ))
    } catch (e) {
      setError(e.response?.data?.detail || 'Patient not found or access denied')
    }
  }

  useEffect(() => {
    setData(null)
    setError('')
    setSummary('')
    setSummaryError('')
    setReport(null)
    setReportForm(emptyReport())
    setConsultationId('')
    setTranscript('')
    setAssistantMessages([])
    load()
  }, [id])
  useEffect(() => {
    setTranscript(selectedTranscript)
  }, [consultationId, selectedTranscript])
  useEffect(() => {
    setReportForm(report ? Object.fromEntries(reportFields.map(([key]) => [key, report[key] || ''])) : emptyReport())
  }, [report?.id])
  useEffect(() => {
    if (tab !== 'summary' || !data || summary || summaryBusy || summaryError) return
    let active = true
    setSummaryBusy(true)
    api.post(`/ai/patients/${id}/summary`)
      .then((response) => { if (active) setSummary(response.data.summary) })
      .catch((e) => { if (active) setSummaryError(e.response?.data?.detail || 'Could not create the local AI summary.') })
      .finally(() => { if (active) setSummaryBusy(false) })
    return () => {
      active = false
      setSummaryBusy(false)
    }
  }, [tab, data, id, summary, summaryError])

  async function addRecord(path, body, reset) {
    try {
      await api.post(`/patients/${id}/${path}`, body)
      reset()
      setNotice(path === 'history' ? 'History saved.' : 'Allergy saved.')
      await load()
    } catch (e) {
      setError(e.response?.data?.detail || 'Could not save patient record')
    }
  }

  async function createVisit() {
    setError('')
    try {
      const response = await api.post('/consultations', { patient_id: Number(id), notes: '', status: 'pending' })
      setConsultationId(String(response.data.id))
      setTab('transcript')
      setNotice('New visit created.')
      await load()
      setConsultationId(String(response.data.id))
    } catch (e) {
      setError(e.response?.data?.detail || 'Could not create a visit.')
    }
  }

  async function uploadMedia(file) {
    setMediaBusy(true)
    setError('')
    try {
      let activeId = Number(consultationId)
      if (!activeId) {
        const created = await api.post('/consultations', { patient_id: Number(id), notes: '', status: 'pending' })
        activeId = created.data.id
        setConsultationId(String(activeId))
      }
      const formData = new FormData()
      formData.append('audio', file)
      await api.post(`/consultations/${activeId}/audio`, formData)
      setTab('transcript')
      await load()
      const result = await api.post(`/consultations/${activeId}/transcribe`)
      setTranscript(result.data.text)
      setTab('transcript')
      setNotice('Transcription complete. Review it before using it in a report.')
      await load()
      setConsultationId(String(activeId))
      setTranscript(result.data.text)
    } catch (e) {
      setError(e.response?.data?.detail || 'Could not transcribe this audio/video file.')
    } finally {
      setMediaBusy(false)
    }
  }

  async function transcribeStoredMedia() {
    if (!consultationId) return
    setMediaBusy(true)
    setError('')
    try {
      const result = await api.post(`/consultations/${consultationId}/transcribe`)
      setTranscript(result.data.text)
      setNotice('Transcription complete. Review it before using it in a report.')
      await load()
      setTranscript(result.data.text)
    } catch (e) {
      setError(e.response?.data?.detail || 'Could not transcribe the stored recording.')
    } finally {
      setMediaBusy(false)
    }
  }

  async function saveTranscript() {
    if (!consultationId) return
    try {
      const result = await api.put(`/consultations/${consultationId}/transcript`, { text: transcript })
      setTranscript(result.data.text)
      setNotice('Transcript saved.')
      await load()
    } catch (e) {
      setError(e.response?.data?.detail || 'Could not save transcript.')
    }
  }

  function chooseReport(nextReport) {
    setReport(nextReport)
    setReportForm(nextReport ? Object.fromEntries(reportFields.map(([key]) => [key, nextReport[key] || ''])) : emptyReport())
  }

  async function generateDraft() {
    if (!transcript.trim()) {
      setError('Select or transcribe a visit before generating a report draft.')
      return
    }
    setReportBusy(true)
    setError('')
    try {
      if (report && report.consultation_id !== (consultationId ? Number(consultationId) : null)) {
        setReport(null)
        setReportForm(emptyReport())
      }
      const result = await api.post('/ai/reports/draft', {
        patient_id: Number(id),
        consultation_id: consultationId ? Number(consultationId) : null,
        transcript,
      })
      setReportForm(Object.fromEntries(reportFields.map(([key]) => [key, result.data[key] || ''])))
      setNotice('AI draft generated locally. Review every field before saving or finalising.')
    } catch (e) {
      setError(e.response?.data?.detail || 'Could not generate a local AI draft.')
    } finally {
      setReportBusy(false)
    }
  }

  async function saveReport() {
    setReportBusy(true)
    setError('')
    try {
      const payload = {
        ...reportForm,
        patient_id: Number(id),
        consultation_id: consultationId ? Number(consultationId) : null,
      }
      const result = report
        ? await api.patch(`/reports/${report.id}`, reportForm)
        : await api.post('/reports', payload)
      setReport(result.data)
      setNotice('Draft saved.')
      await load()
    } catch (e) {
      setError(e.response?.data?.detail || 'Could not save report draft.')
    } finally {
      setReportBusy(false)
    }
  }

  async function finaliseReport() {
    if (!window.confirm('Finalise this report? It will become read-only.')) return
    setReportBusy(true)
    setError('')
    try {
      let current = report
      if (current) {
        current = (await api.patch(`/reports/${current.id}`, reportForm)).data
      } else {
        current = (await api.post('/reports', {
          ...reportForm,
          patient_id: Number(id),
          consultation_id: consultationId ? Number(consultationId) : null,
        })).data
      }
      const result = await api.post(`/reports/${current.id}/finalise`)
      setReport(result.data)
      setNotice('Report finalised and locked. Create an amendment to change it.')
      await load()
    } catch (e) {
      setError(e.response?.data?.detail || 'Could not finalise report.')
    } finally {
      setReportBusy(false)
    }
  }

  async function createAmendment() {
    if (!report) return
    setReportBusy(true)
    setError('')
    try {
      const result = await api.post(`/reports/${report.id}/amend`)
      setReport(result.data)
      setNotice('Amendment draft created. Review and save it when ready.')
      await load()
    } catch (e) {
      setError(e.response?.data?.detail || 'Could not create an amendment.')
    } finally {
      setReportBusy(false)
    }
  }

  async function askAssistant(event) {
    event.preventDefault()
    const currentQuestion = question.trim()
    if (!currentQuestion) return
    setAssistantBusy(true)
    setQuestion('')
    setAssistantMessages((messages) => [...messages, { question: currentQuestion, answer: '' }])
    try {
      const result = await api.post(`/ai/patients/${id}/assistant`, { question: currentQuestion })
      setAssistantMessages((messages) => messages.map((message, index) => (
        index === messages.length - 1 ? { ...message, answer: result.data.answer } : message
      )))
    } catch (e) {
      const message = e.response?.data?.detail || 'Could not reach the local clinical assistant.'
      setAssistantMessages((messages) => messages.map((item, index) => (
        index === messages.length - 1 ? { ...item, answer: `Assistant unavailable: ${message}` } : item
      )))
    } finally {
      setAssistantBusy(false)
    }
  }

  if (error && !data) return <div className="error-box">{error}</div>
  if (!data) return <div className="loading">Loading patient record…</div>

  const patient = data.patient
  const age = Math.floor((Date.now() - new Date(patient.date_of_birth)) / 31557600000)
  const activeConsultation = data.consultations.find((item) => String(item.id) === String(consultationId))
  const reportLocked = report?.status === 'finalised'
  const conditionGroups = new Map()
  data.history.forEach((item) => {
    const key = item.title || 'Other history'
    if (!conditionGroups.has(key)) conditionGroups.set(key, [])
    conditionGroups.get(key).push({ type: 'history', item })
  })
  data.reports.forEach((item) => {
    const key = item.diagnosis || item.chief_complaint || 'Clinical reports'
    if (!conditionGroups.has(key)) conditionGroups.set(key, [])
    conditionGroups.get(key).push({ type: 'report', item })
  })

  return (
    <div className="patient-workspace-page">
      <div className="patient-workspace-topbar">
        <Link to="/patients" className="patient-back-link"><ArrowLeft size={16} /> Patient Workspace</Link>
        <div className="patient-workspace-date">{new Date().toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'short', year: 'numeric' })}</div>
      </div>
      <header className="patient-workspace-heading">
        <div className="patient-heading-main">
          <div className="patient-workspace-avatar">{patient.full_name.slice(0, 1)}</div>
          <div>
            <div className="patient-name-line">
              <h1>{patient.full_name}</h1>
              <span className="code">{patient.patient_code}</span>
            </div>
            <p>{age} years · {patient.gender} · Blood group {patient.blood_group || 'unknown'} · {patient.phone || 'No phone recorded'}</p>
            {data.allergies.length > 0 && <p className="patient-allergy-summary">Allergies: {data.allergies.map((item) => item.substance).join(', ')}</p>}
          </div>
        </div>
        <div className="patient-workspace-actions">
          <Link className="btn secondary small" to={`/patients/${patient.id}/edit`}>Edit patient</Link>
          <button type="button" className="btn primary small" onClick={createVisit}><Plus size={15} /> New visit</button>
        </div>
      </header>

      {error && <div className="error-box">{error}</div>}
      {notice && <div className="success-box">{notice}</div>}

      <main className="patient-workspace-grid">
        <section className="patient-panel condition-panel">
          <div className="patient-panel-heading">
            <div>
              <strong>Patient record</strong>
              <span>{patient.patient_code} · {age} yrs · {patient.gender}</span>
            </div>
          </div>
          <div className="condition-panel-scroll">
            <div className="patient-panel-section-title">Conditions & reports</div>
            {conditionGroups.size ? [...conditionGroups.entries()].map(([condition, records]) => (
              <details className="condition-group" key={condition} open>
                <summary>{condition}<span>{records.length}</span></summary>
                {records.map(({ type, item }) => type === 'history' ? (
                  <div className="condition-record" key={`history-${item.id}`}>
                    <span>{new Date(item.recorded_at).toLocaleDateString()}</span>
                    <small>{item.details || item.category}</small>
                  </div>
                ) : (
                  <button
                    type="button"
                    className={`condition-record report-record ${report?.id === item.id ? 'selected' : ''}`}
                    key={`report-${item.id}`}
                    onClick={() => chooseReport(item)}
                  >
                    <span>{new Date(item.updated_at).toLocaleDateString()}</span>
                    <small>{item.status === 'draft' ? 'Editable draft' : 'Read only'} · {item.chief_complaint || 'Clinical report'}</small>
                  </button>
                ))}
              </details>
            )) : <p className="patient-panel-empty">No conditions or reports recorded yet.</p>}
            <div className="patient-inline-add">
              <input
                aria-label="New condition"
                placeholder="New condition"
                value={history.title}
                onChange={(event) => setHistory({ ...history, title: event.target.value })}
              />
              <input
                aria-label="Condition details"
                placeholder="Details (optional)"
                value={history.details}
                onChange={(event) => setHistory({ ...history, details: event.target.value })}
              />
              <button
                type="button"
                className="btn secondary small"
                disabled={!history.title.trim()}
                onClick={() => addRecord('history', history, () => setHistory({ title: '', category: 'condition', details: '' }))}
              >
                <Plus size={14} /> Add condition
              </button>
            </div>
            <div className="patient-panel-section-title">Allergies</div>
            {data.allergies.length ? data.allergies.map((item) => (
              <div className="patient-allergy-row" key={item.id}>
                <AlertTriangle size={14} />
                <span><b>{item.substance}</b><small>{item.reaction || 'Reaction not recorded'} · {item.severity}</small></span>
              </div>
            )) : <p className="patient-panel-empty">No known allergies recorded.</p>}
            <div className="patient-inline-add">
              <input
                aria-label="New allergy"
                placeholder="Substance"
                value={allergy.substance}
                onChange={(event) => setAllergy({ ...allergy, substance: event.target.value })}
              />
              <input
                aria-label="Allergy reaction"
                placeholder="Reaction"
                value={allergy.reaction}
                onChange={(event) => setAllergy({ ...allergy, reaction: event.target.value })}
              />
              <select value={allergy.severity} onChange={(event) => setAllergy({ ...allergy, severity: event.target.value })}>
                <option value="unknown">Severity</option><option value="mild">Mild</option><option value="moderate">Moderate</option><option value="severe">Severe</option>
              </select>
              <button
                type="button"
                className="btn secondary small"
                disabled={!allergy.substance.trim()}
                onClick={() => addRecord('allergies', allergy, () => setAllergy({ substance: '', reaction: '', severity: 'unknown' }))}
              >
                <Plus size={14} /> Add allergy
              </button>
            </div>
            <div className="patient-panel-section-title">Medications & contact</div>
            {data.medications.length ? data.medications.map((item) => (
              <div className="patient-detail-row" key={item.id}>
                <span>{item.name}</span><b>{item.dose || 'Dose not recorded'} · {item.active ? 'active' : 'inactive'}</b>
              </div>
            )) : <p className="patient-panel-empty">No medications recorded.</p>}
            <div className="patient-detail-row"><span>Email</span><b>{patient.email || '—'}</b></div>
            <div className="patient-detail-row"><span>Emergency contact</span><b>{patient.emergency_contact || '—'}</b></div>
          </div>
        </section>

        <section className="patient-panel patient-context-panel">
          <div className="patient-tabs" role="tablist" aria-label="Patient context">
            <button type="button" role="tab" aria-selected={tab === 'summary'} className={tab === 'summary' ? 'active' : ''} onClick={() => setTab('summary')}>AI Summary</button>
            <button type="button" role="tab" aria-selected={tab === 'transcript'} className={tab === 'transcript' ? 'active' : ''} onClick={() => setTab('transcript')}>Transcript</button>
          </div>
          <div className="patient-context-scroll">
            {tab === 'summary' ? (
              <div className="patient-summary-content">
                <div className="local-ai-banner"><Sparkles size={16} /> Local AI summary · Verify against source records.</div>
                {summaryBusy ? <div className="loading">Creating a private summary with local Ollama…</div> : summaryError ? (
                  <div className="patient-ai-error">
                    <b>Local summary is unavailable</b><span>{summaryError}</span>
                    <button type="button" className="btn secondary small" onClick={() => { setSummaryError(''); setSummary('') }}>Retry</button>
                  </div>
                ) : <div className="patient-summary-text">{summary || 'No summary is available yet.'}</div>}
                <div className="patient-summary-source">
                  <b>Recorded history</b>
                  <span>{data.history.length} history items · {data.reports.length} reports · {data.consultations.length} visits</span>
                </div>
              </div>
            ) : (
              <VisitTranscription
                consultations={data.consultations}
                consultationId={consultationId}
                onSelectConsultation={(value) => {
                  setConsultationId(value)
                  const selected = data.consultations.find((item) => String(item.id) === String(value))
                  setTranscript(selected?.transcript?.text || '')
                }}
                transcript={transcript}
                onTranscriptChange={setTranscript}
                onSave={saveTranscript}
                onUpload={uploadMedia}
                onTranscribe={transcribeStoredMedia}
                busy={mediaBusy}
                locked={activeConsultation?.status === 'completed'}
              />
            )}
          </div>
        </section>

        <section className="patient-panel patient-report-panel">
          <div className="patient-report-heading">
            <div><strong>Current editable report</strong><span>{report?.diagnosis || report?.chief_complaint || 'New visit report'}</span></div>
            <div className="patient-report-heading-actions">
              <button type="button" className="btn secondary small" onClick={() => chooseReport(null)} disabled={reportBusy}><Plus size={13} /> New draft</button>
              <span className={`status ${report?.status || 'draft'}`}>{report?.status || 'Draft'}</span>
            </div>
          </div>
          <div className="patient-report-scroll">
            {reportFields.map(([key, label]) => (
              <label className="patient-report-field" key={key}>
                {label}
                <textarea
                  rows={key === 'chief_complaint' || key === 'diagnosis' ? 2 : 3}
                  disabled={reportLocked || reportBusy}
                  value={reportForm[key]}
                  onChange={(event) => setReportForm({ ...reportForm, [key]: event.target.value })}
                  placeholder={`${label}…`}
                />
              </label>
            ))}
          </div>
          <div className="patient-report-actions">
            {!reportLocked && (
              <>
                <button type="button" className="btn primary small" disabled={reportBusy || !transcript.trim()} onClick={generateDraft}>
                  <Sparkles size={14} /> {reportBusy ? 'Working…' : 'Generate draft from transcript'}
                </button>
                <button type="button" className="btn secondary small" disabled={reportBusy} onClick={saveReport}>
                  <Save size={14} /> Save draft
                </button>
                <button type="button" className="btn finalise-report-btn" disabled={reportBusy} onClick={finaliseReport}>
                  <Check size={14} /> Finalise report
                </button>
              </>
            )}
            {reportLocked && (
              <>
                <span className="patient-finalised-note">Read only · create an amendment to make changes.</span>
                <button type="button" className="btn primary small" disabled={reportBusy} onClick={createAmendment}><Plus size={14} /> Create amendment</button>
              </>
            )}
          </div>
        </section>
      </main>

      <section className="patient-assistant-panel">
        <header><strong>Clinical Assistant</strong><span>Answers only from {patient.full_name}’s recorded data · Local Ollama</span></header>
        <div className="patient-assistant-messages" aria-live="polite">
          {assistantMessages.length ? assistantMessages.map((item, index) => (
            <div className="assistant-message" key={`${index}-${item.question}`}>
              <b>You asked</b><p>{item.question}</p>
              {item.answer ? <><b>Assistant</b><p>{item.answer}</p></> : <p className="muted">Checking this patient’s local record…</p>}
            </div>
          )) : <p className="assistant-placeholder">Ask a question about this patient, or pick a suggestion below.</p>}
        </div>
        <div className="patient-assistant-footer">
          <div className="assistant-suggestions">
            {['Summarise patient history', 'What medications were prescribed previously?', 'Are there any recorded allergies?', 'Compare previous reports'].map((suggestion) => (
              <button type="button" key={suggestion} onClick={() => setQuestion(suggestion)}>{suggestion}</button>
            ))}
          </div>
          <form onSubmit={askAssistant}>
            <input value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="Ask about this patient…" maxLength={1000} />
            <button className="btn finalise-report-btn" disabled={assistantBusy || !question.trim()}><Send size={15} /> Send</button>
          </form>
        </div>
      </section>
    </div>
  )
}
