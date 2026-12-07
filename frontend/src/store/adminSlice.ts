import { createAsyncThunk, createSlice } from '@reduxjs/toolkit'
import { api } from '@/lib/api'
import { toMessage } from '@/lib/utils'
import type { AuditLog, RequestStatus, User } from '@/types'

interface AdminState {
  users: User[]
  usersStatus: RequestStatus
  usersError: string | null
  auditLogs: AuditLog[]
  auditStatus: RequestStatus
  auditError: string | null
}

const initialState: AdminState = {
  users: [],
  usersStatus: 'idle',
  usersError: null,
  auditLogs: [],
  auditStatus: 'idle',
  auditError: null,
}

export const fetchUsers = createAsyncThunk<User[], void, { rejectValue: string }>(
  'admin/fetchUsers',
  async (_, { rejectWithValue }) => {
    try {
      const envelope = await api.getEnvelope<User[]>('/admin/users?page=1&page_size=100')
      return envelope.data ?? []
    } catch (error) {
      return rejectWithValue(toMessage(error))
    }
  },
)

export const setUserStatus = createAsyncThunk<
  User,
  { id: string; isActive: boolean },
  { rejectValue: string }
>('admin/setUserStatus', async ({ id, isActive }, { rejectWithValue }) => {
  try {
    return await api.patch<User>(`/admin/users/${id}/status`, { is_active: isActive })
  } catch (error) {
    return rejectWithValue(toMessage(error))
  }
})

export const fetchAuditLogs = createAsyncThunk<AuditLog[], void, { rejectValue: string }>(
  'admin/fetchAuditLogs',
  async (_, { rejectWithValue }) => {
    try {
      const envelope = await api.getEnvelope<AuditLog[]>(
        '/admin/audit-logs?page=1&page_size=100',
      )
      return envelope.data ?? []
    } catch (error) {
      return rejectWithValue(toMessage(error))
    }
  },
)

const adminSlice = createSlice({
  name: 'admin',
  initialState,
  reducers: {},
  extraReducers: (builder) => {
    builder
      .addCase(fetchUsers.pending, (state) => {
        state.usersStatus = 'loading'
        state.usersError = null
      })
      .addCase(fetchUsers.fulfilled, (state, action) => {
        state.users = action.payload
        state.usersStatus = 'succeeded'
      })
      .addCase(fetchUsers.rejected, (state, action) => {
        state.usersStatus = 'failed'
        state.usersError = action.payload ?? 'Unable to load users'
      })
      .addCase(setUserStatus.fulfilled, (state, action) => {
        const index = state.users.findIndex((user) => user.id === action.payload.id)
        if (index >= 0) state.users[index] = action.payload
      })
      .addCase(fetchAuditLogs.pending, (state) => {
        state.auditStatus = 'loading'
        state.auditError = null
      })
      .addCase(fetchAuditLogs.fulfilled, (state, action) => {
        state.auditLogs = action.payload
        state.auditStatus = 'succeeded'
      })
      .addCase(fetchAuditLogs.rejected, (state, action) => {
        state.auditStatus = 'failed'
        state.auditError = action.payload ?? 'Unable to load audit logs'
      })
  },
})

export default adminSlice.reducer
