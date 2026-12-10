import { Navigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
export default function Protected({ children }) { const { doctor } = useAuth(); return doctor ? children : <Navigate to="/login" replace /> }
