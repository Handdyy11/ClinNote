import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Activity,
  ArrowUpRight,
  CalendarCheck,
  ClipboardList,
  Clock3,
  FileText,
  Plus,
  Users,
} from 'lucide-react'
import api, { explainApiError } from '../services/api'
import './Dashboard.css'

const hours = Array.from({ length: 10 }, (_, index) => 8 + index)
const money = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  maximumFractionDigits: 0,
})

function SummaryCard({ icon: Icon, label, value, note, tone }) {
  return (
    <article className="card dash-summary-card">
      <div className={`dash-summary-icon ${tone}`}><Icon size={17} /></div>
      <span className="dash-summary-label">{label}</span>
      <strong className="dash-summary-value">{value ?? '—'}</strong>
      <span className="dash-summary-note">{note}</span>
    </article>
  )
}

function formatTime(value) {
  return new Date(value).toLocaleTimeString([], {
    hour: '2-digit',
    minute: '2-digit',
  })
}

function relativeDate(value) {
  const days = Math.max(0, Math.floor((Date.now() - new Date(value).getTime()) / 86400000))
  if (days === 0) return 'Today'
  if (days === 1) return '1 day ago'
  return `${days} days ago`
}

export default function Dashboard() {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    api.get('/dashboard')
      .then(({ data: result }) => {
        if (active) setData(result)
      })
      .catch((requestError) => {
        if (active) setError(explainApiError(requestError, 'Unable to load dashboard data.'))
      })
    return () => { active = false }
  }, [])

  const appointments = data?.today_appointments || []
  const recentPatients = data?.recent_patients || []
  const completedAmount = data?.income_report?.completed_amount || 0
  const pendingAmount = data?.income_report?.pending_amount || 0
  const totalAmount = completedAmount + pendingAmount
  const completedShare = totalAmount ? (completedAmount / totalAmount) * 100 : 50
  const todayLabel = new Intl.DateTimeFormat('en-IN', {
    weekday: 'long',
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  }).format(new Date())

  return (
    <div className="dashboard-page">
      <div className="dashboard-heading">
        <div>
          <div className="eyebrow">CLINICAL WORKSPACE</div>
          <h1>Dashboard</h1>
          <p className="muted">A clear view of today’s care and patient activity.</p>
        </div>
        <div className="dashboard-heading-actions">
          <span className="dashboard-date">{todayLabel}</span>
          <Link className="btn primary" to="/consultations/new">
            <Plus size={16} /> New consultation
          </Link>
        </div>
      </div>

      {error && <div className="error-box">{error}</div>}

      <section className="dash-summary-grid" aria-label="Practice summary">
        <SummaryCard
          icon={Users}
          label="Treated today"
          value={data?.patients_treated_today}
          note="Completed consultations today"
          tone="teal"
        />
        <SummaryCard
          icon={CalendarCheck}
          label="Treated this week"
          value={data?.treated_this_week}
          note="Completed in the last 7 days"
          tone="blue"
        />
        <SummaryCard
          icon={Clock3}
          label="Pending"
          value={data?.pending_appointments}
          note="Upcoming appointments"
          tone="amber"
        />
        <SummaryCard
          icon={ClipboardList}
          label="Completed"
          value={data?.completed_consultations}
          note="All-time consultations"
          tone="green"
        />
      </section>

      <section className="card dashboard-appointments">
        <div className="dash-panel-heading">
          <div>
            <h2>Today’s appointments</h2>
            <p className="muted">{todayLabel} · {appointments.length} appointments</p>
          </div>
          <div className="appointment-legend" aria-label="Appointment status">
            <span className="legend-pill completed"><i /> Completed</span>
            <span className="legend-pill pending"><i /> Pending</span>
          </div>
        </div>

        {appointments.length ? (
          <div className="appointment-timeline-scroll">
            <div className="appointment-timeline">
              <div className="timeline-hours">
                {hours.map((hour, index) => (
                  <span
                    key={hour}
                    className={index === hours.length - 1 ? 'hour-edge' : ''}
                    style={{ left: `${(index / (hours.length - 1)) * 100}%` }}
                  >
                    {`${String(hour).padStart(2, '0')}:00`}
                  </span>
                ))}
              </div>
              <div className="timeline-grid">
                {hours.slice(0, -1).map((hour, index) => (
                  <i key={hour} style={{ left: `${(index / (hours.length - 1)) * 100}%` }} />
                ))}
                <i className="timeline-end-line" />
              </div>
              {appointments.map((appointment, index) => {
                const date = new Date(appointment.starts_at)
                const minutes = date.getHours() * 60 + date.getMinutes()
                const left = Math.max(0, Math.min(91, ((minutes - 480) / 540) * 100))
                const status = appointment.status === 'completed' ? 'completed' : 'pending'
                return (
                  <Link
                    className={`appointment-chip ${status}`}
                    key={appointment.id}
                    to={`/patients/${appointment.patient_id}`}
                    style={{ left: `${left}%`, top: `${48 + (index % 3) * 43}px` }}
                    title={`${formatTime(appointment.starts_at)} · ${appointment.patient_name}`}
                  >
                    <span className="appointment-chip-time">
                      <i /> {formatTime(appointment.starts_at)}
                    </span>
                    <span className="appointment-chip-name">{appointment.patient_name}</span>
                  </Link>
                )
              })}
            </div>
          </div>
        ) : (
          <div className="dashboard-empty">
            <CalendarCheck size={20} />
            <b>No appointments scheduled today</b>
            <span>Appointments will appear here when they are added.</span>
          </div>
        )}
      </section>

      <div className="dashboard-lower-grid">
        <section className="card recent-patients-panel">
          <div className="dash-panel-heading">
            <div>
              <h2>Recent patient activity</h2>
              <p className="muted">Latest consultation and history updates</p>
            </div>
            <Link className="text-link" to="/patients">
              View patients <ArrowUpRight size={14} />
            </Link>
          </div>
          <div className="recent-patients-scroll">
            <table className="recent-patients-table">
              <thead>
                <tr>
                  <th>Patient ID</th>
                  <th>Name</th>
                  <th>Condition</th>
                  <th>Last updated</th>
                </tr>
              </thead>
              <tbody>
                {recentPatients.map((patient) => (
                  <tr key={`${patient.id}-${patient.last_updated}`}>
                    <td><span className="code">{patient.patient_code}</span></td>
                    <td>
                      <Link to={`/patients/${patient.id}`} className="recent-patient-link">
                        {patient.full_name}
                      </Link>
                    </td>
                    <td>{patient.condition || '—'}</td>
                    <td className="recent-updated">{relativeDate(patient.last_updated)}</td>
                  </tr>
                ))}
                {!recentPatients.length && (
                  <tr><td colSpan="4" className="recent-empty">Patient activity will appear here.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </section>

        <section className="card income-panel">
          <div className="dash-panel-heading">
            <div>
              <h2>Income report</h2>
              <p className="muted">Illustrative demo estimate</p>
            </div>
            <Activity size={17} className="income-heading-icon" />
          </div>
          <div className="income-content">
            <div
              className="income-donut"
              style={{ '--completed-share': `${completedShare}%` }}
              aria-label={`Estimated total ${money.format(totalAmount)}`}
            >
              <div>
                <span>ESTIMATED</span>
                <strong>{money.format(totalAmount)}</strong>
              </div>
            </div>
            <div className="income-breakdown">
              <div className="income-row">
                <span className="income-key completed"><i /> Completed</span>
                <strong>{money.format(completedAmount)}</strong>
                <small>Based on completed visits</small>
              </div>
              <div className="income-row">
                <span className="income-key pending"><i /> Pending</span>
                <strong>{money.format(pendingAmount)}</strong>
                <small>Based on upcoming appointments</small>
              </div>
            </div>
          </div>
          <p className="income-disclaimer">
            Demo estimates only. ClinNote does not currently record billing or payments.
          </p>
        </section>
      </div>

      <div className="dashboard-footer-links">
        <Link to="/consultations"><ClipboardList size={15} /> Consultations</Link>
        <Link to="/reports"><FileText size={15} /> Clinical reports</Link>
      </div>
    </div>
  )
}
