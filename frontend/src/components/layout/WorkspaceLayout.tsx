import { useEffect } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import { Sidebar } from '@/components/layout/Sidebar'
import { Topbar } from '@/components/layout/Topbar'
import { cn } from '@/lib/utils'
import { useAppDispatch, useAppSelector } from '@/store/hooks'
import { setSidebarOpen } from '@/store/uiSlice'

export function WorkspaceLayout() {
  const location = useLocation()
  const dispatch = useAppDispatch()
  const sidebarOpen = useAppSelector((state) => state.ui.sidebarOpen)
  const isChat = location.pathname.startsWith('/chat')

  useEffect(() => {
    dispatch(setSidebarOpen(false))
  }, [dispatch, location.pathname])

  return (
    <div className="workspace">
      <Sidebar />
      {sidebarOpen && (
        <button
          type="button"
          className="sidebar-scrim"
          onClick={() => dispatch(setSidebarOpen(false))}
          aria-label="Close navigation"
        />
      )}
      <div className="workspace-main">
        <Topbar />
        <main className={cn('workspace-content', isChat && 'is-chat')}>
          <Outlet />
        </main>
      </div>
    </div>
  )
}
