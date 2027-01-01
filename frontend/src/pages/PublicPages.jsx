import { useState } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { ArrowDownRight, ArrowRight, BarChart3, Clock3, Layers3, ShieldCheck, Sparkles } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { Field } from '../components/Ui'
import { getErrorMessage } from '../services/api'

export function LandingPage() {
  const { user } = useAuth()
  if (user) return <Navigate to="/app" replace />
  return <div className="landing">
    <header className="landing-nav"><Link className="brand-lockup" to="/"><div className="brand-mark">Q</div><div><strong>QUREX</strong><span>QUEUE INTELLIGENCE</span></div></Link><div className="landing-nav-actions"><Link className="nav-login" to="/login">Sign in</Link><Link className="button button-primary small" to="/register">Get started <ArrowRight size={15} /></Link></div></header>
    <main>
      <section className="hero">
        <div className="hero-copy"><div className="hero-pill"><span className="live-dot" /> INTELLIGENCE FOR EVERY LINE</div><h1>Turn waiting<br />into <span>well spent.</span></h1><p>Make every service visit feel effortless. QUREX brings real-time queue visibility and data-led wait predictions to the places people depend on.</p><div className="hero-actions"><Link className="button button-primary" to="/register">Create your account <ArrowRight size={16} /></Link><a className="button button-quiet" href="#platform">Explore the platform <ArrowDownRight size={16} /></a></div><div className="hero-note"><ShieldCheck size={16} /> Secure, role-based access for customers and teams</div></div>
        <div className="hero-visual"><div className="orbit orbit-one" /><div className="orbit orbit-two" /><div className="hero-orb"><div className="orb-ring" /><span>Q</span><div className="orbit-node node-a"><Clock3 size={15} /></div><div className="orbit-node node-b"><BarChart3 size={15} /></div></div><div className="floating-card wait-card"><span className="mini-label">WAIT-TIME MODEL</span><strong>ML <small>powered</small></strong><span className="trend"><Sparkles size={13} /> Based on live queue inputs</span></div><div className="floating-card live-card"><span className="live-dot" /><div><strong>Connected service centers</strong><small>Real-time queue updates</small></div></div></div>
      </section>
      <section className="trust-row"><span>BUILT FOR HIGH-TRUST SERVICES</span><div>Healthcare <i /> Banking <i /> Education <i /> Public services <i /> Service centers</div></section>
      <section className="platform-section" id="platform"><div className="section-heading"><p className="eyebrow">A BETTER WAY TO SERVE</p><h2>One platform. Every perspective.</h2><p>Useful visibility for the people waiting and the teams making progress.</p></div><div className="feature-grid"><article className="feature-card"><div className="feature-icon"><Clock3 /></div><h3>Know before you go</h3><p>Get a live token and a practical wait estimate before time in line becomes time lost.</p></article><article className="feature-card"><div className="feature-icon blue"><Layers3 /></div><h3>Keep service flowing</h3><p>Give staff the tools to call, complete, and manage queues at their counters.</p></article><article className="feature-card"><div className="feature-icon green"><BarChart3 /></div><h3>Improve with insight</h3><p>Understand demand, service performance, and peak periods with useful analytics.</p></article></div></section>
      <footer className="landing-footer"><Link className="brand-lockup" to="/"><div className="brand-mark">Q</div><strong>QUREX</strong></Link><span>Intelligent queues. More human service.</span><span>© 2026 QUREX</span></footer>
    </main>
  </div>
}

export function AuthPage({ mode }) {
  const { user, signIn } = useAuth()
  const navigate = useNavigate()
  const registering = mode === 'register'
  const [values, setValues] = useState({ name: '', email: '', password: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  if (user) return <Navigate to="/app" replace />

  const submit = async (event) => {
    event.preventDefault()
    setError('')
    setBusy(true)
    try {
      const payload = registering ? values : { email: values.email, password: values.password }
      await signIn(registering ? '/auth/register' : '/auth/login', payload)
      navigate('/app')
    } catch (requestError) { setError(getErrorMessage(requestError)) } finally { setBusy(false) }
  }

  return <div className="auth-page"><Link to="/" className="brand-lockup auth-brand"><div className="brand-mark">Q</div><div><strong>QUREX</strong><span>QUEUE INTELLIGENCE</span></div></Link><div className="auth-card"><div className="auth-icon"><ShieldCheck size={21} /></div><p className="eyebrow">{registering ? 'A MORE EFFICIENT VISIT' : 'WELCOME BACK'}</p><h1>{registering ? 'Create your account' : 'Sign in to QUREX'}</h1><p className="muted">{registering ? 'Join QUREX to manage your service visits.' : 'Access your queue workspace securely.'}</p>{error && <div className="notice error">{error}</div>}<form onSubmit={submit} className="auth-form">
    {registering && <Field label="Full name" autoComplete="name" required minLength={2} value={values.name} onChange={(e) => setValues({ ...values, name: e.target.value })} />}
    <Field label="Email address" type="email" autoComplete="email" required value={values.email} onChange={(e) => setValues({ ...values, email: e.target.value })} />
    <Field label="Password" type="password" autoComplete={registering ? 'new-password' : 'current-password'} required minLength={registering ? 8 : undefined} value={values.password} onChange={(e) => setValues({ ...values, password: e.target.value })} />
    {registering && <p className="form-hint">Use at least 8 characters. Your password is stored securely.</p>}
    <button className="button button-primary button-full" disabled={busy}>{busy ? 'Please wait…' : registering ? 'Create account' : 'Sign in'} <ArrowRight size={16} /></button>
  </form><div className="auth-switch">{registering ? 'Already have an account?' : 'New to QUREX?'} <Link to={registering ? '/login' : '/register'}>{registering ? 'Sign in' : 'Create an account'}</Link></div></div><div className="auth-footer">Protected access · Queue intelligence for better service</div></div>
}
