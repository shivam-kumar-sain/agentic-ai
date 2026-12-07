import { BookOpen, ChevronRight, Menu, Moon, Sun } from 'lucide-react'
import { useLocation } from 'react-router-dom'
import { api } from '@/lib/api'
import { useAppDispatch, useAppSelector } from '@/store/hooks'
import { setSidebarOpen, toggleTheme } from '@/store/uiSlice'

const pageTitles: Array<{ match: RegExp; label: string; section: string }> = [
  { match: /^\/chat/, label: 'Chat', section: 'Workspace' },
  { match: /^\/agents/, label: 'Agents', section: 'Workspace' },
  { match: /^\/knowledge/, label: 'Knowledge', section: 'Workspace' },
  { match: /^\/memory/, label: 'Memory', section: 'Workspace' },
  { match: /^\/usage/, label: 'Usage', section: 'Insights' },
  { match: /^\/admin/, label: 'Administration', section: 'Insights' },
  { match: /^\/settings/, label: 'Settings', section: 'Account' },
]

function docsUrl(): string {
  if (api.base.startsWith('http')) {
    try {
      return new URL('/docs', api.base).toString()
    } catch {
      return '/docs'
    }
  }
  return '/docs'
}

export function Topbar() {
  const location = useLocation()
  const dispatch = useAppDispatch()
  const theme = useAppSelector((state) => state.ui.theme)
  const conversations = useAppSelector((state) => state.chat.conversations)
  const activeId = useAppSelector((state) => state.chat.activeId)

  const page = pageTitles.find((entry) => entry.match.test(location.pathname))
  const activeConversation =
    location.pathname.startsWith('/chat') && activeId
      ? conversations.find((conversation) => conversation.id === activeId)
      : null

  const title =
    location.pathname.startsWith('/chat') && activeConversation
      ? activeConversation.title
      : page?.label ?? 'Workspace'

  return (
    <header className="topbar">
      <div className="topbar-left">
        <button
          type="button"
          className="icon-btn topbar-menu"
          onClick={() => dispatch(setSidebarOpen(true))}
          aria-label="Open navigation"
        >
          <Menu size={19} />
        </button>
        <div className="topbar-crumb">
          <span>{page?.section ?? 'Workspace'}</span>
          <ChevronRight size={13} />
          <strong>{title}</strong>
        </div>
      </div>

      <div className="topbar-actions">
        <span className="topbar-status" title="Connected to your private backend">
          <span className="live-dot" />
          Private workspace
        </span>
        <a
          className="icon-btn"
          href={docsUrl()}
          target="_blank"
          rel="noreferrer noopener"
          title="API documentation"
          aria-label="Open API documentation"
        >
          <BookOpen size={18} />
        </a>
        <button
          type="button"
          className="icon-btn"
          onClick={() => dispatch(toggleTheme())}
          title={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
          aria-label="Toggle color theme"
        >
          {theme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}
        </button>
      </div>
    </header>
  )
}
