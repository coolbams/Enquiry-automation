import { Fragment, useCallback, useEffect, useMemo, useState } from 'react'
import {
  ApiError,
  adminLogout,
  fetchAdminBots,
  fetchAdminEnquiries,
  fetchAdminStats,
} from '../api'
import {
  AccountTreeIcon,
  CheckIcon,
  ContentCopyIcon,
  DoneAllIcon,
  ErrorOutlineIcon,
  ExpandMoreIcon,
  InboxIcon,
  LogoutIcon,
  MailIcon,
  MarkEmailReadIcon,
  RefreshIcon,
  SearchIcon,
  SecurityIcon,
  ShieldIcon,
  SmartToyIcon,
  WarningIcon,
} from '../components/Icons'
import type { AdminStats, AppRoute, EnquiryDetails, EnquiryLog } from '../types'

interface AdminDashboardPageProps {
  onNavigate: (to: AppRoute) => void
}

type ActiveTab = 'enquiries' | 'bots'
type StatusFilter =
  | 'all'
  | 'email_sent'
  | 'email_failed'
  | 'cooldown_skipped'
  | 'received'

const PAGE_SIZE = 50

function formatUtcParts(iso: string): { date: string; time: string } {
  const normalized = /[zZ]|[+-]\d{2}:\d{2}$/.test(iso) ? iso : `${iso}Z`
  const parsed = new Date(normalized)
  if (Number.isNaN(parsed.getTime())) {
    return { date: '-', time: '' }
  }
  const formatted = parsed.toISOString().replace('T', ' ').slice(0, 19)
  const [date, time] = formatted.split(' ')
  return { date, time: `${time} UTC` }
}

function getInitials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean)
  if (parts.length === 0) return '?'
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase()
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase()
}

function getLatestStatus(enquiry: EnquiryDetails): string {
  if (!enquiry.logs || enquiry.logs.length === 0) return 'received'
  return enquiry.logs[enquiry.logs.length - 1].status
}

function StatusBadge({ status }: { status: string }) {
  const known = [
    'email_sent',
    'email_failed',
    'cooldown_skipped',
    'received',
    'bot_blocked',
  ]
  const modifier = known.includes(status) ? status : 'received'

  return (
    <span className={`status-chip status-chip--${modifier}`}>
      {status === 'email_sent' && <DoneAllIcon size={14} />}
      {status === 'email_failed' && <WarningIcon size={14} />}
      {status === 'bot_blocked' && <SecurityIcon size={14} />}
      <span>{status}</span>
    </span>
  )
}

export function AdminDashboardPage({ onNavigate }: AdminDashboardPageProps) {
  const [stats, setStats] = useState<AdminStats>({
    total_enquiries: 0,
    emails_sent: 0,
    emails_failed: 0,
    bots_blocked: 0,
  })
  const [enquiries, setEnquiries] = useState<EnquiryDetails[]>([])
  const [bots, setBots] = useState<EnquiryLog[]>([])
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)
  const [activeTab, setActiveTab] = useState<ActiveTab>('enquiries')
  const [searchQuery, setSearchQuery] = useState('')
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('all')
  const [enquiryPage, setEnquiryPage] = useState(0)
  const [botPage, setBotPage] = useState(0)
  const [expandedIds, setExpandedIds] = useState<Set<string>>(() => new Set())
  const [copiedId, setCopiedId] = useState<string | null>(null)

  const fetchDashboardData = useCallback(
    async (ePage: number, bPage: number) => {
      const [statsData, enquiriesData, botsData] = await Promise.all([
        fetchAdminStats(),
        fetchAdminEnquiries(ePage * PAGE_SIZE, PAGE_SIZE),
        fetchAdminBots(bPage * PAGE_SIZE, PAGE_SIZE),
      ])
      return { statsData, enquiriesData, botsData }
    },
    [],
  )

  const handleRefresh = useCallback(async () => {
    setRefreshing(true)
    try {
      const { statsData, enquiriesData, botsData } = await fetchDashboardData(
        enquiryPage,
        botPage,
      )
      setStats(statsData)
      setEnquiries(enquiriesData)
      setBots(botsData)
      setErrorMsg(null)
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        onNavigate('/login')
        return
      }
      setErrorMsg(
        err instanceof Error
          ? err.message
          : 'Unable to load dashboard telemetry.',
      )
    } finally {
      setRefreshing(false)
    }
  }, [botPage, enquiryPage, fetchDashboardData, onNavigate])

  useEffect(() => {
    let active = true
    fetchDashboardData(enquiryPage, botPage)
      .then(({ statsData, enquiriesData, botsData }) => {
        if (!active) return
        setStats(statsData)
        setEnquiries(enquiriesData)
        setBots(botsData)
        setErrorMsg(null)
        setLoading(false)
      })
      .catch((err: unknown) => {
        if (!active) return
        if (err instanceof ApiError && err.status === 401) {
          onNavigate('/login')
          return
        }
        setErrorMsg(
          err instanceof Error
            ? err.message
            : 'Unable to load dashboard telemetry.',
        )
        setLoading(false)
      })
    return () => {
      active = false
    }
  }, [botPage, enquiryPage, fetchDashboardData, onNavigate])

  const deliveryRateText = useMemo(() => {
    if (stats.total_enquiries === 0) return 'No enquiries yet'
    const pct = Math.round((stats.emails_sent / stats.total_enquiries) * 100)
    return `${pct}% delivery rate`
  }, [stats.emails_sent, stats.total_enquiries])

  const filteredEnquiries = useMemo(() => {
    const query = searchQuery.trim().toLowerCase()
    return enquiries.filter((item) => {
      const latestStatus = getLatestStatus(item)
      if (statusFilter !== 'all' && latestStatus !== statusFilter) {
        return false
      }
      if (!query) return true
      return (
        item.name.toLowerCase().includes(query) ||
        item.email.toLowerCase().includes(query) ||
        item.message.toLowerCase().includes(query)
      )
    })
  }, [enquiries, searchQuery, statusFilter])

  function toggleExpanded(id: string) {
    setExpandedIds((prev) => {
      const next = new Set(prev)
      if (next.has(id)) {
        next.delete(id)
      } else {
        next.add(id)
      }
      return next
    })
  }

  async function handleCopyId(id: string) {
    try {
      await navigator.clipboard.writeText(id)
      setCopiedId(id)
      window.setTimeout(() => {
        setCopiedId((current) => (current === id ? null : current))
      }, 1500)
    } catch {
      // Clipboard unavailable in restricted contexts
    }
  }

  async function handleSignOut() {
    try {
      await adminLogout()
      onNavigate('/login')
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : 'Unable to sign out right now.',
      )
    }
  }

  return (
    <div className="admin-shell">
      <header className="m3-topbar m3-topbar--tonal">
        <div className="m3-topbar-inner">
          <button
            type="button"
            className="m3-brand"
            onClick={() => setActiveTab('enquiries')}
          >
            <span className="stat-icon stat-icon--primary">
              <ShieldIcon size={22} />
            </span>
            <span>
              <span className="m3-brand-title">Northstar Admin</span>
              <span className="m3-brand-subtitle">Telemetry &amp; Audit</span>
            </span>
          </button>

          <div className="m3-topbar-actions">
            <span className="m3-live-pill">
              <span className="m3-ping-dot" aria-hidden="true" />
              <span>Live</span>
            </span>

            <button
              type="button"
              className="m3-btn m3-btn-tonal"
              disabled={refreshing}
              onClick={() => void handleRefresh()}
            >
              <RefreshIcon size={18} className={refreshing ? 'spin' : undefined} />
              <span>Refresh</span>
            </button>

            <button
              type="button"
              className="m3-btn m3-btn-outlined"
              onClick={() => void handleSignOut()}
            >
              <LogoutIcon size={18} />
              <span>Sign out</span>
            </button>
          </div>
        </div>
      </header>

      <main className="admin-main">
        {errorMsg && (
          <div className="m3-banner m3-banner--error" role="alert">
            <ErrorOutlineIcon size={18} />
            <span>{errorMsg}</span>
          </div>
        )}

        <section className="stats-grid" aria-label="Telemetry metrics">
          <article className="stat-card">
            <div className="stat-card-top">
              <span className="stat-label">Total Enquiries</span>
              <span className="stat-icon stat-icon--primary">
                <MailIcon size={22} />
              </span>
            </div>
            <div className="stat-value">{stats.total_enquiries}</div>
            <div className="stat-foot">
              <span>Recorded human enquiries</span>
            </div>
          </article>

          <article className="stat-card">
            <div className="stat-card-top">
              <span className="stat-label">Delivered Emails</span>
              <span className="stat-icon stat-icon--success">
                <MarkEmailReadIcon size={22} />
              </span>
            </div>
            <div className="stat-value">{stats.emails_sent}</div>
            <div className="stat-foot">
              <span>{deliveryRateText}</span>
            </div>
          </article>

          <article className="stat-card">
            <div className="stat-card-top">
              <span className="stat-label">Delivery Failures</span>
              <span className="stat-icon stat-icon--error">
                <ErrorOutlineIcon size={22} />
              </span>
            </div>
            <div className="stat-value">{stats.emails_failed}</div>
            <div className="stat-foot">
              <span>
                {stats.emails_failed > 0 ? 'Requires attention' : 'All healthy'}
              </span>
              {stats.emails_failed > 0 && (
                <button
                  type="button"
                  className="stat-action-link stat-action-link--error"
                  onClick={() => {
                    setActiveTab('enquiries')
                    setStatusFilter('email_failed')
                  }}
                >
                  Inspect failures
                </button>
              )}
            </div>
          </article>

          <article className="stat-card">
            <div className="stat-card-top">
              <span className="stat-label">Bots Blocked</span>
              <span className="stat-icon stat-icon--warning">
                <SmartToyIcon size={22} />
              </span>
            </div>
            <div className="stat-value">{stats.bots_blocked}</div>
            <div className="stat-foot">
              <span>Honeypot trap triggers</span>
              <button
                type="button"
                className="stat-action-link"
                onClick={() => setActiveTab('bots')}
              >
                View bot logs
              </button>
            </div>
          </article>
        </section>

        <section className="controls-bar" aria-label="View controls">
          <div className="segmented-tabs" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'enquiries'}
              className={`segmented-tab${activeTab === 'enquiries' ? ' is-active' : ''}`}
              onClick={() => setActiveTab('enquiries')}
            >
              <InboxIcon size={17} />
              <span>Enquiries ({stats.total_enquiries})</span>
            </button>

            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'bots'}
              className={`segmented-tab${activeTab === 'bots' ? ' is-active' : ''}`}
              onClick={() => setActiveTab('bots')}
            >
              <SecurityIcon size={17} />
              <span>Blocked Bots ({stats.bots_blocked})</span>
            </button>
          </div>

          {activeTab === 'enquiries' && (
            <div className="filter-controls">
              <div className="search-pill">
                <span className="search-pill-icon">
                  <SearchIcon size={18} />
                </span>
                <input
                  type="search"
                  className="search-pill-input"
                  placeholder="Search by name or email..."
                  aria-label="Search enquiries"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                />
              </div>

              <select
                className="filter-select"
                aria-label="Filter by status"
                value={statusFilter}
                onChange={(e) =>
                  setStatusFilter(e.target.value as StatusFilter)
                }
              >
                <option value="all">All statuses</option>
                <option value="email_sent">email_sent</option>
                <option value="email_failed">email_failed</option>
                <option value="cooldown_skipped">cooldown_skipped</option>
                <option value="received">received</option>
              </select>
            </div>
          )}
        </section>

        {activeTab === 'enquiries' ? (
          <section className="data-card" aria-label="Recent enquiries">
            <div className="data-card-header">
              <span className="data-card-title">Recent Enquiries</span>
              <span className="data-card-count">
                {filteredEnquiries.length} shown of {enquiries.length} on page
                {(searchQuery.trim() !== '' || statusFilter !== 'all') &&
                  stats.total_enquiries > enquiries.length &&
                  ' (filtering current page)'}
              </span>
            </div>

            {loading ? (
              <div className="empty-state">Loading enquiries...</div>
            ) : enquiries.length === 0 ? (
              <div className="empty-state">No enquiries recorded yet.</div>
            ) : filteredEnquiries.length === 0 ? (
              <div className="empty-state">
                <p>No enquiries match your current filters.</p>
                <button
                  type="button"
                  className="m3-btn m3-btn-tonal"
                  onClick={() => {
                    setSearchQuery('')
                    setStatusFilter('all')
                  }}
                >
                  Clear filters
                </button>
              </div>
            ) : (
              <div className="table-scroll">
                <table className="m3-table">
                  <thead>
                    <tr>
                      <th>Date (UTC)</th>
                      <th>Contact</th>
                      <th>Message</th>
                      <th>Status</th>
                      <th style={{ textAlign: 'right' }}>Details</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredEnquiries.map((item) => {
                      const { date, time } = formatUtcParts(item.received_at)
                      const latestStatus = getLatestStatus(item)
                      const isOpen = expandedIds.has(item.id)

                      return (
                        <Fragment key={item.id}>
                          <tr
                            className="m3-table-row"
                            onClick={() => toggleExpanded(item.id)}
                          >
                            <td className="utc-cell">
                              <span className="utc-date">{date}</span>
                              <span>{time}</span>
                            </td>
                            <td>
                              <div className="contact-cell">
                                <span className="contact-avatar">
                                  {getInitials(item.name)}
                                </span>
                                <div>
                                  <div className="contact-name">{item.name}</div>
                                  <div className="contact-email">
                                    {item.email}
                                  </div>
                                </div>
                              </div>
                            </td>
                            <td>
                              <p className="message-preview" title={item.message}>
                                {item.message}
                              </p>
                            </td>
                            <td>
                              <StatusBadge status={latestStatus} />
                            </td>
                            <td style={{ textAlign: 'right' }}>
                              <button
                                type="button"
                                className="m3-icon-btn"
                                aria-expanded={isOpen}
                                aria-label={
                                  isOpen
                                    ? 'Collapse audit logs'
                                    : 'Expand audit logs'
                                }
                                onClick={(e) => {
                                  e.stopPropagation()
                                  toggleExpanded(item.id)
                                }}
                              >
                                <ExpandMoreIcon
                                  size={20}
                                  className={`expand-chevron${isOpen ? ' is-open' : ''}`}
                                />
                              </button>
                            </td>
                          </tr>

                          {isOpen && (
                            <tr className="audit-drawer-row">
                              <td colSpan={5}>
                                <div className="audit-drawer">
                                  <div className="audit-drawer-top">
                                    <div className="audit-drawer-title">
                                      <AccountTreeIcon size={18} />
                                      <span>
                                        Audit Log &amp; Execution Pipeline
                                      </span>
                                      <span className="audit-id-chip">
                                        ID {item.id.slice(0, 8)}
                                      </span>
                                    </div>

                                    <button
                                      type="button"
                                      className="copy-id-btn"
                                      onClick={() => void handleCopyId(item.id)}
                                    >
                                      {copiedId === item.id ? (
                                        <>
                                          <CheckIcon size={15} />
                                          <span>Copied</span>
                                        </>
                                      ) : (
                                        <>
                                          <ContentCopyIcon size={15} />
                                          <span>Copy ID</span>
                                        </>
                                      )}
                                    </button>
                                  </div>

                                  <div className="audit-full-message">
                                    {item.message}
                                  </div>

                                  <div className="timeline-list">
                                    {item.logs.map((log, index) => {
                                      const logParts = formatUtcParts(
                                        log.created_at,
                                      )
                                      const isFailed =
                                        log.status === 'email_failed'
                                      return (
                                        <div
                                          key={`${item.id}-${index}-${log.status}`}
                                          className="timeline-step"
                                        >
                                          <span
                                            className={`timeline-node${isFailed ? ' timeline-node--error' : ''}`}
                                            aria-hidden="true"
                                          >
                                            {isFailed ? (
                                              <WarningIcon size={12} />
                                            ) : (
                                              <CheckIcon size={12} />
                                            )}
                                          </span>

                                          <div className="timeline-card">
                                            <div>
                                              <StatusBadge
                                                status={log.status}
                                              />
                                              {log.error_message && (
                                                <div className="timeline-error">
                                                  {log.error_message}
                                                </div>
                                              )}
                                            </div>
                                            <span className="utc-cell">
                                              {logParts.date} {logParts.time}
                                            </span>
                                          </div>
                                        </div>
                                      )
                                    })}
                                  </div>
                                </div>
                              </td>
                            </tr>
                          )}
                        </Fragment>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            )}

            {stats.total_enquiries > 0 && (
              <div className="data-card-footer">
                <span className="pagination-info">
                  Showing {enquiryPage * PAGE_SIZE + (enquiries.length > 0 ? 1 : 0)}
                  &ndash;{enquiryPage * PAGE_SIZE + enquiries.length} of{' '}
                  {stats.total_enquiries}
                </span>
                <div className="pagination-actions">
                  <button
                    type="button"
                    className="m3-btn m3-btn-outlined"
                    disabled={enquiryPage === 0 || refreshing}
                    onClick={() => setEnquiryPage((p) => Math.max(0, p - 1))}
                  >
                    Previous
                  </button>
                  <button
                    type="button"
                    className="m3-btn m3-btn-tonal"
                    disabled={
                      (enquiryPage + 1) * PAGE_SIZE >= stats.total_enquiries ||
                      enquiries.length < PAGE_SIZE ||
                      refreshing
                    }
                    onClick={() => setEnquiryPage((p) => p + 1)}
                  >
                    Next
                  </button>
                </div>
              </div>
            )}
          </section>
        ) : (
          <section className="data-card" aria-label="Blocked bot attempts">
            <div className="data-card-header">
              <span className="data-card-title">Blocked Bot Attempts</span>
              <span className="data-card-count">
                {bots.length} on page &middot; {stats.bots_blocked} total
              </span>
            </div>

            {loading ? (
              <div className="empty-state">Loading bot logs...</div>
            ) : bots.length === 0 ? (
              <div className="empty-state">
                No blocked bot attempts recorded yet.
              </div>
            ) : (
              <div className="table-scroll">
                <table className="m3-table">
                  <thead>
                    <tr>
                      <th>Date (UTC)</th>
                      <th>Status</th>
                      <th>Trigger</th>
                      <th>Details</th>
                    </tr>
                  </thead>
                  <tbody>
                    {bots.map((bot, idx) => {
                      const { date, time } = formatUtcParts(bot.created_at)
                      return (
                        <tr key={`${bot.created_at}-${idx}`}>
                          <td className="utc-cell">
                            <span className="utc-date">{date}</span>
                            <span>{time}</span>
                          </td>
                          <td>
                            <StatusBadge status={bot.status} />
                          </td>
                          <td>honeypot_trap</td>
                          <td style={{ color: 'var(--md-on-surface-variant)' }}>
                            Hidden website input was filled by automated
                            submission
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            )}

            {stats.bots_blocked > 0 && (
              <div className="data-card-footer">
                <span className="pagination-info">
                  Showing {botPage * PAGE_SIZE + (bots.length > 0 ? 1 : 0)}
                  &ndash;{botPage * PAGE_SIZE + bots.length} of{' '}
                  {stats.bots_blocked}
                </span>
                <div className="pagination-actions">
                  <button
                    type="button"
                    className="m3-btn m3-btn-outlined"
                    disabled={botPage === 0 || refreshing}
                    onClick={() => setBotPage((p) => Math.max(0, p - 1))}
                  >
                    Previous
                  </button>
                  <button
                    type="button"
                    className="m3-btn m3-btn-tonal"
                    disabled={
                      (botPage + 1) * PAGE_SIZE >= stats.bots_blocked ||
                      bots.length < PAGE_SIZE ||
                      refreshing
                    }
                    onClick={() => setBotPage((p) => p + 1)}
                  >
                    Next
                  </button>
                </div>
              </div>
            )}
          </section>
        )}
      </main>
    </div>
  )
}
