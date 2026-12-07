import { createAsyncThunk, createSlice } from '@reduxjs/toolkit'
import { api, ApiError, expireSession, loginRequest, registerRequest } from '@/lib/api'
import { clearSession, loadSession, saveSession } from '@/lib/session'
import { toMessage } from '@/lib/utils'
import type { AuthResponse, User } from '@/types'

type AuthStatus = 'idle' | 'loading' | 'authenticated' | 'error'

interface AuthState {
  user: User | null
  status: AuthStatus
  bootstrapped: boolean
  error: string | null
}

const session = loadSession()

const initialState: AuthState = {
  user: session?.user ?? null,
  status: session ? 'loading' : 'idle',
  bootstrapped: false,
  error: null,
}

export const initializeAuth = createAsyncThunk<User | null>(
  'auth/initialize',
  async () => {
    const current = loadSession()
    if (!current) return null

    try {
      const user = await api.get<User>('/auth/me')
      saveSession({ ...current, user })
      return user
    } catch (error) {
      if (error instanceof ApiError && (error.status === 401 || error.status === 403)) {
        clearSession()
        return null
      }
      // The API may be temporarily unreachable. Keep the cached profile so the
      // workspace can render, and let individual requests surface errors.
      return current.user
    }
  },
)

export const login = createAsyncThunk<
  AuthResponse,
  { email: string; password: string },
  { rejectValue: string }
>('auth/login', async ({ email, password }, { rejectWithValue }) => {
  try {
    const result = await loginRequest(email, password)
    saveSession({
      accessToken: result.tokens.access_token,
      refreshToken: result.tokens.refresh_token,
      user: result.user,
    })
    return result
  } catch (error) {
    return rejectWithValue(toMessage(error))
  }
})

export const register = createAsyncThunk<
  AuthResponse,
  { email: string; password: string; full_name: string },
  { rejectValue: string }
>('auth/register', async ({ email, password, full_name }, { rejectWithValue }) => {
  try {
    const result = await registerRequest({ email, password, full_name })
    saveSession({
      accessToken: result.tokens.access_token,
      refreshToken: result.tokens.refresh_token,
      user: result.user,
    })
    return result
  } catch (error) {
    return rejectWithValue(toMessage(error))
  }
})

export const refreshProfile = createAsyncThunk<
  User,
  void,
  { rejectValue: string }
>('auth/refreshProfile', async (_, { rejectWithValue }) => {
  try {
    const user = await api.get<User>('/auth/me')
    const current = loadSession()
    if (current) saveSession({ ...current, user })
    return user
  } catch (error) {
    return rejectWithValue(toMessage(error))
  }
})

export const logout = createAsyncThunk<void, { allSessions?: boolean } | undefined>(
  'auth/logout',
  async (payload) => {
    const current = loadSession()
    try {
      await api.post('/auth/logout', {
        refresh_token: current?.refreshToken ?? null,
        all_sessions: payload?.allSessions ?? false,
      })
    } catch {
      // Local sign-out must succeed even if the network is unavailable.
    } finally {
      clearSession()
    }
  },
)

const authSlice = createSlice({
  name: 'auth',
  initialState,
  reducers: {
    sessionExpired(state) {
      expireSession()
      state.user = null
      state.status = 'idle'
      state.bootstrapped = true
      state.error = 'Your session expired. Please sign in again.'
    },
    clearAuthError(state) {
      state.error = null
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(initializeAuth.pending, (state) => {
        state.status = state.user ? 'loading' : 'idle'
      })
      .addCase(initializeAuth.fulfilled, (state, action) => {
        state.user = action.payload
        state.status = action.payload ? 'authenticated' : 'idle'
        state.bootstrapped = true
      })
      .addCase(initializeAuth.rejected, (state) => {
        state.status = state.user ? 'authenticated' : 'idle'
        state.bootstrapped = true
      })
      .addCase(login.pending, (state) => {
        state.status = 'loading'
        state.error = null
      })
      .addCase(login.fulfilled, (state, action) => {
        state.user = action.payload.user
        state.status = 'authenticated'
        state.bootstrapped = true
        state.error = null
      })
      .addCase(login.rejected, (state, action) => {
        state.status = 'error'
        state.error = action.payload ?? 'Unable to sign in'
      })
      .addCase(register.pending, (state) => {
        state.status = 'loading'
        state.error = null
      })
      .addCase(register.fulfilled, (state, action) => {
        state.user = action.payload.user
        state.status = 'authenticated'
        state.bootstrapped = true
        state.error = null
      })
      .addCase(register.rejected, (state, action) => {
        state.status = 'error'
        state.error = action.payload ?? 'Unable to create your account'
      })
      .addCase(refreshProfile.fulfilled, (state, action) => {
        state.user = action.payload
      })
      .addCase(logout.fulfilled, (state) => {
        state.user = null
        state.status = 'idle'
        state.error = null
        state.bootstrapped = true
      })
  },
})

export const { clearAuthError, sessionExpired } = authSlice.actions
export default authSlice.reducer
