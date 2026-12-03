import { useEffect } from 'react'
import { AdminDashboardPage } from './pages/AdminDashboardPage'
import { ContactPage } from './pages/ContactPage'
import { LoginPage } from './pages/LoginPage'
import { useRoute } from './router'

const PAGE_TITLES = {
  '/': 'Northstar | Get in Touch',
  '/login': 'Northstar Admin | Sign In',
  '/admin': 'Northstar Admin | Telemetry & Audit',
} as const

export function App() {
  const { route, navigate } = useRoute()

  useEffect(() => {
    document.title = PAGE_TITLES[route]
  }, [route])

  if (route === '/login') {
    return <LoginPage onNavigate={navigate} />
  }

  if (route === '/admin') {
    return <AdminDashboardPage onNavigate={navigate} />
  }

  return <ContactPage onNavigate={navigate} />
}

export default App
