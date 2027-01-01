import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import api from '../services/api'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try { return JSON.parse(localStorage.getItem('qurex_user')) } catch { return null }
  })
  const [loading, setLoading] = useState(Boolean(localStorage.getItem('qurex_token')))

  const logout = useCallback(() => {
    localStorage.removeItem('qurex_token')
    localStorage.removeItem('qurex_user')
    setUser(null)
  }, [])

  useEffect(() => {
    const handleUnauthorized = () => { setUser(null); setLoading(false) }
    window.addEventListener('qurex:unauthorized', handleUnauthorized)
    if (localStorage.getItem('qurex_token')) {
      api.get('/auth/me').then(({ data }) => {
        setUser(data)
        localStorage.setItem('qurex_user', JSON.stringify(data))
      }).catch(() => logout()).finally(() => setLoading(false))
    }
    return () => window.removeEventListener('qurex:unauthorized', handleUnauthorized)
  }, [logout])

  const signIn = useCallback(async (path, values) => {
    const { data } = await api.post(path, values)
    localStorage.setItem('qurex_token', data.access_token)
    localStorage.setItem('qurex_user', JSON.stringify(data.user))
    setUser(data.user)
    return data.user
  }, [])

  const value = useMemo(() => ({ user, loading, signIn, logout }), [user, loading, signIn, logout])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const value = useContext(AuthContext)
  if (!value) throw new Error('useAuth must be used within AuthProvider')
  return value
}
