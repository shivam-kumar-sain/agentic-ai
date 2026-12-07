import { Loader2 } from 'lucide-react'
import { cn } from '@/lib/utils'

export function Spinner({ className, size = 18 }: { className?: string; size?: number }) {
  return <Loader2 size={size} className={cn('spin', className)} aria-label="Loading" />
}

export function FullPageLoader({ label = 'Preparing your workspace' }: { label?: string }) {
  return (
    <div className="splash">
      <div className="splash-orb" />
      <div className="splash-brand">
        <span className="logo-mark logo-mark-lg">
          <span className="splash-spark">✦</span>
        </span>
        <span className="splash-wordmark">Vidhya</span>
      </div>
      <div className="splash-progress">
        <span />
      </div>
      <p>{label}</p>
    </div>
  )
}
