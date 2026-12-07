import { ArrowLeft, Compass } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Logo } from '@/components/ui/Logo'

export function NotFoundPage() {
  return (
    <div className="notfound">
      <div className="landing-glow landing-glow-a" aria-hidden="true" />
      <Logo />
      <div className="notfound-card">
        <span className="notfound-icon">
          <Compass size={26} />
        </span>
        <span className="notfound-code">404</span>
        <h1>This page drifted out of context.</h1>
        <p>The destination doesn’t exist, or it moved while you were thinking.</p>
        <div className="notfound-actions">
          <Link to="/chat" className="btn btn-primary">
            Go to workspace
          </Link>
          <Link to="/" className="btn btn-ghost">
            <ArrowLeft size={15} /> Back to landing
          </Link>
        </div>
      </div>
    </div>
  )
}
