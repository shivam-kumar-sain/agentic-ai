import { useState } from 'react'
import {
  AlertCircle,
  Check,
  Copy,
  Quote,
  Sparkles,
  Square,
} from 'lucide-react'
import { Markdown } from '@/components/ui/Markdown'
import { cn, copyText, formatSeconds, initials, relativeTime } from '@/lib/utils'
import type { Citation, Message } from '@/types'

interface MessageBubbleProps {
  message: Message
  userLabel?: string
  userEmail?: string
}

function Citations({ citations }: { citations: Citation[] }) {
  if (citations.length === 0) return null

  return (
    <details className="citations">
      <summary>
        <Quote size={13} />
        {citations.length} {citations.length === 1 ? 'source' : 'sources'}
      </summary>
      <div className="citation-list">
        {citations.map((citation, index) => (
          <div className="citation-card" key={`${citation.document_id}-${citation.chunk_index}-${index}`}>
            <div className="citation-card-head">
              <strong>{citation.document_name}</strong>
              <span>{Math.round(citation.score * 100)}% match</span>
            </div>
            <p>{citation.snippet}</p>
          </div>
        ))}
      </div>
    </details>
  )
}

export function MessageBubble({ message, userLabel = 'You', userEmail = '' }: MessageBubbleProps) {
  const [copied, setCopied] = useState(false)
  const isUser = message.role === 'user'
  const isStreaming = message.status === 'streaming'
  const isEmpty = message.content.length === 0

  const handleCopy = async () => {
    if (!message.content) return
    const ok = await copyText(message.content)
    if (ok) {
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1600)
    }
  }

  const meta =
    !isUser && !isStreaming
      ? [
          message.prompt_tokens + message.completion_tokens > 0
            ? `${(message.prompt_tokens + message.completion_tokens).toLocaleString()} tokens`
            : null,
          message.latency_ms > 0 ? formatSeconds(message.latency_ms) : null,
        ].filter(Boolean)
      : []

  return (
    <article className={cn('message', isUser ? 'message-user' : 'message-assistant')}>
      <div className={cn('message-avatar', isUser ? 'avatar avatar-user' : 'message-avatar-ai')}>
        {isUser ? (
          initials(userLabel, userEmail)
        ) : (
          <Sparkles size={16} strokeWidth={2.2} />
        )}
      </div>

      <div className="message-body">
        <div className="message-meta">
          <strong>{isUser ? userLabel : 'Vidhya AI'}</strong>
          {!isUser && <span className="model-tag">assistant</span>}
          <span>{relativeTime(message.created_at)}</span>
          {isStreaming && (
            <span className="message-live">
              <span className="live-dot" />
              generating
            </span>
          )}
        </div>

        <div className={cn('message-content', isUser && 'is-user')}>
          {isUser ? (
            <p className="message-plain">{message.content}</p>
          ) : isEmpty && isStreaming ? (
            <span className="typing-indicator" aria-label="Assistant is typing">
              <span />
              <span />
              <span />
            </span>
          ) : (
            <>
              <Markdown>{message.content}</Markdown>
              {isStreaming && <span className="stream-cursor" aria-hidden="true" />}
            </>
          )}
        </div>

        {!isUser && message.citations && <Citations citations={message.citations} />}

        {!isUser && message.status === 'stopped' && (
          <span className="message-status">
            <Square size={11} fill="currentColor" />
            Generation stopped
          </span>
        )}
        {!isUser && message.status === 'error' && (
          <span className="message-status is-error">
            <AlertCircle size={12} />
            This response was interrupted
          </span>
        )}

        {!isUser && !isStreaming && !isEmpty && (
          <div className="message-actions">
            <button type="button" onClick={() => void handleCopy()}>
              {copied ? <Check size={13} /> : <Copy size={13} />}
              {copied ? 'Copied' : 'Copy'}
            </button>
            {meta.length > 0 && <span className="message-usage">{meta.join(' · ')}</span>}
          </div>
        )}
      </div>
    </article>
  )
}
