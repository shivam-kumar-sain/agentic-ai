import { combineReducers, configureStore, type Reducer } from '@reduxjs/toolkit'
import adminReducer from '@/store/adminSlice'
import agentsReducer from '@/store/agentsSlice'
import authReducer from '@/store/authSlice'
import chatReducer from '@/store/chatSlice'
import knowledgeReducer from '@/store/knowledgeSlice'
import memoryReducer from '@/store/memorySlice'
import uiReducer from '@/store/uiSlice'
import usageReducer from '@/store/usageSlice'

const appReducer = combineReducers({
  auth: authReducer,
  chat: chatReducer,
  agents: agentsReducer,
  knowledge: knowledgeReducer,
  memories: memoryReducer,
  usage: usageReducer,
  admin: adminReducer,
  ui: uiReducer,
})

const rootReducer: Reducer<ReturnType<typeof appReducer>> = (state, action) => {
  // A full reset prevents one account's cached workspace data from leaking
  // into the next session. Appearance is the one preference worth preserving.
  if (action.type === 'auth/logout/fulfilled' || action.type === 'auth/sessionExpired') {
    const fresh = appReducer(undefined, { type: '@@vidhya/reset' })
    return state
      ? { ...fresh, ui: { ...fresh.ui, theme: state.ui.theme, sidebarOpen: false, toasts: [] } }
      : fresh
  }
  return appReducer(state, action)
}

export const store = configureStore({
  reducer: rootReducer,
  middleware: (getDefaultMiddleware) =>
    getDefaultMiddleware({
      serializableCheck: {
        ignoredActionPaths: ['meta.arg.file', 'payload.file'],
      },
    }),
})

export type RootState = ReturnType<typeof appReducer>
export type AppDispatch = typeof store.dispatch
