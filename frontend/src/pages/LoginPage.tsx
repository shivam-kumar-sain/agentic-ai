import { useEffect, useState } from 'react'
import { AlertCircle, ArrowRight, Eye, EyeOff, Lock, Mail } from 'lucide-react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { AuthLayout } from '@/components/auth/AuthLayout'
import { Spinner } from '@/components/ui/Spinner'
import { clearAuthError, login } from '@/store/authSlice'
import { useAppDispatch, useAppSelector } from '@/store/hooks'

export function LoginPage() {
  const dispatch = useAppDispatch()
  const navigate = useNavigate()
  const location = useLocation()
  const status = useAppSelector((state) => state.auth.status)
  const error = useAppSelector((state) => state.auth.error)

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)

  const loading = status === 'loading'
  const from = (location.state as { from?: string } | null)?.from
  const destination = from && from.startsWith('/') ? from : '/chat'

  useEffect(() => {
    return () => {
      dispatch(clearAuthError())
    }
  }, [dispatch])

  const submit = async (event: React.FormEvent) => {
    event.preventDefault()
    if (loading || !email.trim() || !password) return
    try {
      await dispatch(login({ email: email.trim(), password })).unwrap()
      navigate(destination, { replace: true })
    } catch {
      // The error is rendered from the auth slice.
    }
  }

  return (
    <AuthLayout
      title="Welcome back"
      subtitle="Sign in to your private workspace to continue where you left off."
      footer={
        <p>
          New to Vidhya? <Link to="/register">Create your workspace</Link>
        </p>
      }
    >
      <form className="auth-form" onSubmit={(event) => void submit(event)}>
        {error && (
          <div className="alert alert-error">
            <AlertCircle size={16} />
            <span>{error}</span>
          </div>
        )}

        <label className="field">
          <span>Email address</span>
          <div className="input-with-icon">
            <Mail size={16} />
            <input
              className="input"
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder="you@company.com"
              autoComplete="email"
              required
              autoFocus
            />
          </div>
        </label>

        <label className="field">
          <span>Password</span>
          <div className="input-with-icon has-action">
            <Lock size={16} />
            <input
              className="input"
              type={showPassword ? 'text' : 'password'}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="Enter your password"
              autoComplete="current-password"
              required
            />
            <button
              type="button"
              className="input-action"
              onClick={() => setShowPassword((value) => !value)}
              aria-label={showPassword ? 'Hide password' : 'Show password'}
            >
              {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
            </button>
          </div>
        </label>

        <button type="submit" className="btn btn-primary btn-lg btn-block" disabled={loading}>
          {loading ? <Spinner size={16} /> : <ArrowRight size={16} />}
          {loading ? 'Signing in…' : 'Sign in to workspace'}
        </button>

        <p className="auth-note">
          Sessions are encrypted with JWT access and rotating refresh tokens. Your credentials
          never leave your deployment.
        </p>
      </form>
    </AuthLayout>
  )
}
