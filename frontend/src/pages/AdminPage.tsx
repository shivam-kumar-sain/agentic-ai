import { useEffect, useState } from 'react'
import {
  AlertCircle,
  RefreshCw,
  ScrollText,
  ShieldCheck,
  Users,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { EmptyState } from '@/components/ui/EmptyState'
import { PageHeader } from '@/components/ui/PageHeader'
import { Spinner } from '@/components/ui/Spinner'
import {
  fetchAuditLogs,
  fetchUsers,
  setUserStatus,
} from '@/store/adminSlice'
import { useAppDispatch, useAppSelector } from '@/store/hooks'
import { addToast } from '@/store/uiSlice'
import {
  cn,
  formatDate,
  formatDateTime,
  initials,
  toMessage,
} from '@/lib/utils'
import type { User } from '@/types'

type Tab = 'users' | 'audit'

export function AdminPage() {
  const dispatch = useAppDispatch()
  const currentUser = useAppSelector((state) => state.auth.user)
  const users = useAppSelector((state) => state.admin.users)
  const usersStatus = useAppSelector((state) => state.admin.usersStatus)
  const usersError = useAppSelector((state) => state.admin.usersError)
  const auditLogs = useAppSelector((state) => state.admin.auditLogs)
  const auditStatus = useAppSelector((state) => state.admin.auditStatus)
  const auditError = useAppSelector((state) => state.admin.auditError)

  const [tab, setTab] = useState<Tab>('users')
  const [updatingId, setUpdatingId] = useState<string | null>(null)
  const [refreshing, setRefreshing] = useState(false)

  const isAdmin = currentUser?.role === 'admin'

  useEffect(() => {
    if (isAdmin) void dispatch(fetchUsers())
  }, [dispatch, isAdmin])

  useEffect(() => {
    if (isAdmin && tab === 'audit' && auditStatus === 'idle') {
      void dispatch(fetchAuditLogs())
    }
  }, [auditStatus, dispatch, isAdmin, tab])

  if (!isAdmin) {
    return (
      <div className="page">
        <PageHeader
          eyebrow="Restricted"
          title="Administration"
          description="Only workspace administrators can manage members and inspect audit logs."
        />
        <div className="locked-panel">
          <span className="locked-icon">
            <ShieldCheck size={26} />
          </span>
          <h2>Administrator access required</h2>
          <p>
            Your account is signed in as a member. Ask an administrator to elevate your role if
            you need access to this area.
          </p>
          <Link to="/chat" className="btn btn-primary">
            Back to chat
          </Link>
        </div>
      </div>
    )
  }

  const toggleStatus = async (target: User) => {
    setUpdatingId(target.id)
    try {
      await dispatch(
        setUserStatus({ id: target.id, isActive: !target.is_active }),
      ).unwrap()
      dispatch(
        addToast({
          message: `${target.full_name || target.email} is now ${
            target.is_active ? 'deactivated' : 'active'
          }`,
          tone: 'success',
        }),
      )
    } catch (error) {
      dispatch(addToast({ message: toMessage(error), tone: 'error' }))
    } finally {
      setUpdatingId(null)
    }
  }

  const refresh = async () => {
    setRefreshing(true)
    if (tab === 'users') await dispatch(fetchUsers())
    else await dispatch(fetchAuditLogs())
    setRefreshing(false)
  }

  return (
    <div className="page">
      <PageHeader
        eyebrow="Workspace governance"
        title="Administration"
        description="Manage member access and review a chronological trail of account activity."
        actions={
          <button type="button" className="btn btn-ghost" onClick={() => void refresh()}>
            <RefreshCw size={15} className={cn(refreshing && 'spin')} />
            Refresh
          </button>
        }
      />

      <div className="agent-toolbar">
        <div className="segmented">
          <button
            type="button"
            className={cn(tab === 'users' && 'is-active')}
            onClick={() => setTab('users')}
          >
            <Users size={15} /> Members <span>{users.length}</span>
          </button>
          <button
            type="button"
            className={cn(tab === 'audit' && 'is-active')}
            onClick={() => setTab('audit')}
          >
            <ScrollText size={15} /> Audit trail <span>{auditLogs.length}</span>
          </button>
        </div>
        <span className="agent-toolbar-hint">Every sign-in, admin action and mutation is logged</span>
      </div>

      {tab === 'users' && (
        <>
          {usersError && (
            <div className="alert alert-error">
              <AlertCircle size={16} />
              <span>{usersError}</span>
              <button
                type="button"
                className="alert-action"
                onClick={() => void dispatch(fetchUsers())}
              >
                Retry
              </button>
            </div>
          )}

          {usersStatus === 'loading' && users.length === 0 ? (
            <div className="panel-loading">
              <Spinner size={22} />
              Loading members…
            </div>
          ) : users.length === 0 ? (
            <EmptyState
              icon={Users}
              title="No members found"
              description="Accounts will appear here as members join your workspace."
            />
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Member</th>
                    <th>Role</th>
                    <th>Status</th>
                    <th>Joined</th>
                    <th className="is-right">Access</th>
                  </tr>
                </thead>
                <tbody>
                  {users.map((member) => {
                    const isSelf = member.id === currentUser?.id
                    return (
                      <tr key={member.id}>
                        <td>
                          <div className="table-user">
                            <span className="avatar avatar-sm">
                              {initials(member.full_name, member.email)}
                            </span>
                            <div>
                              <strong>{member.full_name || 'Unnamed member'}</strong>
                              <span>{member.email}</span>
                            </div>
                          </div>
                        </td>
                        <td>
                          <span
                            className={cn(
                              'badge',
                              member.role === 'admin' ? 'badge-brand' : 'badge-muted',
                            )}
                          >
                            {member.role}
                          </span>
                        </td>
                        <td>
                          <span
                            className={cn(
                              'badge',
                              member.is_active ? 'badge-success' : 'badge-error',
                            )}
                          >
                            {member.is_active ? 'Active' : 'Disabled'}
                          </span>
                        </td>
                        <td>{formatDate(member.created_at)}</td>
                        <td className="is-right">
                          <button
                            type="button"
                            className={cn('status-toggle', member.is_active && 'is-on')}
                            onClick={() => void toggleStatus(member)}
                            disabled={isSelf || updatingId === member.id}
                            aria-label={
                              member.is_active
                                ? `Deactivate ${member.email}`
                                : `Activate ${member.email}`
                            }
                            aria-checked={member.is_active}
                            role="switch"
                            title={isSelf ? 'You cannot change your own access here' : undefined}
                          >
                            <span className="status-toggle-knob">
                              {updatingId === member.id && <Spinner size={10} />}
                            </span>
                          </button>
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}

      {tab === 'audit' && (
        <>
          {auditError && (
            <div className="alert alert-error">
              <AlertCircle size={16} />
              <span>{auditError}</span>
              <button
                type="button"
                className="alert-action"
                onClick={() => void dispatch(fetchAuditLogs())}
              >
                Retry
              </button>
            </div>
          )}

          {auditStatus === 'loading' && auditLogs.length === 0 ? (
            <div className="panel-loading">
              <Spinner size={22} />
              Loading audit trail…
            </div>
          ) : auditLogs.length === 0 ? (
            <EmptyState
              icon={ScrollText}
              title="No audit events yet"
              description="Authentication, administrative changes and workspace mutations will be recorded here."
            />
          ) : (
            <div className="audit-list">
              {auditLogs.map((log) => (
                <article className="audit-row" key={log.id}>
                  <span className="audit-marker" />
                  <div className="audit-main">
                    <div className="audit-head">
                      <strong>{log.action.replaceAll('_', ' ')}</strong>
                      <span>{formatDateTime(log.created_at)}</span>
                    </div>
                    <div className="audit-meta">
                      {log.user_id && <span>user {log.user_id.slice(0, 8)}…</span>}
                      {log.resource_type && (
                        <span>
                          {log.resource_type}
                          {log.resource_id ? ` · ${log.resource_id.slice(0, 10)}…` : ''}
                        </span>
                      )}
                      {log.ip_address && <span>{log.ip_address}</span>}
                    </div>
                  </div>
                </article>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  )
}
