import {
  ArrowRight,
  BarChart3,
  Bot,
  BrainCircuit,
  Check,
  Database,
  FileText,
  Lock,
  MessagesSquare,
  ShieldCheck,
  Sparkles,
  Zap,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { Logo } from '@/components/ui/Logo'
import { useAppSelector } from '@/store/hooks'

const features = [
  {
    icon: MessagesSquare,
    title: 'Streaming conversations',
    text: 'Token-by-token answers with markdown, code blocks, stop control and persistent history. Every reply feels instant.',
  },
  {
    icon: Bot,
    title: 'Agents that take action',
    text: 'Give an agent a system prompt and tools. Watch it reason, call calculators, search knowledge and remember facts.',
  },
  {
    icon: Database,
    title: 'Grounded knowledge',
    text: 'Upload PDF, Markdown, text or HTML. Vidhya retrieves relevant chunks and cites exactly where answers came from.',
  },
  {
    icon: BrainCircuit,
    title: 'Memory that compounds',
    text: 'Important preferences and facts persist across chats with importance scoring, then surface when they matter.',
  },
  {
    icon: BarChart3,
    title: 'Usage you can see',
    text: 'Track requests, prompt and completion tokens, latency and model mix — no black-box billing surprises.',
  },
  {
    icon: ShieldCheck,
    title: 'Private by architecture',
    text: 'JWT sessions, rotating refresh tokens and per-user scoping across every table, document and vector.',
  },
]

const stats = [
  { value: '4', label: 'built-in agent tools' },
  { value: 'SSE', label: 'real-time streaming' },
  { value: '4', label: 'document formats' },
  { value: '100%', label: 'your infrastructure' },
]

export function LandingPage() {
  const user = useAppSelector((state) => state.auth.user)

  return (
    <div className="landing">
      <div className="landing-glow landing-glow-a" aria-hidden="true" />
      <div className="landing-glow landing-glow-b" aria-hidden="true" />
      <div className="landing-grid" aria-hidden="true" />

      <header className="landing-nav">
        <Logo />
        <nav className="landing-links" aria-label="Product">
          <a href="#features">Features</a>
          <a href="#workflow">How it works</a>
          <a href="#security">Security</a>
        </nav>
        <div className="landing-nav-actions">
          {user ? (
            <Link to="/chat" className="btn btn-primary">
              Open workspace
              <ArrowRight size={15} />
            </Link>
          ) : (
            <>
              <Link to="/login" className="btn btn-ghost">
                Sign in
              </Link>
              <Link to="/register" className="btn btn-primary">
                Get started
                <ArrowRight size={15} />
              </Link>
            </>
          )}
        </div>
      </header>

      <main>
        <section className="hero">
          <div className="hero-copy">
            <span className="hero-pill">
              <span className="live-dot" />
              Private · Agentic · Streaming
            </span>
            <h1>
              The AI workspace that
              <span className="gradient-text"> remembers your work.</span>
            </h1>
            <p className="hero-sub">
              Chat with an assistant that reasons with tools, retrieves from your documents and
              keeps what matters. A premium interface over an API you fully own.
            </p>
            <div className="hero-actions">
              <Link to={user ? '/chat' : '/register'} className="btn btn-primary btn-lg">
                {user ? 'Continue in workspace' : 'Create your workspace'}
                <ArrowRight size={17} />
              </Link>
              <a href="#features" className="btn btn-ghost btn-lg">
                Explore features
              </a>
            </div>
            <ul className="hero-points">
              <li>
                <Check size={14} /> No credit card
              </li>
              <li>
                <Check size={14} /> Streaming answers
              </li>
              <li>
                <Check size={14} /> One-click agents
              </li>
            </ul>
          </div>

          <div className="hero-visual" aria-label="Vidhya AI workspace preview">
            <div className="mock-window">
              <div className="mock-titlebar">
                <span className="mock-dots">
                  <i />
                  <i />
                  <i />
                </span>
                <span className="mock-title">Vidhya AI · Launch strategy</span>
                <span className="mock-badge">
                  <span className="live-dot" />
                  live
                </span>
              </div>
              <div className="mock-body">
                <div className="mock-user">
                  Draft a 30-day launch plan for our new analytics feature. Ground it in the Q3
                  notes I uploaded.
                </div>
                <div className="mock-assistant">
                  <span className="mock-avatar">
                    <Sparkles size={14} />
                  </span>
                  <div className="mock-assistant-body">
                    <div className="mock-assistant-head">
                      Vidhya AI
                      <span>grounded · 3 sources</span>
                    </div>
                    <p>
                      Here’s a focused path from private beta to a confident launch. I pulled the
                      priorities from <strong>Q3-notes.pdf</strong> and your retention data.
                    </p>
                    <ul className="mock-plan">
                      <li>
                        <span>01</span> Week 1 — instrument activation and define the north star.
                      </li>
                      <li>
                        <span>02</span> Week 2 — ship onboarding checklist and three templates.
                      </li>
                      <li>
                        <span>03</span> Week 3 — private beta with 20 design partners.
                      </li>
                    </ul>
                    <div className="mock-tool">
                      <span className="mock-tool-icon">
                        <Database size={13} />
                      </span>
                      <span>
                        <strong>knowledge_search</strong> · 3 passages · 0.91 relevance
                      </span>
                      <span className="mock-tool-check">
                        <Check size={12} />
                      </span>
                    </div>
                    <div className="mock-sources">
                      <span>
                        <FileText size={11} /> Q3-notes.pdf
                      </span>
                      <span>
                        <FileText size={11} /> retention.csv
                      </span>
                      <span className="mock-typing">
                        <i />
                        <i />
                        <i />
                      </span>
                    </div>
                  </div>
                </div>
              </div>
              <div className="mock-composer">
                <span>Ask a follow-up, or turn this into tasks…</span>
                <span className="mock-send">↑</span>
              </div>
            </div>

            <div className="float-card float-card-memory">
              <span className="float-icon">
                <BrainCircuit size={15} />
              </span>
              <div>
                <strong>Memory updated</strong>
                <span>Prefers concise, decision-first plans.</span>
              </div>
            </div>

            <div className="float-card float-card-agent">
              <span className="float-icon float-icon-cyan">
                <Zap size={15} />
              </span>
              <div>
                <strong>Agent completed</strong>
                <span>calculator · 4 steps · 1.8s</span>
              </div>
            </div>
          </div>
        </section>

        <section className="landing-stats" aria-label="Platform highlights">
          {stats.map((stat) => (
            <div key={stat.label}>
              <strong>{stat.value}</strong>
              <span>{stat.label}</span>
            </div>
          ))}
        </section>

        <section className="features" id="features">
          <div className="section-heading">
            <span className="eyebrow">Everything in one calm surface</span>
            <h2>
              Serious AI infrastructure,
              <br />
              <span className="gradient-text">beautifully human.</span>
            </h2>
            <p>
              The backend handles auth, agents, RAG and usage. The workspace makes it feel
              effortless.
            </p>
          </div>

          <div className="feature-grid">
            {features.map(({ icon: Icon, title, text }) => (
              <article className="feature-card" key={title}>
                <span className="feature-icon">
                  <Icon size={19} />
                </span>
                <h3>{title}</h3>
                <p>{text}</p>
              </article>
            ))}
          </div>
        </section>

        <section className="workflow" id="workflow">
          <div className="section-heading is-left">
            <span className="eyebrow">From documents to decisions</span>
            <h2>Three steps to a smarter workspace.</h2>
          </div>
          <div className="workflow-grid">
            <div className="workflow-step">
              <span className="workflow-number">01</span>
              <h3>Bring your knowledge</h3>
              <p>
                Create a library and drop in PDFs, notes or HTML. Vidhya chunks, embeds and indexes
                it privately.
              </p>
            </div>
            <div className="workflow-step">
              <span className="workflow-number">02</span>
              <h3>Shape an agent</h3>
              <p>
                Pick a persona, model and tools. A bounded orchestration loop handles multi-step
                reasoning without runaway costs.
              </p>
            </div>
            <div className="workflow-step">
              <span className="workflow-number">03</span>
              <h3>Ask like a colleague</h3>
              <p>
                Start a conversation, attach your context and get streaming answers with citations
                you can verify.
              </p>
            </div>
          </div>
        </section>

        <section className="security" id="security">
          <div className="security-copy">
            <span className="eyebrow">
              <Lock size={13} /> Built for private data
            </span>
            <h2>Your intelligence layer, fully yours.</h2>
            <p>
              Vidhya runs against your own FastAPI backend, PostgreSQL database and vector store.
              Nothing is shared between workspaces.
            </p>
            <ul className="security-list">
              <li>
                <Check size={14} /> Access and refresh JWTs with rotation and replay detection
              </li>
              <li>
                <Check size={14} /> User-scoped conversations, documents, memories and vectors
              </li>
              <li>
                <Check size={14} /> Sign out everywhere with per-user token versioning
              </li>
              <li>
                <Check size={14} /> Structured audit logs and administrative controls
              </li>
            </ul>
          </div>
          <div className="security-panel">
            <div className="security-panel-head">
              <span className="live-dot" />
              <span>Session health</span>
              <span className="security-chip">All clear</span>
            </div>
            <div className="security-row">
              <span>Access token</span>
              <strong>30 min · rotating</strong>
            </div>
            <div className="security-row">
              <span>Refresh token</span>
              <strong>7 days · replay-safe</strong>
            </div>
            <div className="security-row">
              <span>Data boundary</span>
              <strong>Per user · per workspace</strong>
            </div>
            <div className="security-row">
              <span>Vector store</span>
              <strong>Local Chroma</strong>
            </div>
            <Link to={user ? '/settings' : '/register'} className="security-cta">
              {user ? 'Review security settings' : 'Start securely'}
              <ArrowRight size={15} />
            </Link>
          </div>
        </section>

        <section className="cta-band">
          <div>
            <span className="eyebrow">Ready when you are</span>
            <h2>Give your best thinking a better home.</h2>
            <p>Set up your private workspace in under a minute.</p>
          </div>
          <div className="cta-band-actions">
            <Link to={user ? '/chat' : '/register'} className="btn btn-primary btn-lg">
              {user ? 'Open workspace' : 'Create free workspace'}
              <ArrowRight size={17} />
            </Link>
            <Link to="/login" className="btn btn-ghost btn-lg">
              Sign in
            </Link>
          </div>
        </section>
      </main>

      <footer className="landing-footer">
        <div className="landing-footer-brand">
          <Logo />
          <p>A private agentic AI workspace built on FastAPI, PostgreSQL and Chroma.</p>
        </div>
        <div className="landing-footer-links">
          <a href="#features">Features</a>
          <a href="#security">Security</a>
          <a href="/docs" target="_blank" rel="noreferrer noopener">
            API docs
          </a>
          <Link to="/login">Sign in</Link>
        </div>
        <span className="landing-footer-copy">
          © {new Date().getFullYear()} Vidhya AI
        </span>
      </footer>
    </div>
  )
}
