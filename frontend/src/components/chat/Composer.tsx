import { useEffect, useRef, useState } from 'react'
import { ArrowUp, Square } from 'lucide-react'
import { cn } from '@/lib/utils'

interface ComposerProps {
  onSend: (content: string) => void
  onStop: () => void
  streaming: boolean
  disabled?: boolean
  placeholder?: string
  autoFocus?: boolean
}

const MAX_LENGTH = 32_000

export function Composer({
  onSend,
  onStop,
  streaming,
  disabled = false,
  placeholder = 'Message Vidhya AI…',
  autoFocus = false,
}: ComposerProps) {
  const [value, setValue] = useState('')
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    const element = textareaRef.current
    if (!element) return
    element.style.height = '0px'
    element.style.height = `${Math.min(element.scrollHeight, 220)}px`
  }, [value])

  useEffect(() => {
    if (autoFocus && !disabled) {
      textareaRef.current?.focus()
    }
  }, [autoFocus, disabled])

  const submit = () => {
    const content = value.trim()
    if (!content || streaming || disabled) return
    onSend(content)
    setValue('')
  }

  const handleKeyDown = (event: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      submit()
    }
  }

  const remaining = MAX_LENGTH - value.length
  const canSend = value.trim().length > 0 && !streaming && !disabled

  return (
    <div className="composer-wrap">
      <div className={cn('composer', streaming && 'is-streaming')}>
        <textarea
          ref={textareaRef}
          className="composer-input"
          value={value}
          onChange={(event) => setValue(event.target.value.slice(0, MAX_LENGTH))}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          rows={1}
          disabled={disabled && !streaming}
          aria-label="Message"
        />
        <div className="composer-toolbar">
          <span className="composer-tip">
            <span className="composer-tip-dot" />
            {streaming ? 'Vidhya is thinking…' : 'Enter to send · Shift + Enter for a new line'}
          </span>
          <div className="composer-buttons">
            {remaining < 1200 && (
              <span className={cn('composer-counter', remaining < 200 && 'is-low')}>
                {remaining.toLocaleString()}
              </span>
            )}
            {streaming ? (
              <button
                type="button"
                className="send-btn send-btn-stop"
                onClick={onStop}
                aria-label="Stop generating"
                title="Stop generating"
              >
                <Square size={14} fill="currentColor" />
              </button>
            ) : (
              <button
                type="button"
                className="send-btn"
                onClick={submit}
                disabled={!canSend}
                aria-label="Send message"
                title="Send message"
              >
                <ArrowUp size={18} />
              </button>
            )}
          </div>
        </div>
      </div>
      <p className="composer-foot">
        Vidhya AI can make mistakes. Ground important answers with a knowledge base.
      </p>
    </div>
  )
}
