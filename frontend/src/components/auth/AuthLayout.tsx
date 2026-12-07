import type { ReactNode } from 'react'
import { ArrowLeft, BrainCircuit, FileSearch, ShieldCheck, Sparkles } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Logo } from '@/components/ui/Logo'

interface AuthLayoutProps {
  title: string
  subtitle: string
  children: ReactNode
  footer: ReactNode
}

const highlights = [
  {
    icon: Sparkles,
    title: 'Streaming intelligence',
    text: 'Watch answers form token by token with rich markdown and cited sources.',
  },
  {
    icon: FileSearch,
    title: 'Grounded in your knowledge',
    text: 'Bring PDFs, notes and docs into private retrieval-augmented conversations.',
  },
  {
    icon: BrainCircuit,
    title: 'Memory that compounds',
    text: 'Preferences and facts persist, so every conversation starts smarter.',
  },
  {
    icon: ShieldCheck,
    title: 'Private by design',
    text: 'JWT sessions, per-user scoping and an API you fully own.',
  },
]

export function AuthLayout({ title, subtitle, children, footer }: AuthLayoutProps) {
  return (
    <div className="auth-page">
      <div className="auth-aurora" aria-hidden="true" />
      <Link to="/" className="auth-back">
        <ArrowLeft size={15} />
        Back to home
      </Link>

      <section className="auth-showcase">
        <Logo />
        <div className="auth-showcase-copy">
          <span className="eyebrow">
            <span className="live-dot" />
            Private agentic workspace
          </span>
          <h1>
            Meet the assistant that <span className="gradient-text">remembers your work.</span>
          </h1>
          <p>
            One calm workspace for streaming chat, autonomous agents, retrieval over your
            documents and durable memory.
          </p>
        </div>

        <ul className="auth-highlights">
          {highlights.map(({ icon: Icon, title: itemTitle, text }) => (
            <li key={itemTitle}>
              <span className="auth-highlight-icon">
                <Icon size={16} />
              </span>
              <div>
                <strong>{itemTitle}</strong>
                <p>{text}</p>
              </div>
            </li>
          ))}
        </ul>

        <div className="auth-showcase-foot">
          <span>Vidhya AI</span>
          <span>FastAPI · PostgreSQL · Chroma</span>
        </div>
      </section>

      <section className="auth-panel">
        <div className="auth-card">
          <div className="auth-mobile-brand">
            <Logo />
          </div>
          <header className="auth-card-head">
            <h2>{title}</h2>
            <p>{subtitle}</p>
          </header>
          {children}
          <footer className="auth-card-foot">{footer}</footer>
        </div>
        <p className="auth-legal">
          By continuing you agree to keep your workspace credentials private. Your data stays
          in your own deployment.
        </p>
      </section>
    </div>
  )
}
