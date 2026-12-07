import { createSlice, type PayloadAction } from '@reduxjs/toolkit'
import { uid } from '@/lib/utils'

export type Theme = 'dark' | 'light'
export type ToastTone = 'success' | 'error' | 'info'

export interface Toast {
  id: string
  tone: ToastTone
  message: string
}

interface UiState {
  theme: Theme
  sidebarOpen: boolean
  toasts: Toast[]
}

const THEME_KEY = 'vidhya.workspace.theme'

function initialTheme(): Theme {
  try {
    const stored = window.localStorage.getItem(THEME_KEY)
    if (stored === 'light' || stored === 'dark') return stored
  } catch {
    // Ignore unavailable storage.
  }
  return 'dark'
}

const initialState: UiState = {
  theme: initialTheme(),
  sidebarOpen: false,
  toasts: [],
}

const uiSlice = createSlice({
  name: 'ui',
  initialState,
  reducers: {
    setTheme(state, action: PayloadAction<Theme>) {
      state.theme = action.payload
      try {
        window.localStorage.setItem(THEME_KEY, action.payload)
      } catch {
        // Ignore storage failures.
      }
    },
    toggleTheme(state) {
      state.theme = state.theme === 'dark' ? 'light' : 'dark'
      try {
        window.localStorage.setItem(THEME_KEY, state.theme)
      } catch {
        // Ignore storage failures.
      }
    },
    setSidebarOpen(state, action: PayloadAction<boolean>) {
      state.sidebarOpen = action.payload
    },
    addToast: {
      reducer(state, action: PayloadAction<Toast>) {
        state.toasts.push(action.payload)
        if (state.toasts.length > 4) state.toasts.shift()
      },
      prepare(payload: string | { message: string; tone?: ToastTone }) {
        const value = typeof payload === 'string' ? { message: payload } : payload
        return {
          payload: {
            id: uid('toast'),
            tone: value.tone ?? 'info',
            message: value.message,
          } satisfies Toast,
        }
      },
    },
    removeToast(state, action: PayloadAction<string>) {
      state.toasts = state.toasts.filter((toast) => toast.id !== action.payload)
    },
  },
})

export const { addToast, removeToast, setSidebarOpen, setTheme, toggleTheme } = uiSlice.actions
export default uiSlice.reducer
