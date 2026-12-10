import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import api from '../services/api'

const empty = { full_name: '', date_of_birth: '', gender: 'Not specified', phone: '', email: '', blood_group: '', emergency_contact: '' }
export default function PatientEdit() {
  const { id } = useParams(), navigate = useNavigate()
  const [form, setForm] = useState(empty), [error, setError] = useState('')
  useEffect(() => { api.get(`/patients/${id}`).then(({ data }) => setForm(data.patient)).catch(() => setError('Patient not found or access denied')) }, [id])
  function set(key, value) { setForm(current => ({ ...current, [key]: value })) }
  async function submit(event) {
    event.preventDefault(); setError('')
    try { await api.patch(`/patients/${id}`, form); navigate(`/patients/${id}`) }
    catch (e) { setError(e.response?.data?.detail || 'Could not update patient') }
  }
  return <><Link to={`/patients/${id}`} className="back-link"><ArrowLeft size={16}/> Back to patient</Link><div className="narrow"><div className="page-heading"><div><div className="eyebrow">PATIENT RECORD</div><h1>Edit patient</h1><p className="muted">Update patient details and contact information.</p></div></div><form className="card form-card" onSubmit={submit}><div className="form-grid"><label className="span-2">Full name<input required minLength="2" value={form.full_name||''} onChange={e=>set('full_name',e.target.value)}/></label><label>Date of birth<input type="date" required value={form.date_of_birth||''} onChange={e=>set('date_of_birth',e.target.value)}/></label><label>Gender<select value={form.gender||'Not specified'} onChange={e=>set('gender',e.target.value)}>{['Not specified','Female','Male','Non-binary','Other'].map(x=><option key={x}>{x}</option>)}</select></label><label>Phone<input value={form.phone||''} onChange={e=>set('phone',e.target.value)}/></label><label>Email<input type="email" value={form.email||''} onChange={e=>set('email',e.target.value)}/></label><label>Blood group<input value={form.blood_group||''} onChange={e=>set('blood_group',e.target.value)}/></label><label>Emergency contact<input value={form.emergency_contact||''} onChange={e=>set('emergency_contact',e.target.value)}/></label></div>{error&&<div className="error-box">{error}</div>}<div className="form-actions"><Link className="btn secondary" to={`/patients/${id}`}>Cancel</Link><button className="btn primary">Save changes</button></div></form></div></>
}
