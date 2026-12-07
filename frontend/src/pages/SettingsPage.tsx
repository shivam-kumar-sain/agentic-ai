import { useState } from 'react'
import {
  CalendarDays,
  Check,
  Copy,
  Database,
  ExternalLink,
  Fingerprint,
  LogOut,
  Mail,
  Moon,
  RefreshCw,
  ShieldCheck,
  Sun,
  UserRound,
} from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { ConfirmDialog } from '@/components/ui/ConfirmDialog'
import { PageHeader } from '@/components/ui/PageHeader'
import { api } from '@/lib/api'
import { cn, copyText, formatDate, initials, toMessage } from '@/lib/utils'
import { logout, refreshProfile } from '@/store/authSlice'
import { useAppDispatch, useAppSelector } from '@/store/hooks'
import { addToast, setTheme } from '@/store/uiSlice'

export function SettingsPage() {
  const dispatch = useAppDispatch()
  const navigate = useNavigate()
  const user = useAppSelector((state) => state.auth.user)
  const theme = useAppSelector((state) => state.ui.theme)

  const [copied, setCopied] = useState(false)
  const [refreshing, setRefreshing] = useState(false)
  const [signingOut, setSigningOut] = useState(false)
  const [confirmAll, setConfirmAll] = useState(false)

  if (!user) return null

  const copyId = async () => {
    const ok = await copyText(user.id)
    if (ok) {
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1600)
    }
  }

  const refresh = async () => {
    setRefreshing(true)
    try {
      await dispatch(refreshProfile()).unwrap()
      dispatch(addToast({ message: 'Profile refreshed', tone: 'success' }))
    } catch (error) {
      dispatch(addToast({ message: toMessage(error), tone: 'error' }))
    } finally {
      setRefreshing(false)
    }
  }

  const signOut = async (allSessions: boolean) => {
    setSigningOut(true)
    await dispatch(logout({ allSessions }))
    setSigningOut(false)
    setConfirmAll(false)
    navigate('/login', { replace: true })
    dispatch(
      addToast({
        message: allSessions ? 'All sessions revoked' : 'Signed out securely',
        tone: 'success',
      }),
    )
  }

  return (
    <div className="page">
      <PageHeader
        eyebrow="Your account"
        title="Settings"
        description="Profile, appearance and session controls for your private workspace."
        actions={
          <button type="button" className="btn btn-ghost" onClick={() => void refresh()}>
            <RefreshCw size={15} className={cn(refreshing && 'spin')} />
            Refresh profile
          </button>
        }
      />

      <div className="settings-grid">
        <section className="panel settings-profile">
          <div className="settings-profile-head">
            <span className="avatar avatar-xl avatar-gradient">
              {initials(user.full_name, user.email)}
            </span>
            <div>
              <h2>{user.full_name || 'Vidhya member'}</h2>
              <p>{user.email}</p>
              <div className="settings-badges">
                <span className={cn('badge', user.role === 'admin' ? 'badge-brand' : 'badge-muted')}>
                  <ShieldCheck size={11} />
                  {user.role === 'admin' ? 'Administrator' : 'Member'}
                </span>
                <span className="badge badge-success">Active</span>
              </div>
            </div>
          </div>

          <div className="settings-rows">
            <div className="settings-row">
              <span>
                <Mail size={14} /> Email
              </span>
              <strong>{user.email}</strong>
            </div>
            <div className="settings-row">
              <span>
                <UserRound size={14} /> Full name
              </span>
              <strong>{user.full_name || 'Not set'}</strong>
            </div>
            <div className="settings-row">
              <span>
                <CalendarDays size={14} /> Member since
              </span>
              <strong>{formatDate(user.created_at)}</strong>
            </div>
            <div className="settings-row">
              <span>
                <Fingerprint size={14} /> User ID
              </span>
              <button type="button" className="copy-value" onClick={() => void copyId()}>
                <code>{user.id.slice(0, 18)}…</code>
                {copied ? <Check size={13} /> : <Copy size={13} />}
              </button>
            </div>
          </div>

          {user.role === 'admin' && (
            <Link to="/admin" className="settings-inline-link">
              <ShieldCheck size={15} />
              Open administration console
            </Link>
          )}
        </section>

        <section className="panel settings-card">
          <div className="panel-head">
            <div>
              <h2>Appearance</h2>
              <p>Choose the atmosphere you think best in.</p>
            </div>
          </div>
          <div className="theme-options">
            <button
              type="button"
              className={cn('theme-option theme-option-dark', theme === 'dark' && 'is-active')}
              onClick={() => dispatch(setTheme('dark'))}
            >
              <span className="theme-preview">
                <span />
                <span />
                <span />
              </span>
              <span className="theme-label">
                <Moon size={14} /> Midnight
                {theme === 'dark' && <Check size={14} />}
              </span>
            </button>
            <button
              type="button"
              className={cn('theme-option theme-option-light', theme === 'light' && 'is-active')}
              onClick={() => dispatch(setTheme('light'))}
            >
              <span className="theme-preview">
                <span />
                <span />
                <span />
              </span>
              <span className="theme-label">
                <Sun size={14} /> Daylight
                {theme === 'light' && <Check size={14} />}
              </span>
            </button>
          </div>
          <p className="settings-hint">
            Your theme is stored locally on this device and applied instantly.
          </p>
        </section>

        <section className="panel settings-card">
          <div className="panel-head">
            <div>
              <h2>Sessions & security</h2>
              <p>Access tokens are short-lived and refresh tokens rotate on every use.</p>
            </div>
          </div>
          <div className="settings-security">
            <div className="security-fact">
              <span className="stat-icon">
                <ShieldCheck size={16} />
              </span>
              <div>
                <strong>Rotating refresh tokens</strong>
                <span>Reuse detection automatically revokes compromised sessions.</span>
              </div>
            </div>
            <div className="security-fact">
              <span className="stat-icon stat-icon-cyan">
                <Fingerprint size={16} />
              </span>
              <div>
                <strong>Per-user data boundary</strong>
                <span>Conversations, documents and memories are scoped to your account.</span>
              </div>
            </div>
          </div>
          <div className="settings-actions">
            <button
              type="button"
              className="btn btn-ghost"
              onClick={() => void signOut(false)}
              disabled={signingOut}
            >
              <LogOut size={15} />
              Sign out
            </button>
            <button
              type="button"
              className="btn btn-danger"
              onClick={() => setConfirmAll(true)}
              disabled={signingOut}
            >
              <ShieldCheck size={15} />
              Sign out of all devices
            </button>
          </div>
        </section>

        <section className="panel settings-card">
          <div className="panel-head">
            <div>
              <h2>Connection</h2>
              <p>The workspace talks directly to your self-hosted API.</p>
            </div>
          </div>
          <div className="settings-rows">
            <div className="settings-row">
              <span>
                <ExternalLink size={14} /> API base
              </span>
              <code>{api.base}</code>
            </div>
            <div className="settings-row">
              <span>
                <Database size={14} /> Storage
              </span>
              <strong>PostgreSQL + Chroma</strong>
            </div>
            <div className="settings-row">
              <span>
                <ShieldCheck size={14} /> Authentication
              </span>
              <strong>JWT · rotating refresh</strong>
            </div>
            <div className="settings-row">
              <span>
                <Fingerprint size={14} /> Workspace
              </span>
              <strong>Vidhya AI 1.0</strong>
            </div>
          </div>
          <a
            className="settings-inline-link"
            href="/docs"
            target="_blank"
            rel="noreferrer noopener"
          >
            <ExternalLink size={15} />
            Open API documentation
          </a>
        </section>
      </div>

      <ConfirmDialog
        open={confirmAll}
        title="Sign out of every device?"
        message="Every active session for this account will be revoked immediately. You will need to sign in again on each device."
        confirmLabel="Revoke all sessions"
        busy={signingOut}
        onConfirm={() => void signOut(true)}
        onClose={() => setConfirmAll(false)}
      />
    </div>
  )
}
