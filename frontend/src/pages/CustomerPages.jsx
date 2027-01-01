import { useCallback, useEffect, useState } from 'react'
import { ArrowUpRight, Bell, Building2, CalendarDays, Clock3, MapPin, TicketCheck } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Card, EmptyState, ErrorState, Loading, PageHeader, StatusBadge } from '../components/Ui'
import QueueSocket from '../components/QueueSocket'
import api, { getErrorMessage } from '../services/api'
import { useAuth } from '../context/AuthContext'

export function CustomerDashboard() {
  const [tokens, setTokens] = useState([])
  const [queueSnapshot, setQueueSnapshot] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const load = useCallback(async () => {
    setError('')
    try { const { data } = await api.get('/tokens/mine'); setTokens(data) } catch (e) { setError(getErrorMessage(e)) } finally { setLoading(false) }
  }, [])
  const onQueueUpdate = useCallback((update) => {
    if (update.type === 'queue.snapshot') setQueueSnapshot(update)
    load()
  }, [load])
  useEffect(() => { load() }, [load])
  const active = tokens.find((token) => ['waiting', 'serving'].includes(token.status))
  const { user } = useAuth()

  return <><PageHeader eyebrow={`GOOD TO SEE YOU, ${user?.name?.split(' ')[0]?.toUpperCase() || 'THERE'}`} title="Your service, in view." description="Keep an eye on your visit and get a clearer picture of what's next." action={<Link className="button button-primary" to="/app/centers"><Building2 size={16} /> Find a service</Link>} />
    {active && <QueueSocket centerId={active.center_id} onUpdate={onQueueUpdate} />}
    {error && <ErrorState message={error} onRetry={load} />}
    <div className="customer-summary">
      <Card className="active-token-card">{loading ? <Loading /> : active ? <><div className="active-token-top"><span className="live-pill"><span className="live-dot" /> YOUR LIVE TOKEN</span><StatusBadge status={active.status} /></div><div className="token-display"><span className="token-number">{active.token_number}</span><div className="token-wait"><Clock3 size={18} /><div><strong>{Math.round(active.estimated_wait_minutes)} min</strong><small>{active.prediction_source === 'synthetic_development_data' ? 'synthetic development estimate' : 'estimated wait'}</small></div></div></div><div className="token-footer"><span>Issued {new Date(active.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span><span>{queueSnapshot?.current_serving_token ? `Serving now: ${queueSnapshot.current_serving_token}` : `${queueSnapshot?.waiting_count ?? '—'} people waiting`}</span></div><button className="button button-quiet cancel-button" onClick={async () => { try { await api.patch(`/tokens/${active.id}/status`, { status: 'cancelled' }); await load() } catch (e) { setError(getErrorMessage(e)) } }}>Cancel token</button></> : <div className="active-empty"><div className="empty-art"><TicketCheck size={29} /></div><div><p className="eyebrow">YOUR NEXT VISIT</p><h2>No active token yet</h2><p className="muted">Choose a service center and join a queue when you're ready.</p><Link className="text-link" to="/app/centers">Explore available services <ArrowUpRight size={15} /></Link></div></div>}</Card>
      <Card className="customer-side-card"><div className="card-title-row"><div><p className="eyebrow">YOUR ACTIVITY</p><h3>Visit history</h3></div><CalendarDays size={18} className="soft-icon" /></div><div className="activity-number">{tokens.length}<span> tokens</span></div><p className="muted">Your recent service activity across QUREX.</p><Link className="text-link" to="/app/history">View token history <ArrowUpRight size={15} /></Link><div className="activity-rule" /><div className="activity-foot"><Bell size={15} /><span>Notifications are linked to your live queue</span></div></Card>
    </div>
    <div className="section-title-row"><div><p className="eyebrow">RECENT ACTIVITY</p><h2>Recent tokens</h2></div><Link className="text-link" to="/app/history">See all <ArrowUpRight size={15} /></Link></div>
    <Card className="table-card">{loading ? <Loading /> : tokens.length ? <TokenTable tokens={tokens.slice(0, 5)} /> : <EmptyState title="No visits to show" message="Your tokens will appear here after you join a queue." />}</Card>
  </>
}

export function CentersPage() {``
  const [centers, setCenters] = useState([])
  const [services, setServices] = useState([])
  const [selected, setSelected] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState('')
  const [message, setMessage] = useState('')
  const load = useCallback(async () => {
    setError('')
    try { const { data } = await api.get('/centers'); setCenters(data) } catch (e) { setError(getErrorMessage(e)) } finally { setLoading(false) }
  }, [])
  useEffect(() => { load() }, [load])
  useEffect(() => {
    if (!selected) { setServices([]); return }
    api.get('/services', { params: { center_id: selected } }).then(({ data }) => setServices(data)).catch((e) => setError(getErrorMessage(e)))
  }, [selected])
  const joinQueue = async (service) => {
    setBusy(service.id); setError(''); setMessage('')
    try {
      const { data } = await api.post('/tokens', { center_id: selected, service_id: service.id })
      const estimateNote = data.prediction_source === 'synthetic_development_data'
        ? ' (synthetic development estimate)'
        : ''
      setMessage(`You're in! Your token is ${data.token_number}; estimated wait ${Math.round(data.estimated_wait_minutes)} minutes${estimateNote}.`)
    } catch (e) { setError(getErrorMessage(e)) } finally { setBusy('') }
  }
  return <><PageHeader eyebrow="SERVICE DIRECTORY" title="Find your service." description="Choose a center and service to get a digital token and a live wait estimate." />
    {error && <ErrorState message={error} onRetry={load} />}{message && <div className="notice success">{message}</div>}
    {loading ? <Loading label="Loading service centers…" /> : centers.length ? <div className="center-grid">{centers.map((center) => <Card className="center-card" key={center.id}><div className="center-card-head"><div className="center-icon"><Building2 size={19} /></div><span className="center-open"><span className="live-dot" /> ACTIVE</span></div><h3>{center.name}</h3><p className="center-address"><MapPin size={14} />{center.address}</p><p className="center-description">{center.description || 'Explore available services and join the queue digitally.'}</p><div className="center-meta"><Clock3 size={14} />{center.opening_hours}</div><button className="button button-quiet center-select" onClick={() => setSelected(selected === center.id ? '' : center.id)}>{selected === center.id ? 'Hide services' : 'View services'} <ArrowUpRight size={15} /></button>
      {selected === center.id && <div className="service-list">{services.length ? services.map((service) => <div className="service-option" key={service.id}><div><strong>{service.name}</strong><small>About {service.average_duration_minutes} min per customer</small></div><button disabled={busy === service.id} className="button button-primary small" onClick={() => joinQueue(service)}>{busy === service.id ? 'Joining…' : 'Get token'}</button></div>) : <p className="muted service-empty">No services available at this center yet.</p>}</div>}
    </Card>)}</div> : <Card><EmptyState title="No centers listed yet" message="Service centers will appear here once they are added by an administrator." /></Card>}
  </>
}

export function HistoryPage() {
  const [tokens, setTokens] = useState([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const load = useCallback(async () => { setError(''); try { const { data } = await api.get('/tokens/mine'); setTokens(data) } catch (e) { setError(getErrorMessage(e)) } finally { setLoading(false) } }, [])
  useEffect(() => { load() }, [load])
  return <><PageHeader eyebrow="YOUR ACTIVITY" title="Token history." description="A record of your recent and ongoing service visits." />{error && <ErrorState message={error} onRetry={load} />}<Card className="table-card">{loading ? <Loading /> : tokens.length ? <TokenTable tokens={tokens} /> : <EmptyState title="No token history" message="Tokens you generate will show up here." />}</Card></>
}

function TokenTable({ tokens }) {
  return <div className="table-wrap"><table><thead><tr><th>Token</th><th>Service center</th><th>Service</th><th>Date</th><th>Wait estimate</th><th>Status</th></tr></thead><tbody>{tokens.map((token) => <tr key={token.id}><td className="table-token">{token.token_number}</td><td>{token.center_name || 'Service center'}</td><td>{token.service_name || 'Service'}</td><td>{new Date(token.created_at).toLocaleDateString()}</td><td>{Math.round(token.estimated_wait_minutes)} min</td><td><StatusBadge status={token.status} /></td></tr>)}</tbody></table></div>
}

