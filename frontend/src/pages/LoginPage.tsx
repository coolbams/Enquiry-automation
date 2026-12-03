import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { adminLogin, fetchAdminSession } from '../api'
import {
  ArrowBackIcon,
  ArrowForwardIcon,
  ErrorOutlineIcon,
  LockIcon,
  PersonIcon,
  ShieldIcon,
  VerifiedUserIcon,
  VisibilityIcon,
  VisibilityOffIcon,
} from '../components/Icons'
import type { AppRoute } from '../types'

interface LoginPageProps {
  onNavigate: (to: AppRoute) => void
}

export function LoginPage({ onNavigate }: LoginPageProps) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    fetchAdminSession()
      .then((data) => {
        if (active && data.authenticated) onNavigate('/admin')
      })
      .catch(() => {
        // Not signed in yet; remain on login screen
      })
    return () => {
      active = false
    }
  }, [onNavigate])

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmitting(true)
    setErrorMsg(null)

    try {
      await adminLogin({ username: username.trim(), password })
      onNavigate('/admin')
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : 'Incorrect username or password',
      )
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="login-shell">
      <div className="login-topbar">
        <button
          type="button"
          className="m3-btn m3-btn-text"
          onClick={() => onNavigate('/')}
        >
          <ArrowBackIcon size={18} />
          <span>Back to contact form</span>
        </button>
      </div>

      <main className="login-center">
        <section className="login-card" aria-labelledby="login-title">
          <div className="login-badge">
            <ShieldIcon size={26} />
          </div>
          <div className="login-eyebrow">Northstar Admin</div>
          <h1 id="login-title" className="login-title">
            Sign in to dashboard
          </h1>
          <p className="login-subtitle">
            Access enquiry telemetry, email delivery status, and anti-spam audit
            logs.
          </p>

          <div className="demo-notice-card" role="note">
            <div className="demo-notice-title">Portfolio Demo Credentials</div>
            <div className="demo-notice-creds">
              <span>
                Username: <code>northadmin</code>
              </span>
              <span>
                Password: <code>northstar2026</code>
              </span>
            </div>
            <p className="demo-notice-warn">
              Public demo with a read-only admin portal &mdash; please do not
              submit sensitive personal information in the contact form.
            </p>
          </div>

          <form className="m3-form" onSubmit={handleSubmit}>
            {errorMsg && (
              <div className="m3-banner m3-banner--error" role="alert">
                <ErrorOutlineIcon size={18} />
                <span>{errorMsg}</span>
              </div>
            )}

            <div className="m3-field">
              <label className="m3-label" htmlFor="username">
                Username
              </label>
              <div className="m3-input-wrap">
                <span className="m3-input-leading-icon">
                  <PersonIcon size={18} />
                </span>
                <input
                  id="username"
                  name="username"
                  type="text"
                  className="m3-input m3-input--with-leading"
                  placeholder="northadmin"
                  autoComplete="username"
                  autoFocus
                  required
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                />
              </div>
            </div>

            <div className="m3-field">
              <label className="m3-label" htmlFor="password">
                Password
              </label>
              <div className="m3-input-wrap">
                <span className="m3-input-leading-icon">
                  <LockIcon size={18} />
                </span>
                <input
                  id="password"
                  name="password"
                  type={showPassword ? 'text' : 'password'}
                  className="m3-input m3-input--with-leading m3-input--with-trailing"
                  placeholder="Enter your password"
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
                <button
                  type="button"
                  className="m3-input-trailing-btn"
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  onClick={() => setShowPassword((prev) => !prev)}
                >
                  {showPassword ? (
                    <VisibilityOffIcon size={18} />
                  ) : (
                    <VisibilityIcon size={18} />
                  )}
                </button>
              </div>
            </div>

            <div className="m3-banner m3-banner--info">
              <VerifiedUserIcon size={18} />
              <span>Protected by HTTP-only signed session cookie.</span>
            </div>

            <button
              type="submit"
              className="m3-btn m3-btn-filled m3-btn-block"
              disabled={submitting}
            >
              <span>{submitting ? 'Signing in...' : 'Sign in'}</span>
              <ArrowForwardIcon size={18} />
            </button>
          </form>
        </section>

        <div className="login-meta-strip">
          <span className="login-meta-item">
            <span className="login-meta-dot" aria-hidden="true" />
            Honeypot Guard: Active
          </span>
          <span aria-hidden="true">&bull;</span>
          <span className="login-meta-item">
            <span className="login-meta-dot" aria-hidden="true" />
            5-Min Email Cooldown: Enabled
          </span>
        </div>
      </main>
    </div>
  )
}
