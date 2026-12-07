import { useEffect, useMemo, useRef, useState } from 'react'
import {
  AlertCircle,
  ArrowDown,
  Bot,
  CalendarDays,
  Database,
  FileText,
  GraduationCap,
  Lightbulb,
  RefreshCw,
  Settings2,
  Sparkles,
  X,
} from 'lucide-react'
import { useNavigate, useParams } from 'react-router-dom'
import { Composer } from '@/components/chat/Composer'
import { ConversationSettingsModal } from '@/components/chat/ConversationSettingsModal'
import { MessageBubble } from '@/components/chat/MessageBubble'
import { fetchAgents } from '@/store/agentsSlice'
import {
  abortChatStream,
  clearActiveConversation,
  clearStreamError,
  createConversation,
  fetchMessages,
  sendMessage,
} from '@/store/chatSlice'
import { useAppDispatch, useAppSelector } from '@/store/hooks'
import { fetchKnowledgeBases } from '@/store/knowledgeSlice'
import { cn, toMessage } from '@/lib/utils'
import { addToast } from '@/store/uiSlice'

const suggestions = [
  {
    icon: FileText,
    title: 'Summarize a document',
    prompt:
      'Summarize the key points of the document I uploaded and list the most important action items.',
  },
  {
    icon: Lightbulb,
    title: 'Brainstorm ideas',
    prompt:
      'Brainstorm five high-leverage product ideas for an AI assistant used by small teams. Rank them by impact and effort.',
  },
  {
    icon: CalendarDays,
    title: 'Plan my week',
    prompt:
      'Help me plan a focused, realistic week. Ask me for anything you need to know first, then propose a schedule.',
  },
  {
    icon: GraduationCap,
    title: 'Explain a concept',
    prompt:
      'Explain retrieval-augmented generation with a simple analogy, then show a concrete example of how it improves an answer.',
  },
]

export function ChatPage() {
  const { conversationId } = useParams<{ conversationId: string }>()
  const dispatch = useAppDispatch()
  const navigate = useNavigate()

  const user = useAppSelector((state) => state.auth.user)
  const conversations = useAppSelector((state) => state.chat.conversations)
  const activeId = useAppSelector((state) => state.chat.activeId)
  const messages = useAppSelector((state) => state.chat.messages)
  const messagesStatus = useAppSelector((state) => state.chat.messagesStatus)
  const messagesError = useAppSelector((state) => state.chat.messagesError)
  const streaming = useAppSelector((state) => state.chat.streaming)
  const streamingConversationId = useAppSelector(
    (state) => state.chat.streamingConversationId,
  )
  const streamError = useAppSelector((state) => state.chat.streamError)
  const agents = useAppSelector((state) => state.agents.items)
  const agentsStatus = useAppSelector((state) => state.agents.status)
  const bases = useAppSelector((state) => state.knowledge.bases)
  const basesStatus = useAppSelector((state) => state.knowledge.basesStatus)

  const [newAgentId, setNewAgentId] = useState('')
  const [newKnowledgeBaseId, setNewKnowledgeBaseId] = useState('')
  const [creating, setCreating] = useState(false)
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [showJump, setShowJump] = useState(false)

  const scrollRef = useRef<HTMLDivElement>(null)
  const stickToBottom = useRef(true)
  const streamingConversationRef = useRef<string | null>(null)
  streamingConversationRef.current = streamingConversationId

  const conversation = useMemo(
    () => conversations.find((item) => item.id === conversationId),
    [conversations, conversationId],
  )
  const activeAgent = agents.find((agent) => agent.id === conversation?.agent_id)
  const activeBase = bases.find((base) => base.id === conversation?.knowledge_base_id)

  useEffect(() => {
    if (agentsStatus === 'idle') void dispatch(fetchAgents())
    if (basesStatus === 'idle') void dispatch(fetchKnowledgeBases())
  }, [agentsStatus, basesStatus, dispatch])

  useEffect(() => {
    if (!conversationId) {
      dispatch(clearActiveConversation())
      return
    }

    if (
      streamingConversationRef.current !== null &&
      streamingConversationRef.current !== conversationId
    ) {
      abortChatStream()
    }

    stickToBottom.current = true
    setShowJump(false)
    void dispatch(fetchMessages(conversationId))
  }, [conversationId, dispatch])

  const lastMessage = messages[messages.length - 1]
  const contentSignal = lastMessage ? lastMessage.content.length : 0

  useEffect(() => {
    if (!stickToBottom.current) return
    const frame = window.requestAnimationFrame(() => {
      const element = scrollRef.current
      if (element) element.scrollTop = element.scrollHeight
    })
    return () => window.cancelAnimationFrame(frame)
  }, [messages.length, contentSignal, messagesStatus])

  const handleSend = async (content: string) => {
    if (streaming || creating) return
    stickToBottom.current = true
    setShowJump(false)

    if (!conversationId) {
      setCreating(true)
      try {
        const created = await dispatch(
          createConversation({
            agent_id: newAgentId || null,
            knowledge_base_id: newKnowledgeBaseId || null,
          }),
        ).unwrap()
        navigate(`/chat/${created.id}`)
        void dispatch(sendMessage({ conversationId: created.id, content }))
      } catch (error) {
        dispatch(addToast({ message: toMessage(error), tone: 'error' }))
      } finally {
        setCreating(false)
      }
      return
    }

    void dispatch(sendMessage({ conversationId, content }))
  }

  const jumpToLatest = () => {
    stickToBottom.current = true
    setShowJump(false)
    const element = scrollRef.current
    if (element) element.scrollTop = element.scrollHeight
  }

  const handleScroll = () => {
    const element = scrollRef.current
    if (!element) return
    const distance = element.scrollHeight - element.scrollTop - element.clientHeight
    const nearBottom = distance < 140
    stickToBottom.current = nearBottom
    setShowJump((previous) => {
      const next = !nearBottom && messages.length > 0
      return previous === next ? previous : next
    })
  }

  const firstName = (user?.full_name || user?.email || 'there').split(' ')[0].split('@')[0]
  const showWelcome = !conversationId || (messages.length === 0 && !streaming)
  const showSkeletons = Boolean(conversationId) && messagesStatus === 'loading' && messages.length === 0
  const loadFailed = Boolean(conversationId) && messagesStatus === 'failed' && messages.length === 0

  return (
    <div className="chat-page">
      <div className="chat-main">
        {conversationId && (
          <header className="chat-header">
            <div className="chat-header-copy">
              <div className="chat-title-row">
                <h1>{conversation?.title ?? (activeId === conversationId ? 'Conversation' : 'Loading…')}</h1>
                {conversation?.is_archived && <span className="badge badge-muted">Archived</span>}
                {streaming && streamingConversationId === conversationId && (
                  <span className="generating-pill">
                    <span className="live-dot" />
                    Generating
                  </span>
                )}
              </div>
              <div className="chat-meta">
                <span>
                  <Bot size={13} />
                  {activeAgent ? activeAgent.name : 'Plain assistant'}
                </span>
                <span className={cn(!activeBase && 'is-muted')}>
                  <Database size={13} />
                  {activeBase ? activeBase.name : 'No knowledge base'}
                </span>
                <span>
                  <Sparkles size={13} />
                  {conversation?.model || 'Auto model'}
                </span>
              </div>
            </div>
            <div className="chat-header-actions">
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                onClick={() => setSettingsOpen(true)}
                disabled={!conversation}
              >
                <Settings2 size={15} />
                Conversation details
              </button>
            </div>
          </header>
        )}

        <div className="chat-scroll" ref={scrollRef} onScroll={handleScroll}>
          <div className="chat-thread">
            {showWelcome && (
              <section className="chat-welcome">
                <div className="welcome-orb">
                  <span className="welcome-orb-inner">
                    <Sparkles size={24} />
                  </span>
                </div>
                <span className="eyebrow">Private agentic intelligence</span>
                <h2>
                  Good to see you, <span className="gradient-text">{firstName}</span>.
                </h2>
                <p className="welcome-sub">
                  Ask anything, start an agent, or ground your answers in your own documents.
                  Your context stays inside your workspace.
                </p>

                {!conversationId && (
                  <div className="new-chat-setup">
                    <label className="setup-chip">
                      <Bot size={15} />
                      <select
                        value={newAgentId}
                        onChange={(event) => setNewAgentId(event.target.value)}
                        aria-label="Agent for this conversation"
                      >
                        <option value="">No agent</option>
                        {agents.map((agent) => (
                          <option value={agent.id} key={agent.id}>
                            {agent.name}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className="setup-chip">
                      <Database size={15} />
                      <select
                        value={newKnowledgeBaseId}
                        onChange={(event) => setNewKnowledgeBaseId(event.target.value)}
                        aria-label="Knowledge base for this conversation"
                      >
                        <option value="">No knowledge base</option>
                        {bases.map((base) => (
                          <option value={base.id} key={base.id}>
                            {base.name}
                          </option>
                        ))}
                      </select>
                    </label>
                    <span className="setup-hint">
                      Configure agents in <button type="button" onClick={() => navigate('/agents')}>Agents</button>,
                      documents in <button type="button" onClick={() => navigate('/knowledge')}>Knowledge</button>.
                    </span>
                  </div>
                )}

                <div className="suggestion-grid">
                  {suggestions.map(({ icon: Icon, title, prompt }) => (
                    <button
                      type="button"
                      className="suggestion-card"
                      key={title}
                      onClick={() => void handleSend(prompt)}
                      disabled={creating}
                    >
                      <span className="suggestion-icon">
                        <Icon size={16} />
                      </span>
                      <strong>{title}</strong>
                      <span>{prompt}</span>
                    </button>
                  ))}
                </div>
              </section>
            )}

            {showSkeletons && (
              <div className="message-skeletons" aria-hidden="true">
                <div className="skeleton-row">
                  <span className="skeleton-avatar" />
                  <span className="skeleton-lines">
                    <i />
                    <i />
                    <i />
                  </span>
                </div>
                <div className="skeleton-row is-user">
                  <span className="skeleton-avatar" />
                  <span className="skeleton-lines">
                    <i />
                    <i />
                  </span>
                </div>
              </div>
            )}

            {loadFailed && (
              <div className="chat-load-error">
                <AlertCircle size={22} />
                <h3>We couldn’t load this conversation</h3>
                <p>{messagesError ?? 'Please try again in a moment.'}</p>
                <button
                  type="button"
                  className="btn btn-ghost"
                  onClick={() => conversationId && void dispatch(fetchMessages(conversationId))}
                >
                  <RefreshCw size={15} />
                  Retry
                </button>
              </div>
            )}

            {!showWelcome && !showSkeletons && !loadFailed && (
              <div className="message-list">
                {messages.map((message) => (
                  <MessageBubble
                    key={message.id}
                    message={message}
                    userLabel={user?.full_name || 'You'}
                    userEmail={user?.email}
                  />
                ))}
              </div>
            )}
          </div>
        </div>

        {showJump && (
          <button type="button" className="jump-latest" onClick={jumpToLatest}>
            <ArrowDown size={15} />
            Latest
          </button>
        )}

        {streamError && (
          <div className="chat-error-bar">
            <AlertCircle size={15} />
            <span>{streamError}</span>
            <button
              type="button"
              onClick={() => dispatch(clearStreamError())}
              aria-label="Dismiss error"
            >
              <X size={14} />
            </button>
          </div>
        )}

        <div className="chat-composer-area">
          <Composer
            onSend={(content) => void handleSend(content)}
            onStop={() => abortChatStream()}
            streaming={streaming}
            disabled={creating}
            placeholder={
              conversationId ? 'Ask a follow-up…' : 'Ask Vidhya anything to begin…'
            }
            autoFocus
          />
        </div>
      </div>

      {conversation && settingsOpen && (
        <ConversationSettingsModal
          conversation={conversation}
          open={settingsOpen}
          onClose={() => setSettingsOpen(false)}
        />
      )}
    </div>
  )
}
