import { useEffect, useState } from 'react'
import {
  Activity,
  AlertCircle,
  BarChart3,
  Clock3,
  Layers,
  RefreshCw,
  Zap,
} from 'lucide-react'
import { EmptyState } from '@/components/ui/EmptyState'
import { PageHeader } from '@/components/ui/PageHeader'
import { fetchUsage } from '@/store/usageSlice'
import { useAppDispatch, useAppSelector } from '@/store/hooks'
import { cn, formatNumber, formatSeconds } from '@/lib/utils'

const ranges = [
  { label: '7 days', days: 7 },
  { label: '30 days', days: 30 },
  { label: '90 days', days: 90 },
  { label: 'All time', days: null },
] as const

export function UsagePage() {
  const dispatch = useAppDispatch()
  const summary = useAppSelector((state) => state.usage.summary)
  const status = useAppSelector((state) => state.usage.status)
  const error = useAppSelector((state) => state.usage.error)

  const [days, setDays] = useState<number | null>(30)
  const [refreshing, setRefreshing] = useState(false)

  useEffect(() => {
    const since = days === null ? null : new Date(Date.now() - days * 86_400_000).toISOString()
    void dispatch(fetchUsage(since))
  }, [days, dispatch])

  const refresh = async () => {
    setRefreshing(true)
    const since = days === null ? null : new Date(Date.now() - days * 86_400_000).toISOString()
    await dispatch(fetchUsage(since))
    setRefreshing(false)
  }

  const total = summary?.total_tokens ?? 0
  const promptPercent = total > 0 ? Math.round(((summary?.prompt_tokens ?? 0) / total) * 100) : 0
  const completionPercent = total > 0 ? Math.round(((summary?.completion_tokens ?? 0) / total) * 100) : 0
  const maxModelTokens = Math.max(1, ...(summary?.by_model.map((model) => model.total_tokens) ?? [0]))
  const isEmpty = status === 'succeeded' && (summary?.requests ?? 0) === 0

  return (
    <div className="page">
      <PageHeader
        eyebrow="Observability"
        title="Usage"
        description="Every request is metered — tokens, latency and model mix across your workspace."
        actions={
          <button type="button" className="btn btn-ghost" onClick={() => void refresh()}>
            <RefreshCw size={15} className={cn(refreshing && 'spin')} />
            Refresh
          </button>
        }
      />

      <div className="usage-toolbar">
        <div className="segmented">
          {ranges.map((range) => (
            <button
              type="button"
              key={range.label}
              className={cn(days === range.days && 'is-active')}
              onClick={() => setDays(range.days)}
            >
              {range.label}
            </button>
          ))}
        </div>
        <span className="usage-toolbar-note">
          {summary?.by_model.length ?? 0} models · {formatNumber(summary?.requests ?? 0)} requests
        </span>
      </div>

      {error && (
        <div className="alert alert-error">
          <AlertCircle size={16} />
          <span>{error}</span>
          <button type="button" className="alert-action" onClick={() => void refresh()}>
            Retry
          </button>
        </div>
      )}

      {status === 'loading' && !summary ? (
        <div className="usage-cards">
          <div className="stat-card is-skeleton" />
          <div className="stat-card is-skeleton" />
          <div className="stat-card is-skeleton" />
          <div className="stat-card is-skeleton" />
        </div>
      ) : isEmpty ? (
        <EmptyState
          icon={BarChart3}
          title="No usage in this period"
          description="Send a message or run an agent, then come back to see tokens, latency and model distribution."
        />
      ) : (
        <>
          <div className="usage-cards">
            <div className="stat-card stat-card-rich">
              <span className="stat-icon">
                <Activity size={16} />
              </span>
              <strong>{formatNumber(summary?.requests ?? 0)}</strong>
              <span>requests</span>
              <small>assistant replies and agent runs</small>
            </div>
            <div className="stat-card stat-card-rich">
              <span className="stat-icon stat-icon-cyan">
                <Zap size={16} />
              </span>
              <strong>{formatNumber(summary?.total_tokens ?? 0)}</strong>
              <span>total tokens</span>
              <small>{formatNumber((summary?.prompt_tokens ?? 0) + (summary?.completion_tokens ?? 0))} metered</small>
            </div>
            <div className="stat-card stat-card-rich">
              <span className="stat-icon stat-icon-pink">
                <Clock3 size={16} />
              </span>
              <strong>{formatSeconds(summary?.avg_latency_ms ?? 0)}</strong>
              <span>average latency</span>
              <small>end-to-end generation time</small>
            </div>
            <div className="stat-card stat-card-rich">
              <span className="stat-icon stat-icon-amber">
                <Layers size={16} />
              </span>
              <strong>{summary?.by_model.length ?? 0}</strong>
              <span>models used</span>
              <small>across this timeframe</small>
            </div>
          </div>

          <div className="usage-panels">
            <section className="panel usage-panel">
              <div className="panel-head">
                <div>
                  <h2>Token composition</h2>
                  <p>How context and generation split across your requests.</p>
                </div>
              </div>
              <div className="token-split">
                <div className="token-split-bar">
                  <span className="token-split-prompt" style={{ width: `${promptPercent}%` }} />
                  <span
                    className="token-split-completion"
                    style={{ width: `${completionPercent}%` }}
                  />
                </div>
                <div className="token-split-legend">
                  <div>
                    <span className="legend-dot legend-prompt" />
                    <span>Prompt</span>
                    <strong>{formatNumber(summary?.prompt_tokens ?? 0)}</strong>
                    <small>{promptPercent}%</small>
                  </div>
                  <div>
                    <span className="legend-dot legend-completion" />
                    <span>Completion</span>
                    <strong>{formatNumber(summary?.completion_tokens ?? 0)}</strong>
                    <small>{completionPercent}%</small>
                  </div>
                </div>
              </div>
              <div className="usage-note">
                Prompt tokens include conversation history, memories and retrieved knowledge. The
                backend trims history to keep requests efficient.
              </div>
            </section>

            <section className="panel usage-panel">
              <div className="panel-head">
                <div>
                  <h2>Model distribution</h2>
                  <p>Token volume grouped by the model that served each request.</p>
                </div>
              </div>
              {summary && summary.by_model.length > 0 ? (
                <div className="model-bars">
                  {summary.by_model.map((model) => (
                    <div className="model-bar-row" key={model.model}>
                      <div className="model-bar-head">
                        <span>{model.model}</span>
                        <span>
                          {formatNumber(model.total_tokens)} tokens · {model.requests} req
                        </span>
                      </div>
                      <div className="model-bar-track">
                        <span
                          style={{
                            width: `${Math.max(4, (model.total_tokens / maxModelTokens) * 100)}%`,
                          }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="panel-empty">No model data for this range.</p>
              )}
            </section>
          </div>
        </>
      )}
    </div>
  )
}
