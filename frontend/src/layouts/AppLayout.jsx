import { useCallback, useEffect, useState } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import {
  Activity, Bell, Building2, ChartNoAxesCombined, ChevronRight,
  CircleUserRound, Clock3, LayoutDashboard, LogOut, Menu, Users, X,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import api, { getErrorMessage } from '../services/api'

const navigation = {
  admin: [
    { to: '/app', label: 'Overview', icon: LayoutDashboard, end: true },
    { to: '/app/analytics', label: 'Analytics & reports', icon: ChartNoAxesCombined },
    { to: '/app/centers', label: 'Service centers', icon: Building2 },
    { to: '/app/team', label: 'Team & counters', icon: Users },
    { to: '/app/profile', label: 'Profile', icon: CircleUserRound },
  ],
  staff: [
    { to: '/app', label: 'Counter overview', icon: LayoutDashboard, end: true },
    { to: '/app/queue', label: 'Customer queue', icon: Users },
    { to: '/app/profile', label: 'Profile', icon: CircleUserRound },
  ],
  customer: [
    { to: '/app', label: 'My dashboard', icon: LayoutDashboard, end: true },
    { to: '/app/centers', label: 'Find a service', icon: Building2 },
    { to: '/app/history', label: 'Token history', icon: Clock3 },
    { to: '/app/profile', label: 'Profile', icon: CircleUserRound },
  ],
}

export default function AppLayout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const [notificationsOpen, setNotificationsOpen] = useState(false)
  const [notifications, setNotifications] = useState([])
  const [notificationError, setNotificationError] = useState('')
  const links = navigation[user?.role] || navigation.customer
  const exit = () => { logout(); navigate('/') }
  const loadNotifications = useCallback(async () => {
    if (!user) return
    try {
      const { data } = await api.get('/notifications')
      setNotifications(data)
      setNotificationError('')
    } catch (error) { setNotificationError(getErrorMessage(error)) }
  }, [user])
  useEffect(() => { loadNotifications() }, [loadNotifications])
  useEffect(() => {
    window.addEventListener('qurex:notification', loadNotifications)
    return () => window.removeEventListener('qurex:notification', loadNotifications)
  }, [loadNotifications])
  const markRead = async (item) => {
    if (item.read) return
    try {
      await api.patch(`/notifications/${item.id}/read`)
      setNotifications((current) => current.map((notification) => notification.id === item.id ? { ...notification, read: true } : notification))
    } catch (error) { setNotificationError(getErrorMessage(error)) }
  }

  return <div className="app-shell">
    {open && <button aria-label="Close navigation" className="mobile-backdrop" onClick={() => setOpen(false)} />}
    <aside className={`sidebar ${open ? 'sidebar-open' : ''}`}>
      <div className="brand-lockup"><div className="brand-mark">Q</div><div><strong>QUREX</strong><span>QUEUE INTELLIGENCE</span></div><button className="mobile-close" onClick={() => setOpen(false)} aria-label="Close menu"><X size={18} /></button></div>
      <div className="workspace-label">WORKSPACE</div>
      <nav className="side-nav">
        {links.map(({ to, label, icon: Icon, end }) => <NavLink key={to} to={to} end={end} onClick={() => setOpen(false)} className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
          <Icon size={18} strokeWidth={1.8} /><span>{label}</span>{label === 'Customer queue' && <span className="nav-indicator" />}
        </NavLink>)}
      </nav>
      <div className="sidebar-bottom">
        <div className="system-status"><span className="live-dot" /> Queue systems online</div>
        <div className="profile-block"><div className="avatar">{user?.name?.slice(0, 1).toUpperCase() || 'Q'}</div><div className="profile-copy"><strong>{user?.name}</strong><span>{user?.role}</span></div><button aria-label="Sign out" className="icon-button" onClick={exit}><LogOut size={17} /></button></div>
      </div>
    </aside>
    <main className="main-panel">
      <header className="topbar">
        <button className="mobile-menu icon-button" onClick={() => setOpen(true)} aria-label="Open menu"><Menu size={19} /></button>
        <div className="breadcrumb"><span>QUREX</span><ChevronRight size={14} /><strong>{links.find((item) => item.to === location.pathname)?.label || 'Workspace'}</strong></div>
        <div className="topbar-right"><span className="topbar-date"><Activity size={15} /> Live operations</span><div className="notification-wrap"><button className="icon-button notification-button" aria-label="Notifications" aria-expanded={notificationsOpen} onClick={() => { setNotificationsOpen((value) => !value); if (!notificationsOpen) loadNotifications() }}><Bell size={17} />{notifications.some((item) => !item.read) && <span className="notification-count">{notifications.filter((item) => !item.read).length}</span>}</button>{notificationsOpen && <div className="notification-popover"><div className="notification-heading"><strong>Notifications</strong><button className="text-button" onClick={loadNotifications}>Refresh</button></div>{notificationError && <p className="notification-error">{notificationError}</p>}{notifications.length ? notifications.slice(0, 8).map((item) => <button key={item.id} className={`notification-item ${item.read ? '' : 'unread'}`} onClick={() => markRead(item)}><span className="notification-dot" /><span><strong>{item.title}</strong><small>{item.message}</small><small>{new Date(item.created_at).toLocaleString()}</small></span></button>) : <p className="notification-empty">You're all caught up.</p>}</div>}</div><div className="topbar-avatar">{user?.name?.slice(0, 1).toUpperCase()}</div></div>
      </header>
      <div className="content"><Outlet /></div>
    </main>
  </div>
}
