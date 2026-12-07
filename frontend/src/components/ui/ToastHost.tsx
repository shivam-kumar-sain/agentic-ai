import { useEffect } from 'react'
import { AlertCircle, CheckCircle2, Info, X } from 'lucide-react'
import { useAppDispatch, useAppSelector } from '@/store/hooks'
import { removeToast, type Toast } from '@/store/uiSlice'

const icons = {
  success: CheckCircle2,
  error: AlertCircle,
  info: Info,
}

function ToastItem({ toast }: { toast: Toast }) {
  const dispatch = useAppDispatch()
  const Icon = icons[toast.tone]

  useEffect(() => {
    const timeout = window.setTimeout(() => dispatch(removeToast(toast.id)), 5200)
    return () => window.clearTimeout(timeout)
  }, [dispatch, toast.id])

  return (
    <div className={`toast toast-${toast.tone}`} role="status">
      <Icon size={18} className="toast-icon" />
      <p>{toast.message}</p>
      <button
        type="button"
        className="toast-close"
        onClick={() => dispatch(removeToast(toast.id))}
        aria-label="Dismiss notification"
      >
        <X size={14} />
      </button>
    </div>
  )
}

export function ToastHost() {
  const toasts = useAppSelector((state) => state.ui.toasts)

  return (
    <div className="toast-host" aria-live="polite">
      {toasts.map((toast) => (
        <ToastItem key={toast.id} toast={toast} />
      ))}
    </div>
  )
}
