import { useEffect, useMemo, useState } from 'react'
import {
  Archive,
  BarChart3,
  Bot,
  BrainCircuit,
  ChevronUp,
  LibraryBig,
  LogOut,
  MessagesSquare,
  MoreHorizontal,
  Pencil,
  Plus,
  Search,
  Settings2,
  ShieldCheck,
  Trash2,
  X,
} from 'lucide-react'
import { NavLink, useLocation, useNavigate } from 'react-router-dom'
import { ConfirmDialog } from '@/components/ui/ConfirmDialog'
import { Logo } from '@/components/ui/Logo'
import { Modal } from '@/components/ui/Modal'
import {
  abortChatStream,
  deleteConversation,
  fetchConversations,
  updateConversation,
} from '@/store/chatSlice'
import { logout } from '@/store/authSlice'
import { useAppDispatch, useAppSelector } from '@/store/hooks'
import { addToast, setSidebarOpen } from '@/store/uiSlice'
import { cn, formatDay, initials, toMessage, truncate } from '@/lib/utils'
import type { Conversation } from '@/types'

const navItems = [
  { to: '/chat', label: 'Chat', icon: MessagesSquare },
  { to: '/agents', label: 'Agents', icon: Bot },
  { to: '/knowledge', label: 'Knowledge', icon: LibraryBig },
  { to: '/memory', label: 'Memory', icon: BrainCircuit },
  { to: '/usage', label: 'Usage', icon: BarChart3 },
]

export function Sidebar() {
  const dispatch = useAppDispatch()
  const navigate = useNavigate()
  const location = useLocation()

  const user = useAppSelector((state) => state.auth.user)
  const conversations = useAppSelector((state) => state.chat.conversations)
  const conversationsStatus = useAppSelector((state) => state.chat.conversationsStatus)
  const activeId = useAppSelector((state) => state.chat.activeId)
  const streamingConversationId = useAppSelector(
    (state) => state.chat.streamingConversationId,
  )
  const sidebarOpen = useAppSelector((state) => state.ui.sidebarOpen)

  const [query, setQuery] = useState('')
  const [showArchived, setShowArchived] = useState(false)
  const [openMenu, setOpenMenu] = useState<string | null>(null)
  const [accountOpen, setAccountOpen] = useState(false)
  const [renameTarget, setRenameTarget] = useState<Conversation | null>(null)
  const [renameValue, setRenameValue] = useState('')
  const [saving, setSaving] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<Conversation | null>(null)
  const [deleting, setDeleting] = useState(false)
  const [signingOut, setSigningOut] = useState(false)

  useEffect(() => {
    void dispatch(fetchConversations(showArchived))
  }, [dispatch, showArchived])

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase()
    if (!needle) return conversations
    return conversations.filter((conversation) =>
      conversation.title.toLowerCase().includes(needle),
    )
  }, [conversations, query])

  const groups = useMemo(() => {
    const map = new Map<string, Conversation[]>()
    for (const conversation of filtered) {
      const label = conversation.is_archived ? 'Archived' : formatDay(conversation.updated_at)
      const bucket = map.get(label) ?? []
      bucket.push(conversation)
      map.set(label, bucket)
    }
    return Array.from(map.entries())
  }, [filtered])

  const closeSidebar = () => dispatch(setSidebarOpen(false))

  const openRename = (conversation: Conversation) => {
    setOpenMenu(null)
    setRenameTarget(conversation)
    setRenameValue(conversation.title)
  }

  const submitRename = async () => {
    if (!renameTarget) return
    const title = renameValue.trim()
    if (!title) return
    setSaving(true)
    try {
      await dispatch(updateConversation({ id: renameTarget.id, patch: { title } })).unwrap()
      dispatch(addToast({ message: 'Conversation renamed', tone: 'success' }))
      setRenameTarget(null)
    } catch (error) {
      dispatch(addToast({ message: toMessage(error), tone: 'error' }))
    } finally {
      setSaving(false)
    }
  }

  const toggleArchive = async (conversation: Conversation) => {
    setOpenMenu(null)
    try {
      await dispatch(
        updateConversation({
          id: conversation.id,
          patch: { is_archived: !conversation.is_archived },
        }),
      ).unwrap()
      dispatch(
        addToast({
          message: conversation.is_archived ? 'Conversation restored' : 'Conversation archived',
          tone: 'success',
        }),
      )
      if (!conversation.is_archived && activeId === conversation.id) {
        navigate('/chat')
      }
    } catch (error) {
      dispatch(addToast({ message: toMessage(error), tone: 'error' }))
    }
  }

  const confirmDelete = async () => {
    if (!deleteTarget) return
    setDeleting(true)
    try {
      await dispatch(deleteConversation(deleteTarget.id)).unwrap()
      dispatch(addToast({ message: 'Conversation deleted', tone: 'success' }))
      if (activeId === deleteTarget.id) navigate('/chat')
      setDeleteTarget(null)
    } catch (error) {
      dispatch(addToast({ message: toMessage(error), tone: 'error' }))
    } finally {
      setDeleting(false)
    }
  }

  const handleSignOut = async (allSessions: boolean) => {
    setSigningOut(true)
    setAccountOpen(false)
    abortChatStream()
    await dispatch(logout({ allSessions }))
    setSigningOut(false)
    navigate('/login', { replace: true })
    dispatch(
      addToast({
        message: allSessions ? 'Signed out of all sessions' : 'Signed out securely',
        tone: 'success',
      }),
    )
  }

  if (!user) return null

  return (
    <aside className={cn('sidebar', sidebarOpen && 'is-open')}>
      <div className="sidebar-head">
        <Logo to="/chat" />
        <button
          type="button"
          className="icon-btn sidebar-close"
          onClick={closeSidebar}
          aria-label="Close navigation"
        >
          <X size={18} />
        </button>
      </div>

      <button
        type="button"
        className="new-chat-btn"
        onClick={() => {
          navigate('/chat')
          closeSidebar()
        }}
      >
        <span className="new-chat-icon">
          <Plus size={16} />
        </span>
        New conversation
        <span className="kbd">⌘ K</span>
      </button>

      <nav className="sidebar-nav" aria-label="Workspace">
        {navItems.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) => cn('nav-item', isActive && 'is-active')}
            onClick={closeSidebar}
          >
            <Icon size={17} />
            <span>{label}</span>
            {label === 'Chat' && conversations.length > 0 && (
              <span className="nav-count">{conversations.length}</span>
            )}
          </NavLink>
        ))}
        {user.role === 'admin' && (
          <NavLink
            to="/admin"
            className={({ isActive }) => cn('nav-item', isActive && 'is-active')}
            onClick={closeSidebar}
          >
            <ShieldCheck size={17} />
            <span>Admin</span>
            <span className="nav-chip">Admin</span>
          </NavLink>
        )}
      </nav>

      <div className="conv-section">
        <div className="conv-section-head">
          <span>Recent conversations</span>
          <button
            type="button"
            className={cn('conv-archive-toggle', showArchived && 'is-active')}
            onClick={() => setShowArchived((value) => !value)}
            title={showArchived ? 'Hide archived conversations' : 'Show archived conversations'}
            aria-pressed={showArchived}
          >
            <Archive size={14} />
          </button>
        </div>

        <label className="conv-search">
          <Search size={14} />
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search conversations"
            aria-label="Search conversations"
          />
          {query && (
            <button
              type="button"
              onClick={() => setQuery('')}
              aria-label="Clear search"
              className="conv-search-clear"
            >
              <X size={12} />
            </button>
          )}
        </label>

        <div className="conv-list">
          {conversationsStatus === 'loading' && conversations.length === 0 && (
            <div className="conv-skeletons" aria-hidden="true">
              <span />
              <span />
              <span />
            </div>
          )}

          {conversationsStatus !== 'loading' && filtered.length === 0 && (
            <div className="conv-empty">
              <p>{query ? 'No matches found.' : 'Your conversations will appear here.'}</p>
            </div>
          )}

          {groups.map(([label, items]) => (
            <div className="conv-group" key={label}>
              <span className="conv-group-label">{label}</span>
              {items.map((conversation) => {
                const isActive = location.pathname === `/chat/${conversation.id}`
                const isStreaming = streamingConversationId === conversation.id
                return (
                  <div
                    key={conversation.id}
                    className={cn('conv-item', isActive && 'is-active')}
                  >
                    <button
                      type="button"
                      className="conv-link"
                      onClick={() => {
                        setOpenMenu(null)
                        navigate(`/chat/${conversation.id}`)
                        closeSidebar()
                      }}
                      title={conversation.title}
                    >
                      <span className={cn('conv-dot', isStreaming && 'is-streaming')} />
                      <span className="conv-title">{truncate(conversation.title, 34)}</span>
                    </button>
                    <button
                      type="button"
                      className="conv-menu-btn"
                      onClick={(event) => {
                        event.stopPropagation()
                        setOpenMenu((value) =>
                          value === conversation.id ? null : conversation.id,
                        )
                      }}
                      aria-label={`Actions for ${conversation.title}`}
                    >
                      <MoreHorizontal size={15} />
                    </button>

                    {openMenu === conversation.id && (
                      <>
                        <button
                          type="button"
                          className="menu-scrim"
                          onClick={() => setOpenMenu(null)}
                          aria-hidden="true"
                          tabIndex={-1}
                        />
                        <div className="conv-menu">
                          <button type="button" onClick={() => openRename(conversation)}>
                            <Pencil size={14} />
                            Rename
                          </button>
                          <button type="button" onClick={() => void toggleArchive(conversation)}>
                            <Archive size={14} />
                            {conversation.is_archived ? 'Restore' : 'Archive'}
                          </button>
                          <button
                            type="button"
                            className="is-danger"
                            onClick={() => {
                              setOpenMenu(null)
                              setDeleteTarget(conversation)
                            }}
                          >
                            <Trash2 size={14} />
                            Delete
                          </button>
                        </div>
                      </>
                    )}
                  </div>
                )
              })}
            </div>
          ))}
        </div>
      </div>

      <div className="sidebar-foot">
        <NavLink
          to="/settings"
          className={({ isActive }) => cn('nav-item nav-item-quiet', isActive && 'is-active')}
          onClick={closeSidebar}
        >
          <Settings2 size={17} />
          <span>Settings</span>
        </NavLink>

        {accountOpen && (
          <>
            <button
              type="button"
              className="menu-scrim"
              onClick={() => setAccountOpen(false)}
              aria-hidden="true"
              tabIndex={-1}
            />
            <div className="account-menu">
              <div className="account-menu-head">
                <strong>{user.full_name || 'Vidhya member'}</strong>
                <span>{user.email}</span>
              </div>
              <button
                type="button"
                onClick={() => {
                  setAccountOpen(false)
                  navigate('/settings')
                }}
              >
                <Settings2 size={14} />
                Account settings
              </button>
              <button type="button" onClick={() => void handleSignOut(false)} disabled={signingOut}>
                <LogOut size={14} />
                Sign out
              </button>
              <button
                type="button"
                className="is-danger"
                onClick={() => void handleSignOut(true)}
                disabled={signingOut}
              >
                <ShieldCheck size={14} />
                Sign out everywhere
              </button>
            </div>
          </>
        )}

        <button
          type="button"
          className={cn('user-card', accountOpen && 'is-open')}
          onClick={() => setAccountOpen((value) => !value)}
        >
          <span className="avatar avatar-gradient">{initials(user.full_name, user.email)}</span>
          <span className="user-card-copy">
            <strong>{user.full_name || 'Vidhya member'}</strong>
            <span>{user.role === 'admin' ? 'Administrator' : 'Member'}</span>
          </span>
          <ChevronUp size={15} className="user-card-chevron" />
        </button>
      </div>

      <Modal
        open={renameTarget !== null}
        onClose={() => setRenameTarget(null)}
        title="Rename conversation"
        size="sm"
        footer={
          <>
            <button type="button" className="btn btn-ghost" onClick={() => setRenameTarget(null)}>
              Cancel
            </button>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => void submitRename()}
              disabled={saving || !renameValue.trim()}
            >
              {saving ? 'Saving…' : 'Save name'}
            </button>
          </>
        }
      >
        <label className="field">
          <span>Conversation title</span>
          <input
            className="input"
            value={renameValue}
            onChange={(event) => setRenameValue(event.target.value)}
            maxLength={255}
            autoFocus
            onKeyDown={(event) => {
              if (event.key === 'Enter') void submitRename()
            }}
          />
        </label>
      </Modal>

      <ConfirmDialog
        open={deleteTarget !== null}
        title="Delete conversation?"
        message={
          <>
            <strong>{deleteTarget?.title}</strong> and all of its messages will be permanently
            removed. This cannot be undone.
          </>
        }
        confirmLabel="Delete conversation"
        busy={deleting}
        onConfirm={() => void confirmDelete()}
        onClose={() => setDeleteTarget(null)}
      />
    </aside>
  )
}
