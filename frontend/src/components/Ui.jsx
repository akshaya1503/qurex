import { AlertCircle, CheckCircle2, LoaderCircle } from 'lucide-react'

export function PageHeader({ eyebrow, title, description, action }) {
  return <div className="page-header">
    <div><p className="eyebrow">{eyebrow}</p><h1>{title}</h1>{description && <p className="muted">{description}</p>}</div>
    {action && <div className="header-action">{action}</div>}
  </div>
}

export function Card({ children, className = '' }) {
  return <section className={`card ${className}`}>{children}</section>
}

export function MetricCard({ label, value, caption, icon: Icon, tone = 'violet' }) {
  return <Card className="metric-card">
    <div className={`metric-icon ${tone}`}>{Icon && <Icon size={19} />}</div>
    <div className="metric-value">{value ?? '—'}</div>
    <div className="metric-label">{label}</div>
    {caption && <div className="metric-caption">{caption}</div>}
  </Card>
}

export function Loading({ label = 'Loading data…' }) {
  return <div className="inline-state"><LoaderCircle className="spin" size={18} />{label}</div>
}

export function ErrorState({ message, onRetry }) {
  return <div className="notice error"><AlertCircle size={18} /><span>{message}</span>{onRetry && <button className="text-button" onClick={onRetry}>Retry</button>}</div>
}

export function EmptyState({ title, message }) {
  return <div className="empty-state"><CheckCircle2 size={26} /><h3>{title}</h3><p>{message}</p></div>
}

export function StatusBadge({ status }) {
  return <span className={`status-badge ${String(status).toLowerCase()}`}>{String(status).replace('_', ' ')}</span>
}

export function Field({ label, ...props }) {
  return <label className="field"><span>{label}</span><input {...props} /></label>
}
