import { Navigate } from 'react-router'
import { paths } from '../paths'

export function CallbackPage() {
  return <Navigate to={paths.login} replace />
}
