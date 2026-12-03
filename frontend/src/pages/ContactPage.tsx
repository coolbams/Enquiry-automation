import { useState } from 'react'
import type { FormEvent } from 'react'
import { submitEnquiry } from '../api'
import {
  ArrowForwardIcon,
  CheckIcon,
  ErrorOutlineIcon,
  ForumIcon,
  MarkEmailReadIcon,
  NorthstarMark,
  ScheduleIcon,
} from '../components/Icons'
import type { AppRoute } from '../types'

interface ContactPageProps {
  onNavigate: (to: AppRoute) => void
}

export function ContactPage({ onNavigate }: ContactPageProps) {
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [message, setMessage] = useState('')
  const [website, setWebsite] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [successMsg, setSuccessMsg] = useState<string | null>(null)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmitting(true)
    setSuccessMsg(null)
    setErrorMsg(null)

    try {
      const result = await submitEnquiry({ name, email, message, website })
      setSuccessMsg(result.message)
      setName('')
      setEmail('')
      setMessage('')
      setWebsite('')
    } catch (err) {
      setErrorMsg(
        err instanceof Error
          ? err.message
          : 'We could not send your enquiry. Please try again.',
      )
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="contact-shell">
      <div className="ambient-orb ambient-orb--primary" aria-hidden="true" />
      <div className="ambient-orb ambient-orb--tertiary" aria-hidden="true" />

      <header className="m3-topbar">
        <div className="m3-topbar-inner">
          <button
            type="button"
            className="m3-brand"
            onClick={() => onNavigate('/')}
          >
            <NorthstarMark size={34} />
            <span className="m3-brand-title">Northstar</span>
          </button>

          <button
            type="button"
            className="m3-btn m3-btn-text"
            onClick={() => onNavigate('/login')}
          >
            Admin sign in
          </button>
        </div>
      </header>

      <main className="contact-main">
        <section className="contact-intro" aria-labelledby="contact-title">
          <span className="m3-eyebrow-pill">LET&apos;S TALK</span>
          <h1 id="contact-title" className="contact-headline">
            We&rsquo;d love to hear from you.
          </h1>
          <p className="contact-lead">
            Have a question or an idea? Send us a note and our team will be in
            touch.
          </p>

          <div className="response-sla-card">
            <span className="m3-ping-dot" aria-hidden="true" />
            <ScheduleIcon size={20} />
            <span>We usually reply within one business day</span>
          </div>

          <div className="reassurance-list">
            <div className="reassurance-item">
              <span className="reassurance-badge reassurance-badge--primary">
                <MarkEmailReadIcon size={18} />
              </span>
              <span>Instant confirmation email sent automatically</span>
            </div>
            <div className="reassurance-item">
              <span className="reassurance-badge reassurance-badge--tertiary">
                <ForumIcon size={18} />
              </span>
              <span>Direct response from the Northstar team</span>
            </div>
          </div>
        </section>

        <section aria-label="Enquiry form">
          <div className="m3-form-card">
            <form className="m3-form" onSubmit={handleSubmit}>
              <div className="hp-field" aria-hidden="true">
                <label htmlFor="website">Website</label>
                <input
                  id="website"
                  name="website"
                  type="text"
                  tabIndex={-1}
                  autoComplete="off"
                  value={website}
                  onChange={(e) => setWebsite(e.target.value)}
                />
              </div>

              <div className="m3-field">
                <label className="m3-label" htmlFor="name">
                  Your name
                </label>
                <input
                  id="name"
                  name="name"
                  type="text"
                  className="m3-input"
                  placeholder="Alex Morgan"
                  autoComplete="name"
                  maxLength={100}
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                />
              </div>

              <div className="m3-field">
                <label className="m3-label" htmlFor="email">
                  Email address
                </label>
                <input
                  id="email"
                  name="email"
                  type="email"
                  className="m3-input"
                  placeholder="alex@example.com"
                  autoComplete="email"
                  maxLength={100}
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                />
              </div>

              <div className="m3-field">
                <label className="m3-label" htmlFor="message">
                  How can we help?
                </label>
                <textarea
                  id="message"
                  name="message"
                  rows={5}
                  className="m3-textarea"
                  placeholder="Tell us a little about what you have in mind..."
                  maxLength={500}
                  required
                  value={message}
                  onChange={(e) => setMessage(e.target.value)}
                />
                <div className="m3-field-meta">
                  <span>We keep your message private.</span>
                  <span>{message.length} / 500 characters</span>
                </div>
              </div>

              <button
                type="submit"
                className="m3-btn m3-btn-filled m3-btn-block"
                disabled={submitting}
              >
                <span>{submitting ? 'Sending...' : 'Send your enquiry'}</span>
                <ArrowForwardIcon size={18} />
              </button>

              <div role="status" aria-live="polite">
                {successMsg && (
                  <div className="m3-banner m3-banner--success">
                    <CheckIcon size={18} />
                    <div>
                      <strong>{successMsg}</strong> &mdash; check your inbox for
                      confirmation.
                    </div>
                  </div>
                )}

                {errorMsg && (
                  <div className="m3-banner m3-banner--error">
                    <ErrorOutlineIcon size={18} />
                    <span>{errorMsg}</span>
                  </div>
                )}
              </div>
            </form>
          </div>
        </section>
      </main>

      <footer className="m3-footer">Thoughtful conversations start here.</footer>
    </div>
  )
}
