import { Sparkles } from 'lucide-react'
import { Link } from 'react-router-dom'
import { cn } from '@/lib/utils'

interface LogoProps {
  to?: string
  className?: string
  showWordmark?: boolean
}

export function Logo({ to = '/', className, showWordmark = true }: LogoProps) {
  return (
    <Link to={to} className={cn('logo', className)} aria-label="Vidhya AI home">
      <span className="logo-mark">
        <Sparkles size={18} strokeWidth={2.2} />
      </span>
      {showWordmark && (
        <span className="logo-wordmark">
          Vidhya<span className="logo-dot">AI</span>
        </span>
      )}
    </Link>
  )
}
