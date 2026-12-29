import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { ThemeProvider } from '@/components/ThemeContext'
import './index.css'
import SessionGate from '@/components/SessionGate'
import { Toaster } from 'sonner'
import axios from 'axios'
import App from './App.tsx'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: (attempt, error) => attempt < 1 && !(axios.isAxiosError(error) && [401, 403, 409].includes(error.response?.status ?? 0)),
      refetchOnWindowFocus: false,
      staleTime: 5000,
    },
  },
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter>
      <QueryClientProvider client={queryClient}>
        <ThemeProvider>
          <SessionGate><App /></SessionGate>
          <Toaster richColors />
        </ThemeProvider>
      </QueryClientProvider>
    </BrowserRouter>
  </StrictMode>,
)
