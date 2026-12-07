import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { Provider } from 'react-redux'
import App from '@/App'
import '@/styles/index.css'
import { store } from '@/store'
import { initializeAuth } from '@/store/authSlice'

void store.dispatch(initializeAuth())

createRoot(document.getElementById('root') as HTMLElement).render(
  <StrictMode>
    <Provider store={store}>
      <App />
    </Provider>
  </StrictMode>,
)
