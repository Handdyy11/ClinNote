import { createContext, useContext, useState } from 'react'
import api from '../services/api'
const AuthContext = createContext(null)
export function AuthProvider({ children }) {
  const [doctor, setDoctor] = useState(() => JSON.parse(localStorage.getItem('clinnote-doctor') || 'null'))
  async function login(email, password) { const { data } = await api.post('/auth/login', { email, password }); localStorage.setItem('clinnote-token', data.access_token); localStorage.setItem('clinnote-doctor', JSON.stringify(data.doctor)); setDoctor(data.doctor) }
  async function register(name, email, password) { const { data } = await api.post('/auth/register', { name, email, password }); localStorage.setItem('clinnote-token', data.access_token); localStorage.setItem('clinnote-doctor', JSON.stringify(data.doctor)); setDoctor(data.doctor) }
  function logout() { localStorage.removeItem('clinnote-token'); localStorage.removeItem('clinnote-doctor'); setDoctor(null) }
  return <AuthContext.Provider value={{ doctor, login, register, logout }}>{children}</AuthContext.Provider>
}
export const useAuth = () => useContext(AuthContext)
