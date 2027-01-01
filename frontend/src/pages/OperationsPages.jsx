import { useCallback, useEffect, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { Bar, Doughnut, Line } from 'react-chartjs-2'
import { BarElement, CategoryScale, Chart as ChartJS, Filler, Legend, LinearScale, LineElement, PointElement, Tooltip, ArcElement } from 'chart.js'
import { Activity, ArrowUpRight, Check, ChevronDown, CirclePause, CirclePlay, Clock3, Plus, RefreshCw, Users, X } from 'lucide-react'
import { Card, EmptyState, ErrorState, Field, Loading, MetricCard, PageHeader, StatusBadge } from '../components/Ui'
import api, { getErrorMessage } from '../services/api'
import QueueSocket from '../components/QueueSocket'
import { useAuth } from '../context/AuthContext'

ChartJS.register(CategoryScale, LinearScale, BarElement, LineElement, PointElement, ArcElement, Tooltip, Legend, Filler)

const chartOptions = {
  responsive: true, maintainAspectRatio: false,
  plugins: { legend: { display: false }, tooltip: { backgroundColor: '#171d31', titleColor: '#f5f6fb', bodyColor: '#aeb6ce', borderColor: '#303750', borderWidth: 1, padding: 12 } },
  scales: {
    x: { grid: { display: false }, ticks: { color: '#78819e', font: { size: 11 } }, border: { display: false } },
    y: { grid: { color: 'rgba(125, 139, 179, .1)' }, ticks: { color: '#78819e', font: { size: 11 }, precision: 0 }, border: { display: false } },
  },
}

export function AdminDashboard() {
  const [data, setData] = useState(null)
  const [recommendations, setRecommendations] = useState([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const load = useCallback(async () => {
    setError('')
    try {
      const [dashboard, smart] = await Promise.all([api.get('/analytics/dashboard'), api.get('/analytics/recommendations')])
      setData(dashboard.data); setRecommendations(smart.data.recommendations)
    } catch (e) { setError(getErrorMessage(e)) } finally { setLoading(false) }
  }, [])
  useEffect(() => { load() }, [load])
  const hours = data?.peak_hours || []
  const services = data?.service_performance || []
  return <><PageHeader eyebrow="OPERATIONS OVERVIEW" title="Good morning, admin." description="A clear view of queues and service performance across your centers." action={<button className="button button-quiet" onClick={load}><RefreshCw size={15} /> Refresh data</button>} />
    {error && <ErrorState message={error} onRetry={load} />}
    {loading ? <div className="metric-grid">{[1, 2, 3, 4].map((n) => <div className="skeleton metric-skeleton" key={n} />)}</div> : <>
      <div className="metric-grid">
        <MetricCard label="Total customers" value={data?.total_customers?.toLocaleString()} caption="Active accounts" icon={Users} />
        <MetricCard label="Tokens generated" value={data?.total_tokens?.toLocaleString()} caption="Across all service centers" icon={Activity} tone="blue" />
        <MetricCard label="Waiting now" value={data?.waiting_customers?.toLocaleString()} caption={`${data?.currently_serving || 0} currently being served`} icon={Clock3} tone="amber" />
        <MetricCard label="Active counters" value={data?.active_counters?.toLocaleString()} caption={`${data?.service_centers || 0} service centers`} icon={Check} tone="green" />
      </div>
      <div className="analytics-grid">
        <Card className="chart-card"><div className="card-title-row"><div><p className="eyebrow">CUSTOMER DEMAND</p><h3>Queue activity by hour</h3></div><span className="chart-legend"><i /> Tokens</span></div>{hours.length ? <div className="chart-area"><Bar options={chartOptions} data={{ labels: hours.map((item) => `${String(item.hour).padStart(2, '0')}:00`), datasets: [{ data: hours.map((item) => item.count), backgroundColor: 'rgba(146, 111, 255, .76)', hoverBackgroundColor: '#a58aff', borderRadius: 5, maxBarThickness: 26 }] }} /></div> : <EmptyState title="No demand data yet" message="Token activity will populate the hourly chart." />}</Card>
        <Card className="chart-card"><div className="card-title-row"><div><p className="eyebrow">SERVICE MIX</p><h3>Services used</h3></div></div>{services.length ? <><div className="donut-area"><Doughnut data={{ labels: services.map((item) => item.service_name), datasets: [{ data: services.map((item) => item.tokens), backgroundColor: ['#9b7aff', '#69a7ff', '#64d8bc', '#ffbc68', '#f281a9'], borderColor: '#11172a', borderWidth: 4, hoverOffset: 4 }] }} options={{ ...chartOptions, cutout: '72%', scales: {} }} /></div><div className="mini-legend">{services.slice(0, 4).map((service, i) => <span key={service.service_id}><i style={{ background: ['#9b7aff', '#69a7ff', '#64d8bc', '#ffbc68'][i] }} />{service.service_name}<b>{service.tokens}</b></span>)}</div></> : <EmptyState title="No service activity" message="Service usage appears as customers generate tokens." />}</Card>
      </div>
      <div className="section-title-row"><div><p className="eyebrow">SMART OPERATIONS</p><h2>Recommendations</h2></div><span className="review-label">Review before acting</span></div>
      <Card className="recommendations">{recommendations.length ? recommendations.map((item) => <div className="recommendation-row" key={`${item.center_id}-${item.type}`}><span className={`recommendation-dot ${item.priority}`} /><div><strong>Queue capacity review</strong><p>{item.message}</p><small>Suggested action · Administrator approval required</small></div><StatusBadge status={item.priority} /></div>) : <EmptyState title="No capacity alerts" message="There are no queue overload recommendations right now." />}</Card>
    </>}
  </>
}

export function AnalyticsPage() {
  const [data, setData] = useState(null)
  const [rows, setRows] = useState([])
  const [model, setModel] = useState(null)
  const [centers, setCenters] = useState([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const load = useCallback(async () => {
    setError('')
    try {
      const [analytics, report, model, centers] = await Promise.all([
        api.get('/analytics/dashboard'), api.get('/analytics/reports'),
        api.get('/predictions/model-metrics'), api.get('/analytics/centers'),
      ])
      setData(analytics.data); setRows(report.data); setModel(model.data); setCenters(centers.data)
    } catch (e) { setError(getErrorMessage(e)) } finally { setLoading(false) }
  }, [])
  useEffect(() => { load() }, [load])
  return <><PageHeader eyebrow="PERFORMANCE & INSIGHTS" title="Analytics & reports." description="Understand service demand, queue outcomes, and operational efficiency." action={<button className="button button-quiet" onClick={load}><RefreshCw size={15} /> Refresh report</button>} />{error && <ErrorState message={error} onRetry={load} />}{loading ? <Loading /> : <><div className="metric-grid three">
    <MetricCard label="Average wait" value={`${data?.average_wait_minutes || 0} min`} caption="Based on completed queue history" icon={Clock3} />
    <MetricCard label="Completed services" value={data?.completed_services || 0} caption="All recorded time periods" icon={Check} tone="green" />
    <MetricCard label="No-show rate" value={`${Math.round((data?.no_show_rate || 0) * 100)}%`} caption={`${data?.no_show_count || 0} skipped tokens`} icon={Users} tone="amber" />
  </div><Card className="chart-card analytics-wide"><div className="card-title-row"><div><p className="eyebrow">TRAFFIC PATTERN</p><h3>Token volume by hour</h3></div></div>{data?.peak_hours?.length ? <div className="chart-area tall"><Line options={{ ...chartOptions, plugins: { ...chartOptions.plugins, filler: { propagate: true } } }} data={{ labels: data.peak_hours.map((x) => `${String(x.hour).padStart(2, '0')}:00`), datasets: [{ data: data.peak_hours.map((x) => x.count), borderColor: '#a186ff', backgroundColor: 'rgba(151, 119, 255, .12)', fill: true, tension: .38, pointRadius: 3, pointBackgroundColor: '#b5a0ff' }] }} /></div> : <EmptyState title="Insufficient data" message="Analytics will appear after the first customer tokens are created." />}</Card>
    <div className="section-title-row"><div><p className="eyebrow">MODEL VALIDATION</p><h2>Wait-time model comparison</h2></div><span className="review-label">Selected by validation RMSE</span></div>
    {model?.data_source === 'synthetic_development_data' && <div className="notice model-notice">Synthetic development data only — these evaluation metrics are not based on customer history.</div>}
    <Card className="table-card">{model?.metrics && <div className="table-wrap"><table><thead><tr><th>Model</th><th>Validation MAE</th><th>Validation RMSE</th><th>Validation R²</th><th>Test MAE</th><th>Test RMSE</th><th>Test R²</th><th>Selected</th></tr></thead><tbody>{Object.entries(model.metrics).map(([name, metrics]) => <tr key={name}><td>{name}</td><td>{metrics.validation.mae.toFixed(1)}</td><td>{metrics.validation.rmse.toFixed(1)}</td><td>{metrics.validation.r2.toFixed(2)}</td><td>{metrics.test.mae.toFixed(1)}</td><td>{metrics.test.rmse.toFixed(1)}</td><td>{metrics.test.r2.toFixed(2)}</td><td>{model.selected_model === name ? <StatusBadge status="active" /> : '—'}</td></tr>)}</tbody></table></div>}</Card>
    <div className="section-title-row"><div><p className="eyebrow">MULTI-CENTER VIEW</p><h2>Center comparison</h2></div><span className="review-label">Average wait · last 30 days</span></div>
    <Card className="table-card">{centers.length ? <div className="table-wrap"><table><thead><tr><th>Service center</th><th>Tokens generated</th><th>Waiting</th><th>Serving</th><th>Completed</th><th>Active counters</th><th>Average wait</th></tr></thead><tbody>{centers.map((center) => <tr key={center.center_id}><td>{center.name}</td><td>{center.total_tokens}</td><td>{center.waiting}</td><td>{center.serving}</td><td>{center.completed}</td><td>{center.active_counters}</td><td>{center.average_wait_minutes} min</td></tr>)}</tbody></table></div> : <EmptyState title="No centers to compare" message="Add centers and queue activity to see a comparison." />}</Card>
    <div className="section-title-row"><div><p className="eyebrow">QUEUE HISTORY</p><h2>Recent outcomes</h2></div><span className="review-label">{rows.length} records · last 7 days</span></div><Card className="table-card">{rows.length ? <div className="table-wrap"><table><thead><tr><th>Token ID</th><th>Center</th><th>Service</th><th>Wait duration</th><th>Outcome</th><th>Completed</th></tr></thead><tbody>{rows.slice(0, 20).map((row, i) => <tr key={`${row.token_id}-${i}`}><td className="table-token">{row.token_id?.slice(0, 10)}</td><td>{row.center_id?.slice(0, 8)}</td><td>{row.service_id?.slice(0, 8)}</td><td>{Math.round(row.wait_minutes || 0)} min</td><td><StatusBadge status={row.status} /></td><td>{new Date(row.created_at).toLocaleString()}</td></tr>)}</tbody></table></div> : <EmptyState title="No reports yet" message="Queue outcomes will appear here as services are completed." />}</Card></>}</>
}

export function StaffDashboard() {
  const { user } = useAuth()
  const [counters, setCounters] = useState([])
  const [queue, setQueue] = useState([])
  const [selected, setSelected] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState('')
  const load = useCallback(async () => {
    setError('')
    try {
      const [counterResponse, queueResponse] = await Promise.all([
        api.get('/counters'), user?.center_id ? api.get(`/tokens/center/${user.center_id}`) : Promise.resolve({ data: [] }),
      ])
      setCounters(counterResponse.data); setQueue(queueResponse.data)
      setSelected((value) => value || counterResponse.data[0]?.id || '')
    } catch (e) { setError(getErrorMessage(e)) } finally { setLoading(false) }
  }, [user?.center_id])
  useEffect(() => { load() }, [load])
  const onSocket = useCallback(() => { load() }, [load])
  const currentCounter = counters.find((counter) => counter.id === selected)
  const activeToken = queue.find((token) => token.status === 'serving' && token.counter_id === selected)
  const waiting = queue.filter((token) => token.status === 'waiting')
  const callNext = async () => {
    setBusy('next'); setError('')
    try { await api.post(`/counters/${selected}/next`); await load() } catch (e) { setError(getErrorMessage(e)) } finally { setBusy('') }
  }
  const updateCounter = async (paused) => {
    setBusy('pause'); setError('')
    try { await api.patch(`/counters/${selected}/state`, { paused }); await load() } catch (e) { setError(getErrorMessage(e)) } finally { setBusy('') }
  }
  const updateToken = async (tokenId, status) => {
    setBusy(tokenId); setError('')
    try { await api.patch(`/tokens/${tokenId}/status`, { status }); await load() } catch (e) { setError(getErrorMessage(e)) } finally { setBusy('') }
  }
  return <><PageHeader eyebrow="STAFF WORKSPACE" title="Keep the line moving." description="Manage your assigned counters and serve customers in order." action={<button className="button button-quiet" onClick={load}><RefreshCw size={15} /> Refresh</button>} />{currentCounter && <QueueSocket centerId={currentCounter.center_id} onUpdate={onSocket} />}{error && <ErrorState message={error} onRetry={load} />}
    {loading ? <Loading /> : <><div className="staff-toolbar"><div><p className="eyebrow">YOUR COUNTER</p><div className="counter-select-wrap"><select value={selected} onChange={(e) => setSelected(e.target.value)} aria-label="Select counter">{counters.map((counter) => <option value={counter.id} key={counter.id}>{counter.name}</option>)}</select><ChevronDown size={16} /></div></div><div className="counter-state"><span className={`live-dot ${currentCounter?.paused ? 'paused' : ''}`} />{currentCounter?.paused ? 'Paused' : 'Accepting customers'}</div></div>
      {!counters.length ? <Card><EmptyState title="No assigned counters" message="Ask an administrator to assign a counter to your staff account." /></Card> : <><div className="metric-grid three"><MetricCard label="Waiting customers" value={waiting.length} caption="Across this service center" icon={Users} tone="amber" /><MetricCard label="Now serving" value={activeToken?.token_number || '—'} caption={activeToken ? 'At your counter' : 'No customer currently serving'} icon={Activity} tone="blue" /><MetricCard label="Counter status" value={currentCounter?.paused ? 'Paused' : 'Open'} caption={currentCounter?.name} icon={CirclePlay} /></div>
        <Card className="serving-card"><div><p className="eyebrow">CURRENTLY SERVING</p><h2>{activeToken?.token_number || 'Ready for next customer'}</h2><p className="muted">{activeToken ? `Serving since ${new Date(activeToken.serving_started_at || activeToken.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}` : 'Call the next token when your counter is ready.'}</p></div><div className="serving-actions">{activeToken && <button className="button button-primary" disabled={Boolean(busy)} onClick={() => updateToken(activeToken.id, 'completed')}><Check size={16} /> Complete service</button>}<button className="button button-quiet" disabled={!selected || Boolean(busy)} onClick={() => updateCounter(!currentCounter?.paused)}>{currentCounter?.paused ? <CirclePlay size={16} /> : <CirclePause size={16} />}{currentCounter?.paused ? 'Resume counter' : 'Pause counter'}</button>{!currentCounter?.paused && <button className="button button-secondary" disabled={!selected || busy === 'next'} onClick={callNext}>{busy === 'next' ? 'Calling…' : 'Call next token'} <ArrowUpRight size={16} /></button>}</div></Card>
        <div className="section-title-row"><div><p className="eyebrow">LIVE QUEUE</p><h2>Waiting customers</h2></div><span className="review-label">{waiting.length} in line</span></div><Card className="table-card">{waiting.length ? <div className="table-wrap"><table><thead><tr><th>Position</th><th>Token</th><th>Estimated wait</th><th>Joined</th><th>Action</th></tr></thead><tbody>{waiting.map((token, i) => <tr key={token.id}><td><span className="queue-position">{String(i + 1).padStart(2, '0')}</span></td><td className="table-token">{token.token_number}</td><td>{Math.round(token.estimated_wait_minutes)} min</td><td>{new Date(token.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</td><td><button className="text-button" disabled={Boolean(busy)} onClick={() => updateToken(token.id, 'skipped')}>Skip <X size={14} /></button></td></tr>)}</tbody></table></div> : <EmptyState title="Queue is clear" message="Waiting customers will appear here as they join." />}</Card></>}</>}
  </>
}

export function ManagementPage() {
  const location = useLocation()
  const [centers, setCenters] = useState([])
  const [counters, setCounters] = useState([])
  const [services, setServices] = useState([])
  const [staff, setStaff] = useState([])
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [busy, setBusy] = useState('')
  const [tab, setTab] = useState(location.pathname.endsWith('/team') ? 'counters' : 'centers')
  const [centerId, setCenterId] = useState('')
  const [centerForm, setCenterForm] = useState({ name: '', address: '', description: '', opening_hours: '09:00 - 17:00' })
  const [serviceForm, setServiceForm] = useState({ name: '', average_duration_minutes: 10, description: '' })
  const [counterForm, setCounterForm] = useState({ name: '', service_ids: [] })
  const [staffForm, setStaffForm] = useState({ name: '', email: '', password: '', counter_ids: [] })
  const load = useCallback(async () => {
    try {
      const [centerResult, counterResult, staffResult] = await Promise.all([api.get('/centers'), api.get('/counters'), api.get('/users')])
      setCenters(centerResult.data); setCounters(counterResult.data); setStaff(staffResult.data)
      setCenterId((current) => current || centerResult.data[0]?.id || '')
    } catch (e) { setError(getErrorMessage(e)) }
  }, [])
  useEffect(() => { load() }, [load])
  useEffect(() => {
    if (centerId) api.get('/services', { params: { center_id: centerId } }).then(({ data }) => setServices(data)).catch((e) => setError(getErrorMessage(e)))
  }, [centerId])
  const submit = async (event) => {
    event.preventDefault(); setError(''); setSuccess(''); setBusy('save')
    try {
      if (tab === 'centers') {
        await api.post('/centers', centerForm)
        setCenterForm({ name: '', address: '', description: '', opening_hours: '09:00 - 17:00' })
        setSuccess('Service center created.')
      } else if (tab === 'services') {
        await api.post('/services', { ...serviceForm, center_id: centerId, average_duration_minutes: Number(serviceForm.average_duration_minutes) })
        setServiceForm({ name: '', average_duration_minutes: 10, description: '' })
        setSuccess('Service added to this center.')
      } else if (tab === 'counters') {
        await api.post('/counters', { ...counterForm, center_id: centerId })
        setCounterForm({ name: '', service_ids: [] }); setSuccess('Counter created.')
      } else {
        await api.post('/users/staff', { ...staffForm, center_id: centerId })
        setStaffForm({ name: '', email: '', password: '', counter_ids: [] }); setSuccess('Staff account created.')
      }
      await load()
    } catch (e) { setError(getErrorMessage(e)) } finally { setBusy('') }
  }
  const toggleCounter = (id) => setStaffForm((form) => ({ ...form, counter_ids: form.counter_ids.includes(id) ? form.counter_ids.filter((x) => x !== id) : [...form.counter_ids, id] }))
  const centerCounters = counters.filter((counter) => counter.center_id === centerId)
  return <><PageHeader eyebrow="ADMINISTRATION" title="Manage your operation." description="Set up centers, services, counters, and the staff who run them." action={<button className="button button-quiet" onClick={load}><RefreshCw size={15} /> Refresh</button>} />{error && <ErrorState message={error} onRetry={load} />}{success && <div className="notice success">{success}</div>}
    <div className="management-layout"><Card className="management-card"><div className="management-tabs">{[['centers', 'Service centers'], ['services', 'Services'], ['counters', 'Counters'], ['staff', 'Staff']].map(([value, label]) => <button key={value} className={tab === value ? 'selected' : ''} onClick={() => setTab(value)}>{label}</button>)}</div><form className="management-form" onSubmit={submit}>
      {tab !== 'centers' && <label className="field"><span>Service center</span><select value={centerId} onChange={(e) => setCenterId(e.target.value)} required><option value="">Select a center</option>{centers.map((center) => <option key={center.id} value={center.id}>{center.name}</option>)}</select></label>}
      {tab === 'centers' && <><Field label="Center name" value={centerForm.name} onChange={(e) => setCenterForm({ ...centerForm, name: e.target.value })} required /><Field label="Address" value={centerForm.address} onChange={(e) => setCenterForm({ ...centerForm, address: e.target.value })} required /><Field label="Description" value={centerForm.description} onChange={(e) => setCenterForm({ ...centerForm, description: e.target.value })} /><Field label="Opening hours" value={centerForm.opening_hours} onChange={(e) => setCenterForm({ ...centerForm, opening_hours: e.target.value })} /></>}
      {tab === 'services' && <><Field label="Service name" value={serviceForm.name} onChange={(e) => setServiceForm({ ...serviceForm, name: e.target.value })} required /><Field label="Average service duration (minutes)" type="number" min="1" max="240" value={serviceForm.average_duration_minutes} onChange={(e) => setServiceForm({ ...serviceForm, average_duration_minutes: e.target.value })} required /><Field label="Description" value={serviceForm.description} onChange={(e) => setServiceForm({ ...serviceForm, description: e.target.value })} /></>}
      {tab === 'counters' && <><Field label="Counter name" value={counterForm.name} onChange={(e) => setCounterForm({ ...counterForm, name: e.target.value })} required /><p className="form-hint">An empty service assignment makes this counter available to all services in the center.</p></>}
      {tab === 'staff' && <><Field label="Full name" value={staffForm.name} onChange={(e) => setStaffForm({ ...staffForm, name: e.target.value })} required /><Field label="Email address" type="email" value={staffForm.email} onChange={(e) => setStaffForm({ ...staffForm, email: e.target.value })} required /><Field label="Temporary password" type="password" minLength="8" value={staffForm.password} onChange={(e) => setStaffForm({ ...staffForm, password: e.target.value })} required /><div className="field"><span>Assign counters (optional)</span><div className="checkbox-list">{centerCounters.map((counter) => <label key={counter.id}><input type="checkbox" checked={staffForm.counter_ids.includes(counter.id)} onChange={() => toggleCounter(counter.id)} />{counter.name}</label>)}</div></div></>}
      <button className="button button-primary" disabled={busy === 'save' || (tab !== 'centers' && !centerId)}>{busy ? 'Saving…' : <><Plus size={16} /> Save {tab === 'centers' ? 'center' : tab === 'staff' ? 'staff member' : tab.slice(0, -1)}</>}</button>
    </form></Card><Card className="management-list"><div className="card-title-row"><div><p className="eyebrow">CURRENT SETUP</p><h3>{tab === 'centers' ? 'Service centers' : tab === 'services' ? 'Services' : tab === 'counters' ? 'Counters' : 'Team members'}</h3></div><span className="review-label">{tab === 'centers' ? centers.length : tab === 'services' ? services.length : tab === 'counters' ? counters.length : staff.filter((x) => x.role === 'staff').length} total</span></div>
      {(tab === 'centers' ? centers : tab === 'services' ? services : tab === 'counters' ? counters : staff.filter((x) => x.role === 'staff')).length ? <div className="managed-items">{(tab === 'centers' ? centers : tab === 'services' ? services : tab === 'counters' ? counters : staff.filter((x) => x.role === 'staff')).map((item) => <div className="managed-item" key={item.id}><div className="managed-avatar">{(item.name || item.email || 'Q')[0].toUpperCase()}</div><div><strong>{item.name || item.email}</strong><small>{item.address || item.email || item.center_id?.slice(0, 8) || 'Active'}</small></div>{tab === 'counters' && <StatusBadge status={item.paused ? 'paused' : 'active'} />}</div>)}</div> : <EmptyState title="Nothing here yet" message="Add the first item using the form." />}
    </Card></div>
  </>
}

export function ProfilePage() {
  const { user } = useAuth()
  return <><PageHeader eyebrow="ACCOUNT SETTINGS" title="Your profile." description="Your QUREX account details and access role." /><Card className="profile-card"><div className="profile-large-avatar">{user?.name?.slice(0, 1).toUpperCase()}</div><div><p className="eyebrow">ACCOUNT</p><h2>{user?.name}</h2><p className="muted">{user?.email}</p><StatusBadge status={user?.role} /></div></Card></>
}
