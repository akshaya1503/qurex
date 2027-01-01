import axios from 'axios'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || 'http://localhost:8000/api',
  timeout: 15000,
})

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('qurex_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('qurex_token')
      localStorage.removeItem('qurex_user')
      window.dispatchEvent(new Event('qurex:unauthorized'))
    }
    return Promise.reject(error)
  },
)

export function getErrorMessage(error) {
  const detail = error.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    const messages = detail.map((issue) => issue?.msg).filter((message) => typeof message === 'string')
    if (messages.length) return messages.join('; ')
  }
  return error.message || 'Something went wrong. Please try again.'
}

export default api
