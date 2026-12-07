import { useEffect, useState } from 'react'
import { AlertCircle, ArrowRight, Eye, EyeOff, Lock, Mail, UserRound } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { AuthLayout } from '@/components/auth/AuthLayout'
import { Spinner } from '@/components/ui/Spinner'
import { clearAuthError, register } from '@/store/authSlice'
import { useAppDispatch, useAppSelector } from '@/store/hooks'

export function RegisterPage() {
  const dispatch = useAppDispatch()
  const navigate = useNavigate()
  const status = useAppSelector((state) => state.auth.status)
  const error = useAppSelector((state) => state.auth.error)

  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [localError, setLocalError] = useState<string | null>(null)

  const loading = status === 'loading'

  useEffect(() => {
    return () => {
      dispatch(clearAuthError())
    }
  }, [dispatch])

  const submit = async (event: React.FormEvent) => {
    event.preventDefault()
    setLocalError(null)
    if (loading) return
    if (password.length < 8) {
      setLocalError('Use at least 8 characters for your password.')
      return
    }
    if (password !== confirm) {
      setLocalError('Those passwords do not match yet.')
      return
    }
    try {
      await dispatch(
        register({ email: email.trim(), password, full_name: fullName.trim() }),
      ).unwrap()
      navigate('/chat', { replace: true })
    } catch {
      // The error is rendered from the auth slice.
    }
  }

  return (
    <AuthLayout
      title="Create your workspace"
      subtitle="A calm, private home for your conversations, documents and agents."
      footer={
        <p>
          Already have an account? <Link to="/login">Sign in</Link>
        </p>
      }
    >
      <form className="auth-form" onSubmit={(event) => void submit(event)}>
        {(error || localError) && (
          <div className="alert alert-error">
            <AlertCircle size={16} />
            <span>{localError ?? error}</span>
          </div>
        )}

        <label className="field">
          <span>Full name</span>
          <div className="input-with-icon">
            <UserRound size={16} />
            <input
              className="input"
              value={fullName}
              onChange={(event) => setFullName(event.target.value)}
              placeholder="Ada Lovelace"
              autoComplete="name"
              maxLength={255}
              required
              autoFocus
            />
          </div>
        </label>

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
            />
          </div>
        </label>

        <div className="field-row">
          <label className="field">
            <span>Password</span>
            <div className="input-with-icon has-action">
              <Lock size={16} />
              <input
                className="input"
                type={showPassword ? 'text' : 'password'}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                placeholder="At least 8 characters"
                autoComplete="new-password"
                minLength={8}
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

          <label className="field">
            <span>Confirm password</span>
            <div className="input-with-icon">
              <Lock size={16} />
              <input
                className="input"
                type={showPassword ? 'text' : 'password'}
                value={confirm}
                onChange={(event) => setConfirm(event.target.value)}
                placeholder="Repeat password"
                autoComplete="new-password"
                minLength={8}
                required
              />
            </div>
          </label>
        </div>

        <button type="submit" className="btn btn-primary btn-lg btn-block" disabled={loading}>
          {loading ? <Spinner size={16} /> : <ArrowRight size={16} />}
          {loading ? 'Creating workspace…' : 'Create free workspace'}
        </button>

        <p className="auth-note">
          You’ll start with a private workspace, streaming chat and full access to agents,
          knowledge bases and memory.
        </p>
      </form>
    </AuthLayout>
  )
}
