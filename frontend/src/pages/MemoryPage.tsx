import { useEffect, useMemo, useState } from 'react'
import {
  AlertCircle,
  BrainCircuit,
  KeyRound,
  Pencil,
  Plus,
  RefreshCw,
  Search,
  Sparkles,
  Trash2,
} from 'lucide-react'
import { ConfirmDialog } from '@/components/ui/ConfirmDialog'
import { EmptyState } from '@/components/ui/EmptyState'
import { Modal } from '@/components/ui/Modal'
import { PageHeader } from '@/components/ui/PageHeader'
import {
  createMemory,
  deleteMemory,
  fetchMemories,
  updateMemory,
} from '@/store/memorySlice'
import { useAppDispatch, useAppSelector } from '@/store/hooks'
import { addToast } from '@/store/uiSlice'
import { cn, formatDateTime, relativeTime, toMessage } from '@/lib/utils'
import type { Memory } from '@/types'

const importanceLabels: Record<number, string> = {
  1: 'Ephemeral',
  2: 'Low',
  3: 'Normal',
  4: 'High',
  5: 'Critical',
}

function ImportancePips({ value }: { value: number }) {
  return (
    <span className={cn('importance-pips', `importance-${value}`)} title={`Importance ${value}/5`}>
      {[1, 2, 3, 4, 5].map((level) => (
        <i key={level} className={level <= value ? 'is-on' : ''} />
      ))}
    </span>
  )
}

function MemoryFormModal({
  open,
  memory,
  onClose,
}: {
  open: boolean
  memory: Memory | null
  onClose: () => void
}) {
  const dispatch = useAppDispatch()
  const [key, setKey] = useState(memory?.key ?? '')
  const [content, setContent] = useState(memory?.content ?? '')
  const [importance, setImportance] = useState(memory?.importance ?? 3)
  const [saving, setSaving] = useState(false)

  const submit = async (event: React.FormEvent) => {
    event.preventDefault()
    if (!content.trim()) return
    setSaving(true)
    try {
      if (memory) {
        await dispatch(
          updateMemory({
            id: memory.id,
            patch: { content: content.trim(), key: key.trim() || null, importance },
          }),
        ).unwrap()
        dispatch(addToast({ message: 'Memory updated', tone: 'success' }))
      } else {
        await dispatch(
          createMemory({ content: content.trim(), key: key.trim() || null, importance }),
        ).unwrap()
        dispatch(addToast({ message: 'Memory saved', tone: 'success' }))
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
      title={
        <span className="modal-title-inline">
          <span className="entity-icon entity-icon-sm">
            <BrainCircuit size={16} />
          </span>
          {memory ? 'Edit memory' : 'New memory'}
        </span>
      }
      description="Facts stored here can be injected into future conversations and agent runs."
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose} disabled={saving}>
            Cancel
          </button>
          <button
            type="submit"
            form="memory-form"
            className="btn btn-primary"
            disabled={saving || !content.trim()}
          >
            {saving ? 'Saving…' : memory ? 'Save memory' : 'Remember this'}
          </button>
        </>
      }
    >
      <form className="form-grid" id="memory-form" onSubmit={(event) => void submit(event)}>
        <label className="field">
          <span>Key</span>
          <div className="input-with-icon">
            <KeyRound size={15} />
            <input
              className="input"
              value={key}
              onChange={(event) => setKey(event.target.value)}
              placeholder="e.g. preferred_tone"
              maxLength={120}
            />
          </div>
        </label>

        <label className="field">
          <span>Memory</span>
          <textarea
            className="input textarea"
            rows={4}
            value={content}
            onChange={(event) => setContent(event.target.value)}
            placeholder="Prefers concise, decision-first answers with a short summary at the top."
            maxLength={4000}
            required
            autoFocus
          />
          <small>{content.length.toLocaleString()} / 4,000 characters</small>
        </label>

        <div className="field">
          <span>Importance</span>
          <div className="importance-picker">
            {[1, 2, 3, 4, 5].map((level) => (
              <button
                type="button"
                key={level}
                className={cn('importance-choice', level === importance && 'is-active')}
                onClick={() => setImportance(level)}
              >
                <span className="importance-choice-dot" />
                <strong>{level}</strong>
                <small>{importanceLabels[level]}</small>
              </button>
            ))}
          </div>
          <small>Higher-importance memories are prioritised when building context.</small>
        </div>
      </form>
    </Modal>
  )
}

export function MemoryPage() {
  const dispatch = useAppDispatch()
  const items = useAppSelector((state) => state.memories.items)
  const total = useAppSelector((state) => state.memories.total)
  const status = useAppSelector((state) => state.memories.status)
  const error = useAppSelector((state) => state.memories.error)

  const [query, setQuery] = useState('')
  const [formOpen, setFormOpen] = useState(false)
  const [editing, setEditing] = useState<Memory | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<Memory | null>(null)
  const [deleting, setDeleting] = useState(false)
  const [refreshing, setRefreshing] = useState(false)

  useEffect(() => {
    void dispatch(fetchMemories())
  }, [dispatch])

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase()
    if (!needle) return items
    return items.filter(
      (memory) =>
        memory.content.toLowerCase().includes(needle) ||
        (memory.key ?? '').toLowerCase().includes(needle),
    )
  }, [items, query])

  const averageImportance = items.length
    ? (items.reduce((sum, memory) => sum + memory.importance, 0) / items.length).toFixed(1)
    : '0'
  const keyedCount = items.filter((memory) => memory.key).length

  const openCreate = () => {
    setEditing(null)
    setFormOpen(true)
  }

  const openEdit = (memory: Memory) => {
    setEditing(memory)
    setFormOpen(true)
  }

  const confirmDelete = async () => {
    if (!deleteTarget) return
    setDeleting(true)
    try {
      await dispatch(deleteMemory(deleteTarget.id)).unwrap()
      dispatch(addToast({ message: 'Memory forgotten', tone: 'success' }))
      setDeleteTarget(null)
    } catch (deleteError) {
      dispatch(addToast({ message: toMessage(deleteError), tone: 'error' }))
    } finally {
      setDeleting(false)
    }
  }

  const refresh = async () => {
    setRefreshing(true)
    await dispatch(fetchMemories())
    setRefreshing(false)
  }

  return (
    <div className="page">
      <PageHeader
        eyebrow="Durable context"
        title="Memory"
        description="The facts and preferences Vidhya should carry into every future conversation."
        actions={
          <>
            <button type="button" className="btn btn-ghost" onClick={() => void refresh()}>
              <RefreshCw size={15} className={cn(refreshing && 'spin')} />
              Refresh
            </button>
            <button type="button" className="btn btn-primary" onClick={openCreate}>
              <Plus size={15} />
              Add memory
            </button>
          </>
        }
      />

      <div className="memory-stats">
        <div className="stat-card">
          <span className="stat-icon">
            <BrainCircuit size={16} />
          </span>
          <strong>{total}</strong>
          <span>memories stored</span>
        </div>
        <div className="stat-card">
          <span className="stat-icon stat-icon-cyan">
            <Sparkles size={16} />
          </span>
          <strong>{averageImportance}</strong>
          <span>average importance</span>
        </div>
        <div className="stat-card">
          <span className="stat-icon stat-icon-pink">
            <KeyRound size={16} />
          </span>
          <strong>{keyedCount}</strong>
          <span>with explicit keys</span>
        </div>
        <div className="memory-search-card">
          <Search size={15} />
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search memories…"
            aria-label="Search memories"
          />
        </div>
      </div>

      {error && (
        <div className="alert alert-error">
          <AlertCircle size={16} />
          <span>{error}</span>
          <button
            type="button"
            className="alert-action"
            onClick={() => void dispatch(fetchMemories())}
          >
            Retry
          </button>
        </div>
      )}

      {status === 'loading' && items.length === 0 ? (
        <div className="entity-grid">
          <div className="entity-card is-skeleton" />
          <div className="entity-card is-skeleton" />
          <div className="entity-card is-skeleton" />
        </div>
      ) : items.length === 0 ? (
        <EmptyState
          icon={BrainCircuit}
          title="Nothing remembered yet"
          description="Add a preference, a project fact or a recurring constraint. Agents can also save memories with the remember_fact tool."
          action={
            <button type="button" className="btn btn-primary" onClick={openCreate}>
              <Plus size={15} /> Add your first memory
            </button>
          }
        />
      ) : filtered.length === 0 ? (
        <EmptyState
          icon={Search}
          title="No matching memories"
          description="Try a different keyword or clear your search."
          action={
            <button type="button" className="btn btn-ghost" onClick={() => setQuery('')}>
              Clear search
            </button>
          }
        />
      ) : (
        <div className="memory-grid">
          {filtered.map((memory) => (
            <article className="memory-card" key={memory.id}>
              <div className="memory-card-head">
                <span className="memory-key">
                  <KeyRound size={12} />
                  {memory.key || 'unkeyed memory'}
                </span>
                <span className={cn('memory-importance', `importance-label-${memory.importance}`)}>
                  {importanceLabels[memory.importance]}
                </span>
              </div>
              <p>{memory.content}</p>
              <div className="memory-card-foot">
                <div>
                  <ImportancePips value={memory.importance} />
                  <span title={formatDateTime(memory.updated_at)}>
                    updated {relativeTime(memory.updated_at)}
                  </span>
                </div>
                <div className="entity-actions-right">
                  <button
                    type="button"
                    className="icon-btn"
                    onClick={() => openEdit(memory)}
                    aria-label="Edit memory"
                    title="Edit memory"
                  >
                    <Pencil size={14} />
                  </button>
                  <button
                    type="button"
                    className="icon-btn icon-btn-danger"
                    onClick={() => setDeleteTarget(memory)}
                    aria-label="Delete memory"
                    title="Forget memory"
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}

      {formOpen && (
        <MemoryFormModal
          key={editing?.id ?? 'new'}
          open={formOpen}
          memory={editing}
          onClose={() => setFormOpen(false)}
        />
      )}

      <ConfirmDialog
        open={deleteTarget !== null}
        title="Forget this memory?"
        message={
          <>
            “{deleteTarget?.content ? deleteTarget.content.slice(0, 140) : 'This memory'}” will no
            longer influence future conversations.
          </>
        }
        confirmLabel="Forget memory"
        busy={deleting}
        onConfirm={() => void confirmDelete()}
        onClose={() => setDeleteTarget(null)}
      />
    </div>
  )
}
