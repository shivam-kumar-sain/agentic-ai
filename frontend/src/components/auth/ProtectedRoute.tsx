import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { FullPageLoader } from '@/components/ui/Spinner'
import { useAppSelector } from '@/store/hooks'

export function ProtectedRoute() {
  const user = useAppSelector((state) => state.auth.user)
  const bootstrapped = useAppSelector((state) => state.auth.bootstrapped)
  const location = useLocation()

  if (!bootstrapped) {
    return <FullPageLoader label="Restoring your session" />
  }

  if (!user) {
    return (
      <Navigate
        to="/login"
        replace
        state={{ from: `${location.pathname}${location.search}` }}
      />
    )
  }

  return <Outlet />
}

export function GuestRoute() {
  const user = useAppSelector((state) => state.auth.user)
  const bootstrapped = useAppSelector((state) => state.auth.bootstrapped)

  if (!bootstrapped && user) {
    return <FullPageLoader label="Opening your workspace" />
  }

  if (user) {
    return <Navigate to="/chat" replace />
  }

  return <Outlet />
}
