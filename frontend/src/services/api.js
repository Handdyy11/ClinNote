import axios from 'axios'
const api = axios.create({ baseURL: import.meta.env.VITE_API_URL || 'http://localhost:8765/api' })
api.interceptors.request.use(config => { const token = localStorage.getItem('clinnote-token'); if (token) config.headers.Authorization = `Bearer ${token}`; return config })
api.interceptors.response.use(r => r, e => { if (e.response?.status === 401) { localStorage.removeItem('clinnote-token'); localStorage.removeItem('clinnote-doctor'); if (location.pathname !== '/login') location.href = '/login' } return Promise.reject(e) })
export default api

export function explainApiError(error, fallback = 'Could not load data.') {
  if (!error.response) return 'Cannot reach the ClinNote API at http://localhost:8765. Start the backend from the backend folder with: .\\.venv\\Scripts\\Activate.ps1, then uvicorn app.main:app --reload --port 8765.'
  const status = error.response.status
  const detail = error.response.data?.detail
  if (status === 401) return 'Your session expired. Sign in again.'
  if (status === 403) return 'Your account does not have permission to view this data.'
  return `${fallback} The API returned HTTP ${status}${detail ? `: ${detail}` : '.'}`
}
