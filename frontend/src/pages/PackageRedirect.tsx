import { Navigate, useParams } from 'react-router'
import { CURRENT_VERSION, paths } from '../paths'

export function PackageRedirect() {
  const { teamName = '', packageName = '' } = useParams()
  return (
    <Navigate
      to={paths.rules(teamName, packageName, CURRENT_VERSION)}
      replace
    />
  )
}
