import { Navigate, useParams } from 'react-router'
import { CURRENT_VERSION, paths } from '../paths'

export function PackageRedirect() {
  const { teamId = '', packageId = '' } = useParams()
  return (
    <Navigate
      to={paths.rules(teamId, packageId, CURRENT_VERSION)}
      replace
    />
  )
}
