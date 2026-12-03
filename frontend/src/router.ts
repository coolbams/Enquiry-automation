import { useCallback, useEffect, useState } from 'react'
import type { AppRoute } from './types'

export function normalizePath(pathname: string): AppRoute {
  if (pathname === '/login') return '/login'
  if (pathname === '/admin') return '/admin'
  return '/'
}

export function navigate(to: AppRoute): void {
  const target = normalizePath(to)
  if (window.location.pathname !== target) {
    window.history.pushState({}, '', target)
    window.dispatchEvent(new PopStateEvent('popstate'))
  }
}

export function useRoute(): { route: AppRoute; navigate: (to: AppRoute) => void } {
  const [route, setRoute] = useState<AppRoute>(() =>
    normalizePath(window.location.pathname),
  )

  useEffect(() => {
    const handlePopState = () => {
      setRoute(normalizePath(window.location.pathname))
    }
    window.addEventListener('popstate', handlePopState)
    return () => window.removeEventListener('popstate', handlePopState)
  }, [])

  const go = useCallback((to: AppRoute) => {
    navigate(to)
  }, [])

  return { route, navigate: go }
}
