import { useEffect, useRef, useState } from 'react'
import {
  AlertCircle,
  Database,
  FileText,
  LibraryBig,
  Pencil,
  Plus,
  RotateCw,
  Trash2,
  UploadCloud,
} from 'lucide-react'
import { ConfirmDialog } from '@/components/ui/ConfirmDialog'
import { EmptyState } from '@/components/ui/EmptyState'
import { Modal } from '@/components/ui/Modal'
import { PageHeader } from '@/components/ui/PageHeader'
import { Spinner } from '@/components/ui/Spinner'
import {
  createKnowledgeBase,
  deleteDocument,
  deleteKnowledgeBase,
  fetchDocuments,
  fetchKnowledgeBases,
  reindexDocument,
  updateKnowledgeBase,
  uploadDocument,
} from '@/store/knowledgeSlice'
import { useAppDispatch, useAppSelector } from '@/store/hooks'
import { addToast } from '@/store/uiSlice'
import { cn, formatBytes, formatDateTime, toMessage } from '@/lib/utils'
import type { DocumentItem, KnowledgeBase } from '@/types'

const ACCEPTED = '.pdf,.txt,.md,.html'
const MAX_BYTES = 20 * 1024 * 1024

const statusLabels: Record<string, string> = {
  pending: 'Queued',
  processing: 'Indexing',
  ready: 'Ready',
  failed: 'Failed',
}

function BaseFormModal({
  open,
  base,
  onClose,
  onSaved,
}: {
  open: boolean
  base: KnowledgeBase | null
  onClose: () => void
  onSaved: (base: KnowledgeBase) => void
}) {
  const dispatch = useAppDispatch()
  const [name, setName] = useState(base?.name ?? '')
  const [description, setDescription] = useState(base?.description ?? '')
  const [saving, setSaving] = useState(false)

  const submit = async (event: React.FormEvent) => {
    event.preventDefault()
    if (!name.trim()) return
    setSaving(true)
    try {
      const saved = base
        ? await dispatch(
            updateKnowledgeBase({
              id: base.id,
              patch: { name: name.trim(), description: description.trim() },
            }),
          ).unwrap()
        : await dispatch(
            createKnowledgeBase({ name: name.trim(), description: description.trim() }),
          ).unwrap()
      dispatch(
        addToast({
          message: base ? 'Knowledge base updated' : 'Knowledge base created',
          tone: 'success',
        }),
      )
      onSaved(saved)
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
      title={base ? 'Edit knowledge base' : 'New knowledge base'}
      description="A private library of documents the assistant can retrieve from."
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose} disabled={saving}>
            Cancel
          </button>
          <button
            type="submit"
            form="kb-form"
            className="btn btn-primary"
            disabled={saving || !name.trim()}
          >
            {saving ? 'Saving…' : base ? 'Save changes' : 'Create library'}
          </button>
        </>
      }
    >
      <form className="form-grid" id="kb-form" onSubmit={(event) => void submit(event)}>
        <label className="field">
          <span>Name</span>
          <input
            className="input"
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder="Product strategy"
            maxLength={120}
            required
            autoFocus
          />
        </label>
        <label className="field">
          <span>Description</span>
          <textarea
            className="input textarea"
            rows={3}
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            placeholder="What lives in this library, and when should the assistant use it?"
            maxLength={2000}
          />
        </label>
      </form>
    </Modal>
  )
}

export function KnowledgePage() {
  const dispatch = useAppDispatch()
  const bases = useAppSelector((state) => state.knowledge.bases)
  const basesStatus = useAppSelector((state) => state.knowledge.basesStatus)
  const basesError = useAppSelector((state) => state.knowledge.basesError)
  const documents = useAppSelector((state) => state.knowledge.documents)
  const documentsKbId = useAppSelector((state) => state.knowledge.documentsKbId)
  const documentsStatus = useAppSelector((state) => state.knowledge.documentsStatus)
  const documentsError = useAppSelector((state) => state.knowledge.documentsError)
  const uploading = useAppSelector((state) => state.knowledge.uploading)

  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [formOpen, setFormOpen] = useState(false)
  const [editingBase, setEditingBase] = useState<KnowledgeBase | null>(null)
  const [deleteBase, setDeleteBase] = useState<KnowledgeBase | null>(null)
  const [deleteDoc, setDeleteDoc] = useState<DocumentItem | null>(null)
  const [deleting, setDeleting] = useState(false)
  const [reindexingId, setReindexingId] = useState<string | null>(null)
  const [dragActive, setDragActive] = useState(false)

  const fileInputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    void dispatch(fetchKnowledgeBases())
  }, [dispatch])

  useEffect(() => {
    if (bases.length === 0) {
      setSelectedId(null)
      return
    }
    if (!selectedId || !bases.some((base) => base.id === selectedId)) {
      setSelectedId(bases[0].id)
    }
  }, [bases, selectedId])

  useEffect(() => {
    if (selectedId) void dispatch(fetchDocuments(selectedId))
  }, [dispatch, selectedId])

  const currentDocuments = documentsKbId === selectedId ? documents : []
  const hasProcessing = currentDocuments.some(
    (document) => document.status === 'pending' || document.status === 'processing',
  )

  useEffect(() => {
    if (!selectedId || !hasProcessing) return
    const timer = window.setInterval(() => {
      void dispatch(fetchDocuments(selectedId))
    }, 4000)
    return () => window.clearInterval(timer)
  }, [dispatch, hasProcessing, selectedId])

  const selectedBase = bases.find((base) => base.id === selectedId) ?? null
  const readyCount = currentDocuments.filter((document) => document.status === 'ready').length
  const totalChunks = currentDocuments.reduce((sum, document) => sum + document.chunk_count, 0)

  const openCreate = () => {
    setEditingBase(null)
    setFormOpen(true)
  }

  const openEdit = (base: KnowledgeBase) => {
    setEditingBase(base)
    setFormOpen(true)
  }

  const handleFiles = async (fileList: FileList | File[]) => {
    if (!selectedId) {
      dispatch(addToast({ message: 'Choose a knowledge base first', tone: 'error' }))
      return
    }
    const files = Array.from(fileList)
    for (const file of files) {
      const extension = file.name.slice(file.name.lastIndexOf('.')).toLowerCase()
      if (!ACCEPTED.split(',').includes(extension)) {
        dispatch(addToast({ message: `${file.name} is not a supported file type`, tone: 'error' }))
        continue
      }
      if (file.size > MAX_BYTES) {
        dispatch(addToast({ message: `${file.name} exceeds the 20 MB limit`, tone: 'error' }))
        continue
      }
      try {
        await dispatch(uploadDocument({ knowledgeBaseId: selectedId, file })).unwrap()
        dispatch(addToast({ message: `${file.name} uploaded — indexing started`, tone: 'success' }))
      } catch (error) {
        dispatch(addToast({ message: toMessage(error), tone: 'error' }))
      }
    }
    if (fileInputRef.current) fileInputRef.current.value = ''
  }

  const confirmDeleteBase = async () => {
    if (!deleteBase) return
    setDeleting(true)
    try {
      await dispatch(deleteKnowledgeBase(deleteBase.id)).unwrap()
      dispatch(addToast({ message: 'Knowledge base deleted', tone: 'success' }))
      setDeleteBase(null)
    } catch (error) {
      dispatch(addToast({ message: toMessage(error), tone: 'error' }))
    } finally {
      setDeleting(false)
    }
  }

  const confirmDeleteDocument = async () => {
    if (!deleteDoc || !selectedId) return
    setDeleting(true)
    try {
      await dispatch(
        deleteDocument({ documentId: deleteDoc.id, knowledgeBaseId: selectedId }),
      ).unwrap()
      dispatch(addToast({ message: 'Document deleted', tone: 'success' }))
      setDeleteDoc(null)
    } catch (error) {
      dispatch(addToast({ message: toMessage(error), tone: 'error' }))
    } finally {
      setDeleting(false)
    }
  }

  const handleReindex = async (document: DocumentItem) => {
    if (!selectedId) return
    setReindexingId(document.id)
    try {
      await dispatch(
        reindexDocument({ documentId: document.id, knowledgeBaseId: selectedId }),
      ).unwrap()
      dispatch(addToast({ message: 'Re-indexing started', tone: 'success' }))
    } catch (error) {
      dispatch(addToast({ message: toMessage(error), tone: 'error' }))
    } finally {
      setReindexingId(null)
    }
  }

  return (
    <div className="page">
      <PageHeader
        eyebrow="Retrieval-augmented answers"
        title="Knowledge"
        description="Index your documents once, then ground every answer with verifiable citations."
        actions={
          <button type="button" className="btn btn-primary" onClick={openCreate}>
            <Plus size={15} />
            New knowledge base
          </button>
        }
      />

      {basesError && (
        <div className="alert alert-error">
          <AlertCircle size={16} />
          <span>{basesError}</span>
          <button
            type="button"
            className="alert-action"
            onClick={() => void dispatch(fetchKnowledgeBases())}
          >
            Retry
          </button>
        </div>
      )}

      <div className="knowledge-layout">
        <aside className="kb-panel">
          <div className="kb-panel-head">
            <span>Libraries</span>
            <button type="button" className="icon-btn" onClick={openCreate} aria-label="Create library">
              <Plus size={16} />
            </button>
          </div>

          {basesStatus === 'loading' && bases.length === 0 ? (
            <div className="kb-skeletons" aria-hidden="true">
              <span />
              <span />
              <span />
            </div>
          ) : bases.length === 0 ? (
            <div className="kb-empty">
              <LibraryBig size={18} />
              <p>No libraries yet.</p>
              <button type="button" onClick={openCreate}>
                Create your first
              </button>
            </div>
          ) : (
            <div className="kb-list">
              {bases.map((base) => (
                <button
                  type="button"
                  key={base.id}
                  className={cn('kb-item', base.id === selectedId && 'is-active')}
                  onClick={() => setSelectedId(base.id)}
                >
                  <span className="kb-item-icon">
                    <Database size={15} />
                  </span>
                  <span className="kb-item-copy">
                    <strong>{base.name}</strong>
                    <small>{base.description || 'Private document library'}</small>
                  </span>
                </button>
              ))}
            </div>
          )}

          <div className="kb-panel-foot">
            <span>
              <strong>{bases.length}</strong> libraries
            </span>
            <span>
              <strong>{currentDocuments.length}</strong> docs in view
            </span>
          </div>
        </aside>

        <section className="kb-detail">
          {!selectedBase ? (
            <EmptyState
              icon={LibraryBig}
              title="Create a knowledge base"
              description="Group related documents into a library, then attach it to a conversation or agent."
              action={
                <button type="button" className="btn btn-primary" onClick={openCreate}>
                  <Plus size={15} /> New knowledge base
                </button>
              }
            />
          ) : (
            <>
              <div className="kb-detail-head">
                <div>
                  <div className="kb-title-row">
                    <h2>{selectedBase.name}</h2>
                    <span className="badge badge-muted">{currentDocuments.length} docs</span>
                  </div>
                  <p>{selectedBase.description || 'No description yet.'}</p>
                  <span className="kb-updated">Updated {formatDateTime(selectedBase.updated_at)}</span>
                </div>
                <div className="kb-head-actions">
                  <button
                    type="button"
                    className="icon-btn"
                    onClick={() => openEdit(selectedBase)}
                    aria-label="Edit knowledge base"
                    title="Edit library"
                  >
                    <Pencil size={16} />
                  </button>
                  <button
                    type="button"
                    className="icon-btn icon-btn-danger"
                    onClick={() => setDeleteBase(selectedBase)}
                    aria-label="Delete knowledge base"
                    title="Delete library"
                  >
                    <Trash2 size={16} />
                  </button>
                </div>
              </div>

              <div className="kb-stats">
                <div>
                  <span>Documents</span>
                  <strong>{currentDocuments.length}</strong>
                </div>
                <div>
                  <span>Ready</span>
                  <strong>{readyCount}</strong>
                </div>
                <div>
                  <span>Chunks indexed</span>
                  <strong>{totalChunks.toLocaleString()}</strong>
                </div>
                <div>
                  <span>Retrieval</span>
                  <strong>Top 5 chunks</strong>
                </div>
              </div>

              <button
                type="button"
                className={cn('upload-zone', dragActive && 'is-dragging')}
                onClick={() => fileInputRef.current?.click()}
                onDragOver={(event) => {
                  event.preventDefault()
                  setDragActive(true)
                }}
                onDragLeave={() => setDragActive(false)}
                onDrop={(event) => {
                  event.preventDefault()
                  setDragActive(false)
                  if (event.dataTransfer.files.length > 0) {
                    void handleFiles(event.dataTransfer.files)
                  }
                }}
                disabled={uploading}
              >
                <span className="upload-icon">
                  {uploading ? <Spinner size={20} /> : <UploadCloud size={20} />}
                </span>
                <span className="upload-copy">
                  <strong>{uploading ? 'Uploading and indexing…' : 'Drop documents here'}</strong>
                  <span>PDF, TXT, Markdown or HTML · up to 20 MB each</span>
                </span>
                <span className="btn btn-ghost btn-sm">Browse files</span>
              </button>
              <input
                ref={fileInputRef}
                type="file"
                accept={ACCEPTED}
                multiple
                hidden
                onChange={(event) => {
                  if (event.target.files && event.target.files.length > 0) {
                    void handleFiles(event.target.files)
                  }
                }}
              />

              <div className="doc-section-head">
                <span className="section-label">Documents</span>
                <button
                  type="button"
                  className="icon-btn"
                  onClick={() => selectedId && void dispatch(fetchDocuments(selectedId))}
                  aria-label="Refresh documents"
                  title="Refresh documents"
                >
                  <RotateCw
                    size={15}
                    className={cn(documentsStatus === 'loading' && 'spin')}
                  />
                </button>
              </div>

              {documentsError && (
                <div className="alert alert-error">
                  <AlertCircle size={16} />
                  <span>{documentsError}</span>
                </div>
              )}

              {(documentsStatus === 'loading' && currentDocuments.length === 0) ||
              (selectedId !== documentsKbId && documentsStatus === 'loading') ? (
                <div className="doc-skeletons" aria-hidden="true">
                  <span />
                  <span />
                  <span />
                </div>
              ) : currentDocuments.length === 0 ? (
                <div className="doc-empty">
                  <FileText size={20} />
                  <p>No documents yet. Upload one above to start grounding answers.</p>
                </div>
              ) : (
                <div className="doc-list">
                  {currentDocuments.map((document) => (
                    <div className="doc-row" key={document.id}>
                      <span className="doc-icon">
                        <FileText size={16} />
                      </span>
                      <div className="doc-main">
                        <strong>{document.original_filename}</strong>
                        <span>
                          {formatBytes(document.size_bytes)} · {document.chunk_count} chunks ·{' '}
                          {formatDateTime(document.created_at)}
                        </span>
                        {document.error && <span className="doc-error">{document.error}</span>}
                      </div>
                      <span className={cn('status-badge', `status-${document.status}`)}>
                        {document.status === 'processing' || document.status === 'pending' ? (
                          <span className="status-spinner" />
                        ) : null}
                        {statusLabels[document.status] ?? document.status}
                      </span>
                      <div className="doc-actions">
                        <button
                          type="button"
                          className="icon-btn"
                          onClick={() => void handleReindex(document)}
                          disabled={reindexingId === document.id}
                          aria-label={`Reindex ${document.original_filename}`}
                          title="Re-index document"
                        >
                          <RotateCw
                            size={14}
                            className={cn(reindexingId === document.id && 'spin')}
                          />
                        </button>
                        <button
                          type="button"
                          className="icon-btn icon-btn-danger"
                          onClick={() => setDeleteDoc(document)}
                          aria-label={`Delete ${document.original_filename}`}
                          title="Delete document"
                        >
                          <Trash2 size={14} />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}

              <p className="kb-note">
                <Database size={13} />
                Documents are chunked, embedded and stored privately for your user only.
              </p>
            </>
          )}
        </section>
      </div>

      {formOpen && (
        <BaseFormModal
          key={editingBase?.id ?? 'new'}
          open={formOpen}
          base={editingBase}
          onClose={() => setFormOpen(false)}
          onSaved={(saved) => setSelectedId(saved.id)}
        />
      )}

      <ConfirmDialog
        open={deleteBase !== null}
        title="Delete knowledge base?"
        message={
          <>
            <strong>{deleteBase?.name}</strong> and every document and vector inside it will be
            permanently removed.
          </>
        }
        confirmLabel="Delete library"
        busy={deleting}
        onConfirm={() => void confirmDeleteBase()}
        onClose={() => setDeleteBase(null)}
      />

      <ConfirmDialog
        open={deleteDoc !== null}
        title="Delete document?"
        message={
          <>
            <strong>{deleteDoc?.original_filename}</strong> and its indexed chunks will be removed
            from retrieval.
          </>
        }
        confirmLabel="Delete document"
        busy={deleting}
        onConfirm={() => void confirmDeleteDocument()}
        onClose={() => setDeleteDoc(null)}
      />
    </div>
  )
}
