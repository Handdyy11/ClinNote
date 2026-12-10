import React from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Routes, Route } from 'react-router-dom'
import { AuthProvider } from './context/AuthContext'
import Protected from './components/Protected'
import AppLayout from './layouts/AppLayout'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import { Patients, PatientForm, PatientWorkspace } from './pages/Patients'
import Consultations, { ConsultationWorkspace } from './pages/Consultations'
import { Reports, ReportEditor } from './pages/Reports'
import Settings from './pages/Settings'
import PatientEdit from './pages/PatientEdit'
import './styles.css'

function App(){return <AuthProvider><BrowserRouter><Routes><Route path="/login" element={<Login/>}/><Route element={<Protected><AppLayout/></Protected>}><Route index element={<Dashboard/>}/><Route path="patients" element={<Patients/>}/><Route path="patients/new" element={<PatientForm/>}/><Route path="patients/:id/edit" element={<PatientEdit/>}/><Route path="patients/:id" element={<PatientWorkspace/>}/><Route path="consultations" element={<Consultations/>}/><Route path="consultations/new" element={<Consultations/>}/><Route path="consultations/:id" element={<ConsultationWorkspace/>}/><Route path="reports" element={<Reports/>}/><Route path="reports/new" element={<ReportEditor/>}/><Route path="reports/:id" element={<ReportEditor/>}/><Route path="settings" element={<Settings/>}/><Route path="*" element={<Dashboard/>}/></Route></Routes></BrowserRouter></AuthProvider>}

createRoot(document.getElementById('root')).render(<React.StrictMode><App/></React.StrictMode>)
