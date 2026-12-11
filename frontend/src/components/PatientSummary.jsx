import { useEffect, useState } from 'react'
import { AlertTriangle, ExternalLink, RefreshCw, Sparkles } from 'lucide-react'
import api from '../services/api'
import { openDocumentFile } from './PatientDocuments'

const formatDate = (value) => new Date(value).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })

const READINGS = [
  ['BP', /\bBP\s*:?\s*(\d{2,3}\/\d{2,3})/i, ''],
  ['HbA1c', /\bHbA1c\s*:?\s*(\d+(?:\.\d+)?)\s*%/i, '%'],
  ['Fasting glucose', /\bfasting (?:blood )?(?:glucose|sugar)\s*:?\s*(\d+)/i, ' mg/dL'],
  ['Weight', /\bweight\s*:?\s*(\d+(?:\.\d+)?)\s*kg/i, ' kg'],
]

// The report behind a dated statement. A signed report is dated by its visit, as the AI reads it.
const dayOf = (value) => String(value || '').slice(0, 10)

function reportDay(report, data) {
  const visit = data.consultations.find((item) => item.id === report.consultation_id)
  return dayOf(visit?.consulted_at || report.created_at)
}

function sourcesOn(day, data, onOpenReport) {
  const superseded = new Set(data.reports.filter((item) => item.status === 'finalised').map((item) => item.amended_from_id))
  return [
    ...data.reports
      .filter((item) => !superseded.has(item.id) && reportDay(item, data) === day)
      .map((item) => ({ key: `report-${item.id}`, label: 'Clinical report', open: () => onOpenReport(item) })),
    ...data.documents
      .filter((item) => item.report_date === day)
      .map((item) => ({ key: `document-${item.id}`, label: item.category, open: () => openDocumentFile(item) })),
  ]
}

function SourceLink({ source, label }) {
  const [failed, setFailed] = useState(false)
  return (
    <button
      type="button"
      className="source-link"
      title={failed ? 'Could not open this report' : `Open the source: ${source.label}`}
      onClick={() => Promise.resolve(source.open()).then(() => setFailed(false), () => setFailed(true))}
    >
      <ExternalLink size={10} /> {failed ? 'Could not open' : (label || source.label)}
    </button>
  )
}

// Allergies, medications, readings and the last plan come straight from the record (not the model),
// so they appear immediately and cannot be dropped or altered by the AI.
function RecordedFacts({ data, onOpenReport, children }) {
  const medications = data.medications.filter((item) => item.active)
  // Newest first; only the reports that have something to point out.
  const reportResults = data.documents.filter((item) => item.abnormal.length || item.impression).slice(0, 3)
  const superseded = new Set(data.reports.filter((item) => item.status === 'finalised').map((item) => item.amended_from_id))
  const lastSigned = data.reports
    .filter((item) => item.status === 'finalised' && !superseded.has(item.id))
    .sort((a, b) => b.created_at.localeCompare(a.created_at))
  const latest = lastSigned[0]
  const trends = READINGS.map(([label, pattern, unit]) => ({
    label,
    values: [...lastSigned].reverse()
      .map((item) => ({ id: item.id, date: item.created_at, value: item.clinical_findings?.match(pattern)?.[1] }))
      .filter((item) => item.value)
      .slice(-5),
    unit,
  })).filter((item) => item.values.length > 1)

  return (
    <>
      <div className={`summary-block ${data.allergies.length ? 'summary-alert' : ''}`}>
        <b>{data.allergies.length > 0 && <AlertTriangle size={12} />} Allergies</b>
        {data.allergies.length ? data.allergies.map((item) => (
          <span key={item.id}>{item.substance} · {item.reaction || 'reaction not recorded'} · {item.severity}</span>
        )) : <span>None recorded</span>}
      </div>
      {reportResults.length > 0 && (
        <div className="summary-block summary-alert">
          <b><AlertTriangle size={12} /> From uploaded reports</b>
          {reportResults.map((item) => (
            <span key={item.id}>
              <strong>{item.category} · {formatDate(`${item.report_date}T00:00:00`)}</strong>
              <SourceLink source={{ label: item.category, open: () => openDocumentFile(item) }} label="Open report" />
              {item.abnormal.map((line) => <span key={line} className="summary-result">{line}</span>)}
              {item.impression && <span className="summary-result">Impression: {item.impression}</span>}
            </span>
          ))}
        </div>
      )}
      {children}
      <div className="summary-block">
        <b>Current medications</b>
        {medications.length ? medications.map((item) => (
          <span key={item.id}>{[item.name, item.dose, item.instructions].filter(Boolean).join(' · ')}</span>
        )) : <span>None recorded</span>}
      </div>
      {trends.length > 0 && (
        <div className="summary-block">
          <b>Readings across signed reports</b>
          {trends.map((trend) => (
            <span key={trend.label}>
              <strong>{trend.label}</strong>{' '}
              {trend.values.map((item, index) => (
                <span key={item.id} title={formatDate(item.date)}>
                  {index > 0 && ' → '}
                  <button
                    type="button"
                    className="source-link source-value"
                    title={`Open the signed report of ${formatDate(item.date)}`}
                    onClick={() => onOpenReport(lastSigned.find((report) => report.id === item.id))}
                  >{item.value}{trend.unit}</button>
                </span>
              ))}
            </span>
          ))}
        </div>
      )}
      {latest && (latest.treatment_plan || latest.follow_up) && (
        <div className="summary-block">
          <b>
            Plan from last signed report · {formatDate(latest.created_at)}{' '}
            <SourceLink source={{ label: 'Signed report', open: () => onOpenReport(latest) }} label="Open report" />
          </b>
          {latest.treatment_plan && <span>{latest.treatment_plan}</span>}
          {latest.follow_up && <span><em>Follow-up:</em> {latest.follow_up}</span>}
        </div>
      )}
    </>
  )
}

export default function PatientSummary({ patientId, data, onOpenReport }) {
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(true)
  const [seconds, setSeconds] = useState(0)
  const [request, setRequest] = useState({ count: 0, refresh: false })

  // Re-runs when the record is reloaded; the API returns its cached copy if nothing changed.
  useEffect(() => {
    let active = true
    setBusy(true)
    setError('')
    api.post(`/ai/patients/${patientId}/summary`, null, { params: request.refresh ? { refresh: true } : {} })
      .then((response) => { if (active) setResult(response.data) })
      .catch((e) => { if (active) setError(e.response?.data?.detail || 'Could not create the local AI summary.') })
      .finally(() => { if (active) setBusy(false) })
    return () => { active = false }
  }, [patientId, data, request])

  useEffect(() => {
    if (!busy) return undefined
    setSeconds(0)
    const timer = setInterval(() => setSeconds((value) => value + 1), 1000)
    return () => clearInterval(timer)
  }, [busy])

  const summary = result?.summary
  const retry = (refresh) => setRequest((current) => ({ count: current.count + 1, refresh }))

  // The AI overview leans on past reports, so say when there are newer results it may not reflect.
  const lastSignedDate = data.reports.filter((item) => item.status === 'finalised')
    .map((item) => item.created_at.slice(0, 10)).sort().pop() || ''
  const newerResults = data.documents.some((item) => item.abnormal.length && item.report_date > lastSignedDate)

  return (
    <div className="patient-summary-content">
      <div className="local-ai-banner"><Sparkles size={16} /> Generated on this computer by Ollama, with personal details masked · Verify against source records.</div>
      <RecordedFacts data={data} onOpenReport={onOpenReport}>

      {busy && (
        <div className="summary-progress" role="status">
          {summary ? 'Checking for record changes' : 'Reading past reports and writing the summary'}… {seconds}s
          {seconds >= 10 && <small>The first summary can take a minute or two on a laptop. It is saved afterwards.</small>}
        </div>
      )}

      {error && (
        <div className="patient-ai-error">
          <b>Local summary is unavailable</b><span>{error}</span>
          {summary && <span>The summary below is from before this error and may be out of date.</span>}
          <button type="button" className="btn secondary small" onClick={() => retry(false)}>Retry</button>
        </div>
      )}

      {summary && (
        <>
          {result.unverified_figures.length > 0 && (
            <div className="patient-ai-error">
              <b>Check the AI text</b>
              <span>These figures are not in the patient record: {result.unverified_figures.join(', ')}</span>
            </div>
          )}
          <div className="summary-block">
            <b>AI overview</b><span>{summary.overview}</span>
            {newerResults && <span><em>Newer uploaded results are outside range. Check them above.</em></span>}
          </div>
          {summary.observations.length > 0 && (
            <div className="summary-block summary-check">
              <b>Check at this visit</b>
              <ul>{summary.observations.map((item) => <li key={item}>{item}</li>)}</ul>
            </div>
          )}
        </>
      )}

      {result && !summary && !busy && !error && (
        <div className="patient-summary-source"><b>No past reports to summarise yet</b><span>The AI summary appears once this patient has a report or a visit transcript.</span></div>
      )}
      </RecordedFacts>

      {summary && (
        <>
          {summary.conditions.length > 0 && (
            <div className="summary-block">
              <b>Conditions</b>
              {summary.conditions.map((item) => <span key={item.name}><strong>{item.name}</strong> — {item.status}</span>)}
            </div>
          )}
          {summary.timeline.length > 0 && (
            <div className="summary-block">
              <b>Key events</b>
              {summary.timeline.map((item) => (
                <span key={`${item.date}-${item.event}`}>
                  <strong>{formatDate(item.date)}</strong> — {item.event}
                  {sourcesOn(dayOf(item.date), data, onOpenReport).map((source) => <SourceLink key={source.key} source={source} />)}
                </span>
              ))}
            </div>
          )}
          <div className="summary-footer">
            <span>
              Built from {result.sources.reports} report(s) and {result.sources.visits} visit(s)
              {result.sources.documents > 0 && ` and ${result.sources.documents} uploaded report(s)`}
              {result.sources.omitted > 0 && ` · ${result.sources.omitted} older entries left out`}
              {' '}· {result.model} · {new Date(result.generated_at).toLocaleString()}
            </span>
            <button type="button" className="btn secondary small" disabled={busy} onClick={() => retry(true)}><RefreshCw size={12} /> Regenerate</button>
          </div>
        </>
      )}
    </div>
  )
}
