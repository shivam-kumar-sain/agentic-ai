import { createAsyncThunk, createSlice } from '@reduxjs/toolkit'
import { api } from '@/lib/api'
import { toMessage } from '@/lib/utils'
import type { Memory, RequestStatus } from '@/types'

interface MemoryState {
  items: Memory[]
  status: RequestStatus
  error: string | null
  total: number
}

const initialState: MemoryState = {
  items: [],
  status: 'idle',
  error: null,
  total: 0,
}

export const fetchMemories = createAsyncThunk<
  { items: Memory[]; total: number },
  void,
  { rejectValue: string }
>('memories/fetchAll', async (_, { rejectWithValue }) => {
  try {
    const envelope = await api.getEnvelope<Memory[]>('/memories?page=1&page_size=100')
    return { items: envelope.data ?? [], total: envelope.pagination?.total ?? 0 }
  } catch (error) {
    return rejectWithValue(toMessage(error))
  }
})

export const createMemory = createAsyncThunk<
  Memory,
  { content: string; key: string | null; importance: number },
  { rejectValue: string }
>('memories/create', async (payload, { rejectWithValue }) => {
  try {
    return await api.post<Memory>('/memories', payload)
  } catch (error) {
    return rejectWithValue(toMessage(error))
  }
})

export const updateMemory = createAsyncThunk<
  Memory,
  { id: string; patch: { content?: string; key?: string | null; importance?: number } },
  { rejectValue: string }
>('memories/update', async ({ id, patch }, { rejectWithValue }) => {
  try {
    return await api.patch<Memory>(`/memories/${id}`, patch)
  } catch (error) {
    return rejectWithValue(toMessage(error))
  }
})

export const deleteMemory = createAsyncThunk<string, string, { rejectValue: string }>(
  'memories/delete',
  async (id, { rejectWithValue }) => {
    try {
      await api.delete(`/memories/${id}`)
      return id
    } catch (error) {
      return rejectWithValue(toMessage(error))
    }
  },
)

const memorySlice = createSlice({
  name: 'memories',
  initialState,
  reducers: {},
  extraReducers: (builder) => {
    builder
      .addCase(fetchMemories.pending, (state) => {
        state.status = 'loading'
        state.error = null
      })
      .addCase(fetchMemories.fulfilled, (state, action) => {
        state.items = action.payload.items
        state.total = action.payload.total
        state.status = 'succeeded'
      })
      .addCase(fetchMemories.rejected, (state, action) => {
        state.status = 'failed'
        state.error = action.payload ?? 'Unable to load memories'
      })
      .addCase(createMemory.fulfilled, (state, action) => {
        state.items.unshift(action.payload)
        state.total += 1
      })
      .addCase(updateMemory.fulfilled, (state, action) => {
        const index = state.items.findIndex((item) => item.id === action.payload.id)
        if (index >= 0) state.items[index] = action.payload
      })
      .addCase(deleteMemory.fulfilled, (state, action) => {
        state.items = state.items.filter((item) => item.id !== action.payload)
        state.total = Math.max(0, state.total - 1)
      })
  },
})

export default memorySlice.reducer
