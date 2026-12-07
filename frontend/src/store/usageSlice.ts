import { createAsyncThunk, createSlice } from '@reduxjs/toolkit'
import { api } from '@/lib/api'
import { toMessage } from '@/lib/utils'
import type { RequestStatus, UsageSummary } from '@/types'

interface UsageState {
  summary: UsageSummary | null
  status: RequestStatus
  error: string | null
  since: string | null
}

const initialState: UsageState = {
  summary: null,
  status: 'idle',
  error: null,
  since: null,
}

export const fetchUsage = createAsyncThunk<
  { summary: UsageSummary; since: string | null },
  string | null | undefined,
  { rejectValue: string }
>('usage/fetchSummary', async (since, { rejectWithValue }) => {
  try {
    const query = since ? `?since=${encodeURIComponent(since)}` : ''
    const summary = await api.get<UsageSummary>(`/usage/summary${query}`)
    return { summary, since: since ?? null }
  } catch (error) {
    return rejectWithValue(toMessage(error))
  }
})

const usageSlice = createSlice({
  name: 'usage',
  initialState,
  reducers: {},
  extraReducers: (builder) => {
    builder
      .addCase(fetchUsage.pending, (state) => {
        state.status = 'loading'
        state.error = null
      })
      .addCase(fetchUsage.fulfilled, (state, action) => {
        state.summary = action.payload.summary
        state.since = action.payload.since
        state.status = 'succeeded'
      })
      .addCase(fetchUsage.rejected, (state, action) => {
        state.status = 'failed'
        state.error = action.payload ?? 'Unable to load usage'
      })
  },
})

export default usageSlice.reducer
