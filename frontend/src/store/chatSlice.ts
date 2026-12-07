import { createAsyncThunk, createSlice, type PayloadAction } from '@reduxjs/toolkit'
import { api, isAbortError, streamChat } from '@/lib/api'
import { toMessage } from '@/lib/utils'
import type {
  Conversation,
  Message,
  RequestStatus,
  StreamDone,
  StreamMeta,
} from '@/types'

export interface ConversationInput {
  title?: string | null
  agent_id?: string | null
  knowledge_base_id?: string | null
  model?: string | null
}

export interface ConversationPatch extends ConversationInput {
  is_archived?: boolean
}

type StreamStatus = 'completed' | 'stopped' | 'error' | null

interface ChatState {
  conversations: Conversation[]
  conversationsStatus: RequestStatus
  conversationsError: string | null
  includeArchived: boolean
  activeId: string | null
  messages: Message[]
  messagesStatus: RequestStatus
  messagesError: string | null
  streaming: boolean
  streamStatus: StreamStatus
  streamingMessageId: string | null
  streamingConversationId: string | null
  streamError: string | null
}

const initialState: ChatState = {
  conversations: [],
  conversationsStatus: 'idle',
  conversationsError: null,
  includeArchived: false,
  activeId: null,
  messages: [],
  messagesStatus: 'idle',
  messagesError: null,
  streaming: false,
  streamStatus: null,
  streamingMessageId: null,
  streamingConversationId: null,
  streamError: null,
}

let activeController: AbortController | null = null

export function abortChatStream(): void {
  activeController?.abort()
}

export const fetchConversations = createAsyncThunk<
  { items: Conversation[]; includeArchived: boolean },
  boolean | undefined,
  { rejectValue: string }
>('chat/fetchConversations', async (includeArchived = false, { rejectWithValue }) => {
  try {
    const envelope = await api.getEnvelope<Conversation[]>(
      `/chat/conversations?include_archived=${includeArchived}&page=1&page_size=100`,
    )
    return { items: envelope.data ?? [], includeArchived }
  } catch (error) {
    return rejectWithValue(toMessage(error))
  }
})

export const createConversation = createAsyncThunk<
  Conversation,
  ConversationInput | undefined,
  { rejectValue: string }
>('chat/createConversation', async (payload, { rejectWithValue }) => {
  try {
    return await api.post<Conversation>('/chat/conversations', payload ?? {})
  } catch (error) {
    return rejectWithValue(toMessage(error))
  }
})

export const updateConversation = createAsyncThunk<
  Conversation,
  { id: string; patch: ConversationPatch },
  { rejectValue: string }
>('chat/updateConversation', async ({ id, patch }, { rejectWithValue }) => {
  try {
    return await api.patch<Conversation>(`/chat/conversations/${id}`, patch)
  } catch (error) {
    return rejectWithValue(toMessage(error))
  }
})

export const deleteConversation = createAsyncThunk<
  string,
  string,
  { rejectValue: string }
>('chat/deleteConversation', async (id, { rejectWithValue }) => {
  try {
    await api.delete(`/chat/conversations/${id}`)
    return id
  } catch (error) {
    return rejectWithValue(toMessage(error))
  }
})

async function loadAllMessages(conversationId: string): Promise<Message[]> {
  const collected: Message[] = []
  let page = 1
  let totalPages = 1

  do {
    const envelope = await api.getEnvelope<Message[]>(
      `/chat/conversations/${conversationId}/messages?page=${page}&page_size=100`,
    )
    collected.push(...(envelope.data ?? []))
    totalPages = envelope.pagination?.total_pages ?? 1
    page += 1
  } while (page <= totalPages && page <= 20)

  return collected
}

export const fetchMessages = createAsyncThunk<
  { conversationId: string; messages: Message[] },
  string,
  { rejectValue: string }
>('chat/fetchMessages', async (conversationId, { rejectWithValue }) => {
  try {
    const messages = await loadAllMessages(conversationId)
    return { conversationId, messages }
  } catch (error) {
    return rejectWithValue(toMessage(error))
  }
})

export const sendMessage = createAsyncThunk<
  void,
  { conversationId: string; content: string; useRag?: boolean },
  { rejectValue: string }
>('chat/sendMessage', async ({ conversationId, content, useRag }, { dispatch, getState, rejectWithValue }) => {
  if (activeController) {
    return rejectWithValue('The assistant is already replying')
  }

  const timestamp = new Date().toISOString()
  const tempUserId = `pending-user-${Date.now()}`
  const tempAssistantId = `pending-assistant-${Date.now()}`

  dispatch(
    streamStarted({
      conversationId,
      userMessage: {
        id: tempUserId,
        conversation_id: conversationId,
        role: 'user',
        content,
        status: 'completed',
        citations: null,
        prompt_tokens: 0,
        completion_tokens: 0,
        latency_ms: 0,
        created_at: timestamp,
      },
      assistantMessage: {
        id: tempAssistantId,
        conversation_id: conversationId,
        role: 'assistant',
        content: '',
        status: 'streaming',
        citations: null,
        prompt_tokens: 0,
        completion_tokens: 0,
        latency_ms: 0,
        created_at: new Date(Date.now() + 1).toISOString(),
      },
    }),
  )

  const controller = new AbortController()
  activeController = controller
  let finished = false

  try {
    await streamChat(
      conversationId,
      { content, use_rag: useRag },
      {
        onMeta: (meta: StreamMeta) => {
          dispatch(streamMeta(meta))
        },
        onToken: (delta) => {
          dispatch(streamToken(delta))
        },
        onDone: (done: StreamDone) => {
          finished = true
          dispatch(streamDone(done))
        },
        onError: (serverError) => {
          finished = true
          dispatch(streamFailed(serverError.message || 'The assistant could not finish this reply'))
        },
      },
      controller.signal,
    )

    if (!finished && !controller.signal.aborted) {
      dispatch(streamStopped())
    }
  } catch (error) {
    if (isAbortError(error)) {
      dispatch(streamStopped())
    } else {
      const message = toMessage(error)
      dispatch(streamFailed(message))
      return rejectWithValue(message)
    }
  } finally {
    activeController = null
    const state = getState() as { chat: ChatState }
    void dispatch(fetchConversations(state.chat.includeArchived))
  }

  return undefined
})

const chatSlice = createSlice({
  name: 'chat',
  initialState,
  reducers: {
    streamStarted(
      state,
      action: PayloadAction<{
        conversationId: string
        userMessage: Message
        assistantMessage: Message
      }>,
    ) {
      const { conversationId, userMessage, assistantMessage } = action.payload
      state.activeId = conversationId
      state.streaming = true
      state.streamStatus = null
      state.streamError = null
      state.streamingConversationId = conversationId
      state.streamingMessageId = assistantMessage.id
      state.messages.push(userMessage, assistantMessage)
    },
    streamMeta(state, action: PayloadAction<StreamMeta>) {
      const meta = action.payload
      for (const message of state.messages) {
        if (message.role === 'user' && message.id.startsWith('pending-user-')) {
          message.id = meta.user_message_id
          message.conversation_id = meta.conversation_id
        }
        if (message.id === state.streamingMessageId) {
          message.id = meta.message_id
          message.conversation_id = meta.conversation_id
        }
      }
      state.streamingMessageId = meta.message_id
      state.activeId = meta.conversation_id
    },
    streamToken(state, action: PayloadAction<string>) {
      const message = state.messages.find((item) => item.id === state.streamingMessageId)
      if (message) message.content += action.payload
    },
    streamDone(state, action: PayloadAction<StreamDone>) {
      const done = action.payload
      const message = state.messages.find((item) => item.id === state.streamingMessageId)
      if (message) {
        message.status = done.status
        message.citations = done.citations ?? []
        message.prompt_tokens = done.usage?.prompt_tokens ?? 0
        message.completion_tokens = done.usage?.completion_tokens ?? 0
        message.latency_ms = done.usage?.latency_ms ?? 0
      }
      state.streaming = false
      state.streamStatus = done.status === 'error' ? 'error' : done.status === 'stopped' ? 'stopped' : 'completed'
      state.streamingConversationId = null
      if (done.status === 'error') {
        state.streamError = 'The assistant could not complete this response'
      }
    },
    streamFailed(state, action: PayloadAction<string>) {
      const message = state.messages.find((item) => item.id === state.streamingMessageId)
      if (message) message.status = 'error'
      state.streaming = false
      state.streamStatus = 'error'
      state.streamError = action.payload
      state.streamingConversationId = null
    },
    streamStopped(state) {
      const message = state.messages.find((item) => item.id === state.streamingMessageId)
      if (message) message.status = 'stopped'
      state.streaming = false
      state.streamStatus = 'stopped'
      state.streamingConversationId = null
    },
    clearStreamError(state) {
      state.streamError = null
    },
    clearActiveConversation(state) {
      state.activeId = null
      state.messages = []
      state.messagesStatus = 'idle'
      state.messagesError = null
      state.streamStatus = null
      state.streamError = null
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(fetchConversations.pending, (state) => {
        state.conversationsStatus = 'loading'
        state.conversationsError = null
      })
      .addCase(fetchConversations.fulfilled, (state, action) => {
        state.conversations = action.payload.items
        state.includeArchived = action.payload.includeArchived
        state.conversationsStatus = 'succeeded'
      })
      .addCase(fetchConversations.rejected, (state, action) => {
        state.conversationsStatus = 'failed'
        state.conversationsError = action.payload ?? 'Unable to load conversations'
      })
      .addCase(createConversation.fulfilled, (state, action) => {
        state.conversations.unshift(action.payload)
        state.activeId = action.payload.id
      })
      .addCase(createConversation.rejected, (state, action) => {
        state.conversationsError = action.payload ?? 'Unable to create a conversation'
      })
      .addCase(updateConversation.fulfilled, (state, action) => {
        const updated = action.payload
        const index = state.conversations.findIndex((item) => item.id === updated.id)
        if (updated.is_archived && !state.includeArchived) {
          state.conversations = state.conversations.filter((item) => item.id !== updated.id)
        } else if (index >= 0) {
          state.conversations[index] = updated
        } else {
          state.conversations.unshift(updated)
        }
      })
      .addCase(deleteConversation.fulfilled, (state, action) => {
        state.conversations = state.conversations.filter((item) => item.id !== action.payload)
        if (state.activeId === action.payload) {
          state.activeId = null
          state.messages = []
        }
      })
      .addCase(fetchMessages.pending, (state) => {
        state.messagesStatus = 'loading'
        state.messagesError = null
      })
      .addCase(fetchMessages.fulfilled, (state, action) => {
        if (state.streaming && state.streamingConversationId === action.payload.conversationId) {
          return
        }
        state.activeId = action.payload.conversationId
        state.messages = action.payload.messages
        state.messagesStatus = 'succeeded'
        state.streamStatus = null
        state.streamError = null
      })
      .addCase(fetchMessages.rejected, (state, action) => {
        state.messagesStatus = 'failed'
        state.messagesError = action.payload ?? 'Unable to load messages'
      })
  },
})

export const {
  clearActiveConversation,
  clearStreamError,
  streamDone,
  streamFailed,
  streamMeta,
  streamStarted,
  streamStopped,
  streamToken,
} = chatSlice.actions

export default chatSlice.reducer
