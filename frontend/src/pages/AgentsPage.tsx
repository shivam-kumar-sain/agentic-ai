import { useEffect, useMemo, useState } from 'react'
import {
  AlertCircle,
  Bot,
  Globe2,
  Lock,
  Pencil,
  Play,
  Plus,
  RefreshCw,
  Sparkles,
  Trash2,
  Wrench,
} from 'lucide-react'
import { ConfirmDialog } from '@/components/ui/ConfirmDialog'
import { EmptyState } from '@/components/ui/EmptyState'
import { Markdown } from '@/components/ui/Markdown'
import { Modal } from '@/components/ui/Modal'
import { PageHeader } from '@/components/ui/PageHeader'
import { Spinner } from '@/components/ui/Spinner'
import {
  createAgent,
  deleteAgent,
  fetchAgents,
  fetchExecutions,
  fetchTools,
  runAgent,
  updateAgent,
  type AgentInput,
} from '@/store/agentsSlice'
import { useAppDispatch, useAppSelector } from '@/store/hooks'
import { addToast } from '@/store/uiSlice'
import { cn, formatDateTime, formatSeconds, toMessage, truncate } from '@/lib/utils'
import type { Agent, AgentRunResult, Tool } from '@/types'

type Tab = 'agents' | 'executions'

function AgentFormModal({
  open,
  agent,
  tools,
  onClose,
}: {
  open: boolean
  agent: Agent | null
  tools: Tool[]
  onClose: () => void
}) {
  const dispatch = useAppDispatch()
  const [name, setName] = useState(agent?.name ?? '')
  const [description, setDescription] = useState(agent?.description ?? '')
  const [systemPrompt, setSystemPrompt] = useState(agent?.system_prompt ?? '')
  const [model, setModel] = useState(agent?.model ?? '')
  const [selectedTools, setSelectedTools] = useState<string[]>(agent?.tools ?? [])
  const [isPublic, setIsPublic] = useState(agent?.is_public ?? false)
  const [isActive, setIsActive] = useState(agent?.is_active ?? true)
  const [saving, setSaving] = useState(false)

  const toggleTool = (toolName: string) => {
    setSelectedTools((current) =>
      current.includes(toolName)
        ? current.filter((item) => item !== toolName)
        : [...current, toolName],
    )
  }

  const submit = async (event: React.FormEvent) => {
    event.preventDefault()
    if (!name.trim() || !systemPrompt.trim()) return
    setSaving(true)

    const payload: AgentInput = {
      name: name.trim(),
      description: description.trim(),
      system_prompt: systemPrompt.trim(),
      model: model.trim() || null,
      tools: selectedTools,
      is_public: isPublic,
      ...(agent ? { is_active: isActive } : {}),
    }

    try {
      if (agent) {
        await dispatch(updateAgent({ id: agent.id, patch: payload })).unwrap()
        dispatch(addToast({ message: 'Agent updated', tone: 'success' }))
      } else {
        await dispatch(createAgent(payload)).unwrap()
        dispatch(addToast({ message: 'Agent created', tone: 'success' }))
      }
      onClose()
    } catch (error) {
      dispatch(addToast({ message: toMessage(error), tone: 'error' }))
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={agent ? 'Edit agent' : 'Create an agent'}
      description="Give your assistant a role, a model, and permission to use tools."
      size="lg"
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose} disabled={saving}>
            Cancel
          </button>
          <button
            type="submit"
            form="agent-form"
            className="btn btn-primary"
            disabled={saving || !name.trim() || !systemPrompt.trim()}
          >
            {saving ? 'Saving…' : agent ? 'Save agent' : 'Create agent'}
          </button>
        </>
      }
    >
      <form className="form-grid" id="agent-form" onSubmit={(event) => void submit(event)}>
        <div className="field-row">
          <label className="field">
            <span>Name</span>
            <input
              className="input"
              value={name}
              onChange={(event) => setName(event.target.value)}
              placeholder="Research copilot"
              maxLength={120}
              required
              autoFocus
            />
          </label>
          <label className="field">
            <span>Model override</span>
            <input
              className="input"
              value={model}
              onChange={(event) => setModel(event.target.value)}
              placeholder="Use the server default"
              maxLength={100}
            />
          </label>
        </div>

        <label className="field">
          <span>Description</span>
          <input
            className="input"
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            placeholder="What is this agent best at?"
            maxLength={2000}
          />
        </label>

        <label className="field">
          <span>System prompt</span>
          <textarea
            className="input textarea"
            rows={5}
            value={systemPrompt}
            onChange={(event) => setSystemPrompt(event.target.value)}
            placeholder="You are a meticulous research analyst. Cite sources, separate facts from assumptions, and end with next steps."
            maxLength={8000}
            required
          />
          <small>This prompt defines the agent’s persona, boundaries and output style.</small>
        </label>

        <div className="field">
          <span>Tools</span>
          {tools.length === 0 ? (
            <p className="field-hint">No tools are registered on the server yet.</p>
          ) : (
            <div className="tool-options">
              {tools.map((tool) => {
                const active = selectedTools.includes(tool.name)
                return (
                  <button
                    type="button"
                    key={tool.name}
                    className={cn('tool-option', active && 'is-active')}
                    onClick={() => toggleTool(tool.name)}
                    aria-pressed={active}
                  >
                    <span className="tool-option-icon">
                      {active ? <Sparkles size={14} /> : <Wrench size={14} />}
                    </span>
                    <span>
                      <strong>{tool.name}</strong>
                      <small>{tool.description}</small>
                    </span>
                    <span className={cn('tool-check', active && 'is-active')}>
                      {active ? <span>✓</span> : null}
                    </span>
                  </button>
                )
              })}
            </div>
          )}
        </div>

        <label className="switch-field">
          <span className="switch-copy">
            <strong>
              <Globe2 size={14} /> Share publicly
            </strong>
            <small>Other members can view and use this agent, but cannot edit it.</small>
          </span>
          <input
            type="checkbox"
            className="switch"
            checked={isPublic}
            onChange={(event) => setIsPublic(event.target.checked)}
          />
        </label>

        {agent && (
          <label className="switch-field">
            <span className="switch-copy">
              <strong>
                <Sparkles size={14} /> Agent active
              </strong>
              <small>Inactive agents stay configured but become unavailable.</small>
            </span>
            <input
              type="checkbox"
              className="switch"
              checked={isActive}
              onChange={(event) => setIsActive(event.target.checked)}
            />
          </label>
        )}
      </form>
    </Modal>
  )
}

function PlaygroundModal({
  agent,
  onClose,
}: {
  agent: Agent | null
  onClose: () => void
}) {
  const dispatch = useAppDispatch()
  const [input, setInput] = useState('')
  const [result, setResult] = useState<AgentRunResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [running, setRunning] = useState(false)

  if (!agent) return null

  const run = async () => {
    const value = input.trim()
    if (!value || running) return
    setRunning(true)
    setError(null)
    setResult(null)
    try {
      const response = await dispatch(runAgent({ id: agent.id, input: value })).unwrap()
      setResult(response)
      void dispatch(fetchExecutions())
    } catch (runError) {
      setError(toMessage(runError))
    } finally {
      setRunning(false)
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      title={
        <span className="modal-title-inline">
          <span className="entity-icon entity-icon-sm">
            <Bot size={16} />
          </span>
          {agent.name}
        </span>
      }
      description={agent.description || 'Run this agent directly with a tool loop.'}
      size="lg"
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose}>
            Close
          </button>
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => void run()}
            disabled={running || !input.trim()}
          >
            {running ? <Spinner size={15} /> : <Play size={15} />}
            {running ? 'Running agent…' : 'Run agent'}
          </button>
        </>
      }
    >
      <div className="form-grid">
        <label className="field">
          <span>Input</span>
          <textarea
            className="input textarea"
            rows={4}
            value={input}
            onChange={(event) => setInput(event.target.value)}
            placeholder="What should this agent work on?"
          />
        </label>

        {error && (
          <div className="alert alert-error">
            <AlertCircle size={16} />
            <span>{error}</span>
          </div>
        )}

        {running && !result && (
          <div className="agent-running">
            <Spinner size={20} />
            <div>
              <strong>Thinking through tools…</strong>
              <span>The agent can take several steps before answering.</span>
            </div>
          </div>
        )}

        {result && (
          <div className="playground-result">
            <div className="playground-meta">
              <span className="badge badge-success">Completed</span>
              <span>{result.model}</span>
              <span>{formatSeconds(result.duration_ms)}</span>
              <span>
                {(result.usage.total_tokens ?? 0).toLocaleString()} tokens · {result.steps.length}{' '}
                steps
              </span>
            </div>
            <div className="playground-output">
              <Markdown>{result.output}</Markdown>
            </div>
            {result.steps.length > 0 && (
              <div className="agent-steps">
                <span className="section-label">Execution trace</span>
                {result.steps.map((step) => (
                  <div className="agent-step" key={`${step.step}-${step.type}`}>
                    <span className="agent-step-index">{step.step}</span>
                    <div>
                      <span className="agent-step-type">
                        {step.type}
                        {step.tool ? ` · ${step.tool}` : ''}
                      </span>
                      {step.arguments && (
                        <code>{truncate(JSON.stringify(step.arguments), 240)}</code>
                      )}
                      {(step.result || step.content) && (
                        <p>{truncate(step.result || step.content || '', 400)}</p>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </Modal>
  )
}

export function AgentsPage() {
  const dispatch = useAppDispatch()
  const items = useAppSelector((state) => state.agents.items)
  const status = useAppSelector((state) => state.agents.status)
  const error = useAppSelector((state) => state.agents.error)
  const tools = useAppSelector((state) => state.agents.tools)
  const executions = useAppSelector((state) => state.agents.executions)
  const executionsStatus = useAppSelector((state) => state.agents.executionsStatus)
  const executionsError = useAppSelector((state) => state.agents.executionsError)

  const [tab, setTab] = useState<Tab>('agents')
  const [formOpen, setFormOpen] = useState(false)
  const [editing, setEditing] = useState<Agent | null>(null)
  const [playground, setPlayground] = useState<Agent | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<Agent | null>(null)
  const [deleting, setDeleting] = useState(false)
  const [refreshing, setRefreshing] = useState(false)

  useEffect(() => {
    void dispatch(fetchAgents())
    void dispatch(fetchTools())
  }, [dispatch])

  useEffect(() => {
    if (tab === 'executions' && executionsStatus === 'idle') {
      void dispatch(fetchExecutions())
    }
  }, [dispatch, executionsStatus, tab])

  const toolNames = useMemo(() => new Map(tools.map((tool) => [tool.name, tool.description])), [tools])

  const openCreate = () => {
    setEditing(null)
    setFormOpen(true)
  }

  const openEdit = (agent: Agent) => {
    setEditing(agent)
    setFormOpen(true)
  }

  const confirmDelete = async () => {
    if (!deleteTarget) return
    setDeleting(true)
    try {
      await dispatch(deleteAgent(deleteTarget.id)).unwrap()
      dispatch(addToast({ message: 'Agent deleted', tone: 'success' }))
      setDeleteTarget(null)
    } catch (deleteError) {
      dispatch(addToast({ message: toMessage(deleteError), tone: 'error' }))
    } finally {
      setDeleting(false)
    }
  }

  const refresh = async () => {
    setRefreshing(true)
    if (tab === 'agents') await dispatch(fetchAgents())
    else await dispatch(fetchExecutions())
    setRefreshing(false)
  }

  return (
    <div className="page">
      <PageHeader
        eyebrow="Autonomous coworkers"
        title="Agents"
        description="Give an assistant a role, tools and boundaries. Every run is traceable."
        actions={
          <>
            <button type="button" className="btn btn-ghost" onClick={() => void refresh()}>
              <RefreshCw size={15} className={cn(refreshing && 'spin')} />
              Refresh
            </button>
            <button type="button" className="btn btn-primary" onClick={openCreate}>
              <Plus size={15} />
              New agent
            </button>
          </>
        }
      />

      <div className="agent-toolbar">
        <div className="segmented">
          <button
            type="button"
            className={cn(tab === 'agents' && 'is-active')}
            onClick={() => setTab('agents')}
          >
            <Bot size={15} /> Agents <span>{items.length}</span>
          </button>
          <button
            type="button"
            className={cn(tab === 'executions' && 'is-active')}
            onClick={() => setTab('executions')}
          >
            <Sparkles size={15} /> Executions <span>{executions.length}</span>
          </button>
        </div>
        <span className="agent-toolbar-hint">
          {tools.length} tools available · traces include each reasoning step
        </span>
      </div>

      {error && (
        <div className="alert alert-error">
          <AlertCircle size={16} />
          <span>{error}</span>
          <button type="button" className="alert-action" onClick={() => void dispatch(fetchAgents())}>
            Retry
          </button>
        </div>
      )}

      {tab === 'agents' && (
        <>
          {status === 'loading' && items.length === 0 ? (
            <div className="entity-grid">
              <div className="entity-card is-skeleton" />
              <div className="entity-card is-skeleton" />
              <div className="entity-card is-skeleton" />
            </div>
          ) : items.length === 0 ? (
            <EmptyState
              icon={Bot}
              title="Build your first agent"
              description="Agents can plan across steps, call tools, search your knowledge and remember facts."
              action={
                <button type="button" className="btn btn-primary" onClick={openCreate}>
                  <Plus size={15} /> Create an agent
                </button>
              }
            />
          ) : (
            <div className="entity-grid">
              {items.map((agent) => (
                <article className={cn('entity-card agent-card', !agent.is_active && 'is-disabled')} key={agent.id}>
                  <div className="entity-card-top">
                    <span className="entity-icon">
                      <Bot size={18} />
                    </span>
                    <div className="entity-badges">
                      {agent.is_public ? (
                        <span className="badge badge-muted">
                          <Globe2 size={11} /> Public
                        </span>
                      ) : (
                        <span className="badge badge-muted">
                          <Lock size={11} /> Private
                        </span>
                      )}
                      {!agent.is_active && <span className="badge badge-warning">Inactive</span>}
                    </div>
                  </div>

                  <h3>{agent.name}</h3>
                  <p className="entity-description">
                    {agent.description || truncate(agent.system_prompt, 140)}
                  </p>

                  <div className="chip-row">
                    {(agent.tools.length > 0 ? agent.tools : ['no tools']).slice(0, 4).map((tool) => (
                      <span className="chip" key={tool} title={toolNames.get(tool)}>
                        <Wrench size={11} />
                        {tool}
                      </span>
                    ))}
                    {agent.tools.length > 4 && <span className="chip">+{agent.tools.length - 4}</span>}
                  </div>

                  <div className="entity-meta">
                    <span>
                      <Sparkles size={13} /> {agent.model || 'Auto model'}
                    </span>
                    <span>
                      <Wrench size={13} /> {agent.tools.length} tools
                    </span>
                  </div>

                  <div className="entity-actions">
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      onClick={() => setPlayground(agent)}
                      disabled={!agent.is_active}
                    >
                      <Play size={14} />
                      Try agent
                    </button>
                    <div className="entity-actions-right">
                      <button
                        type="button"
                        className="icon-btn"
                        onClick={() => openEdit(agent)}
                        aria-label={`Edit ${agent.name}`}
                        title="Edit agent"
                      >
                        <Pencil size={15} />
                      </button>
                      <button
                        type="button"
                        className="icon-btn icon-btn-danger"
                        onClick={() => setDeleteTarget(agent)}
                        aria-label={`Delete ${agent.name}`}
                        title="Delete agent"
                      >
                        <Trash2 size={15} />
                      </button>
                    </div>
                  </div>
                </article>
              ))}
            </div>
          )}
        </>
      )}

      {tab === 'executions' && (
        <>
          {executionsError && (
            <div className="alert alert-error">
              <AlertCircle size={16} />
              <span>{executionsError}</span>
            </div>
          )}
          {executionsStatus === 'loading' && executions.length === 0 ? (
            <div className="entity-grid">
              <div className="entity-card is-skeleton" />
              <div className="entity-card is-skeleton" />
            </div>
          ) : executions.length === 0 ? (
            <EmptyState
              icon={Sparkles}
              title="No executions yet"
              description="Run an agent from its card and its full tool trace will appear here."
            />
          ) : (
            <div className="execution-list">
              {executions.map((execution) => (
                <article className="execution-card" key={execution.id}>
                  <div className="execution-head">
                    <span className={cn('badge', execution.status === 'completed' ? 'badge-success' : execution.status === 'failed' ? 'badge-error' : 'badge-warning')}>
                      {execution.status}
                    </span>
                    <span>{formatDateTime(execution.created_at)}</span>
                    <span>
                      {execution.prompt_tokens + execution.completion_tokens} tokens ·{' '}
                      {formatSeconds(execution.duration_ms)}
                    </span>
                  </div>
                  <p className="execution-input">{execution.input}</p>
                  {execution.output && <p className="execution-output">{truncate(execution.output, 320)}</p>}
                  {execution.error && <p className="execution-error">{execution.error}</p>}
                  <span className="execution-steps">{execution.steps.length} trace steps</span>
                </article>
              ))}
            </div>
          )}
        </>
      )}

      {formOpen && (
        <AgentFormModal
          key={editing?.id ?? 'new'}
          open={formOpen}
          agent={editing}
          tools={tools}
          onClose={() => setFormOpen(false)}
        />
      )}

      {playground && (
        <PlaygroundModal agent={playground} onClose={() => setPlayground(null)} />
      )}

      <ConfirmDialog
        open={deleteTarget !== null}
        title="Delete agent?"
        message={
          <>
            <strong>{deleteTarget?.name}</strong> will be permanently removed. Existing executions
            remain in your audit history.
          </>
        }
        confirmLabel="Delete agent"
        busy={deleting}
        onConfirm={() => void confirmDelete()}
        onClose={() => setDeleteTarget(null)}
      />
    </div>
  )
}
