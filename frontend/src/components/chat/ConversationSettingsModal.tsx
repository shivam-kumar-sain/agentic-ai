import { useEffect, useState } from 'react'
import { Archive, Bot, Database } from 'lucide-react'
import { Modal } from '@/components/ui/Modal'
import { fetchAgents } from '@/store/agentsSlice'
import { updateConversation } from '@/store/chatSlice'
import { useAppDispatch, useAppSelector } from '@/store/hooks'
import { fetchKnowledgeBases } from '@/store/knowledgeSlice'
import { addToast } from '@/store/uiSlice'
import { toMessage } from '@/lib/utils'
import type { Conversation } from '@/types'

interface ConversationSettingsModalProps {
  conversation: Conversation
  open: boolean
  onClose: () => void
}

export function ConversationSettingsModal({
  conversation,
  open,
  onClose,
}: ConversationSettingsModalProps) {
  const dispatch = useAppDispatch()
  const agents = useAppSelector((state) => state.agents.items)
  const bases = useAppSelector((state) => state.knowledge.bases)
  const agentsStatus = useAppSelector((state) => state.agents.status)
  const basesStatus = useAppSelector((state) => state.knowledge.basesStatus)

  const [title, setTitle] = useState(conversation.title)
  const [agentId, setAgentId] = useState(conversation.agent_id ?? '')
  const [knowledgeBaseId, setKnowledgeBaseId] = useState(conversation.knowledge_base_id ?? '')
  const [model, setModel] = useState(conversation.model ?? '')
  const [archived, setArchived] = useState(conversation.is_archived)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (!open) return
    if (agentsStatus === 'idle') void dispatch(fetchAgents())
    if (basesStatus === 'idle') void dispatch(fetchKnowledgeBases())
  }, [agentsStatus, basesStatus, dispatch, open])

  const save = async () => {
    if (!title.trim()) return
    setSaving(true)
    try {
      await dispatch(
        updateConversation({
          id: conversation.id,
          patch: {
            title: title.trim(),
            agent_id: agentId || null,
            knowledge_base_id: knowledgeBaseId || null,
            model: model.trim() || null,
            is_archived: archived,
          },
        }),
      ).unwrap()
      dispatch(addToast({ message: 'Conversation settings saved', tone: 'success' }))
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
      title="Conversation settings"
      description="Choose how this conversation thinks, retrieves and is organised."
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose} disabled={saving}>
            Cancel
          </button>
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => void save()}
            disabled={saving || !title.trim()}
          >
            {saving ? 'Saving…' : 'Save changes'}
          </button>
        </>
      }
    >
      <div className="form-grid">
        <label className="field">
          <span>Title</span>
          <input
            className="input"
            value={title}
            maxLength={255}
            onChange={(event) => setTitle(event.target.value)}
          />
        </label>

        <label className="field">
          <span>
            <Bot size={13} /> Agent
          </span>
          <select
            className="input select"
            value={agentId}
            onChange={(event) => setAgentId(event.target.value)}
          >
            <option value="">Plain assistant (no agent)</option>
            {agents.map((agent) => (
              <option value={agent.id} key={agent.id}>
                {agent.name}
                {agent.is_public ? ' · public' : ''}
              </option>
            ))}
          </select>
          <small>Agents add a system prompt, tools and an autonomous tool loop.</small>
        </label>

        <label className="field">
          <span>
            <Database size={13} /> Knowledge base
          </span>
          <select
            className="input select"
            value={knowledgeBaseId}
            onChange={(event) => setKnowledgeBaseId(event.target.value)}
          >
            <option value="">No retrieval for this chat</option>
            {bases.map((base) => (
              <option value={base.id} key={base.id}>
                {base.name}
              </option>
            ))}
          </select>
          <small>Relevant document chunks will be cited in assistant replies.</small>
        </label>

        <label className="field">
          <span>Model override</span>
          <input
            className="input"
            value={model}
            maxLength={100}
            placeholder="Use the server default"
            onChange={(event) => setModel(event.target.value)}
          />
        </label>

        <label className="switch-field">
          <span className="switch-copy">
            <strong>
              <Archive size={14} /> Archive conversation
            </strong>
            <small>Archived chats stay available under the archive filter.</small>
          </span>
          <input
            type="checkbox"
            className="switch"
            checked={archived}
            onChange={(event) => setArchived(event.target.checked)}
          />
        </label>
      </div>
    </Modal>
  )
}
