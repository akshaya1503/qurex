import { useEffect } from 'react'
import { useAuth } from '../context/AuthContext'

export default function QueueSocket({ centerId, onUpdate }) {
  const { user } = useAuth()
  useEffect(() => {
    const token = localStorage.getItem('qurex_token')
    if (!centerId || !token) return undefined
    const apiUrl = import.meta.env.VITE_API_URL || 'http://localhost:8000/api'
    const wsBase = apiUrl.replace(/^http/, 'ws').replace(/\/api\/?$/, '')
    const socket = new WebSocket(`${wsBase}/ws/centers/${encodeURIComponent(centerId)}`)
    socket.onopen = () => socket.send(JSON.stringify({ token }))
    socket.onmessage = (event) => {
      try {
        onUpdate?.(JSON.parse(event.data))
        window.dispatchEvent(new Event('qurex:notification'))
      } catch { /* malformed messages are ignored */ }
    }
    return () => socket.close()
  }, [centerId, onUpdate, user?.id])
  return null
}
