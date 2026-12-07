import { createAsyncThunk, createSlice } from '@reduxjs/toolkit'
import { api } from '@/lib/api'
import { toMessage } from '@/lib/utils'
import type { Agent, AgentExecution, AgentRunResult, RequestStatus, Tool } from '@/types'

export interface AgentInput {
  name: string
  description: string
  system_prompt: string
  model: string | null
  tools: string[]
  is_public: boolean
  is_active?: boolean
}

interface AgentsState {
  items: Agent[]
  status: RequestStatus
  error: string | null
  tools: Tool[]
  toolsStatus: RequestStatus
  executions: AgentExecution[]
  executionsStatus: RequestStatus
  executionsError: string | null
}

const initialState: AgentsState = {
  items: [],
  status: 'idle',
  error: null,
  tools: [],
  toolsStatus: 'idle',
  executions: [],
  executionsStatus: 'idle',
  executionsError: null,
}

export const fetchAgents = createAsyncThunk<Agent[], void, { rejectValue: string }>(
  'agents/fetchAll',
  async (_, { rejectWithValue }) => {
    try {
      const envelope = await api.getEnvelope<Agent[]>('/agents?page=1&page_size=100')
      return envelope.data ?? []
    } catch (error) {
      return rejectWithValue(toMessage(error))
    }
  },
)

export const fetchTools = createAsyncThunk<Tool[], void, { rejectValue: string }>(
  'agents/fetchTools',
  async (_, { rejectWithValue }) => {
    try {
      return await api.get<Tool[]>('/agents/tools')
    } catch (error) {
      return rejectWithValue(toMessage(error))
    }
  },
)

export const fetchExecutions = createAsyncThunk<AgentExecution[], void, { rejectValue: string }>(
  'agents/fetchExecutions',
  async (_, { rejectWithValue }) => {
    try {
      const envelope = await api.getEnvelope<AgentExecution[]>(
        '/agents/executions?page=1&page_size=50',
      )
      return envelope.data ?? []
    } catch (error) {
      return rejectWithValue(toMessage(error))
    }
  },
)

export const createAgent = createAsyncThunk<Agent, AgentInput, { rejectValue: string }>(
  'agents/create',
  async (payload, { rejectWithValue }) => {
    try {
      return await api.post<Agent>('/agents', payload)
    } catch (error) {
      return rejectWithValue(toMessage(error))
    }
  },
)

export const updateAgent = createAsyncThunk<
  Agent,
  { id: string; patch: Partial<AgentInput> },
  { rejectValue: string }
>('agents/update', async ({ id, patch }, { rejectWithValue }) => {
  try {
    return await api.patch<Agent>(`/agents/${id}`, patch)
  } catch (error) {
    return rejectWithValue(toMessage(error))
  }
})

export const deleteAgent = createAsyncThunk<string, string, { rejectValue: string }>(
  'agents/delete',
  async (id, { rejectWithValue }) => {
    try {
      await api.delete(`/agents/${id}`)
      return id
    } catch (error) {
      return rejectWithValue(toMessage(error))
    }
  },
)

export const runAgent = createAsyncThunk<
  AgentRunResult,
  { id: string; input: string; conversationId?: string },
  { rejectValue: string }
>('agents/run', async ({ id, input, conversationId }, { rejectWithValue }) => {
  try {
    return await api.post<AgentRunResult>(`/agents/${id}/run`, {
      input,
      conversation_id: conversationId ?? null,
    })
  } catch (error) {
    return rejectWithValue(toMessage(error))
  }
})

const agentsSlice = createSlice({
  name: 'agents',
  initialState,
  reducers: {},
  extraReducers: (builder) => {
    builder
      .addCase(fetchAgents.pending, (state) => {
        state.status = 'loading'
        state.error = null
      })
      .addCase(fetchAgents.fulfilled, (state, action) => {
        state.items = action.payload
        state.status = 'succeeded'
      })
      .addCase(fetchAgents.rejected, (state, action) => {
        state.status = 'failed'
        state.error = action.payload ?? 'Unable to load agents'
      })
      .addCase(fetchTools.pending, (state) => {
        state.toolsStatus = 'loading'
      })
      .addCase(fetchTools.fulfilled, (state, action) => {
        state.tools = action.payload
        state.toolsStatus = 'succeeded'
      })
      .addCase(fetchTools.rejected, (state) => {
        state.toolsStatus = 'failed'
      })
      .addCase(fetchExecutions.pending, (state) => {
        state.executionsStatus = 'loading'
        state.executionsError = null
      })
      .addCase(fetchExecutions.fulfilled, (state, action) => {
        state.executions = action.payload
        state.executionsStatus = 'succeeded'
      })
      .addCase(fetchExecutions.rejected, (state, action) => {
        state.executionsStatus = 'failed'
        state.executionsError = action.payload ?? 'Unable to load executions'
      })
      .addCase(createAgent.fulfilled, (state, action) => {
        state.items.unshift(action.payload)
      })
      .addCase(updateAgent.fulfilled, (state, action) => {
        const index = state.items.findIndex((agent) => agent.id === action.payload.id)
        if (index >= 0) state.items[index] = action.payload
      })
      .addCase(deleteAgent.fulfilled, (state, action) => {
        state.items = state.items.filter((agent) => agent.id !== action.payload)
      })
  },
})

export default agentsSlice.reducer
