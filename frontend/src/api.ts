import type {
  AdminLoginPayload,
  AdminStats,
  EnquiryDetails,
  EnquiryLog,
  EnquiryPayload,
  EnquiryResponse,
} from './types'

export class ApiError extends Error {
  status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    credentials: 'same-origin',
    cache: 'no-store',
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
  })

  let data: unknown
  try {
    data = await response.json()
  } catch {
    data = null
  }

  if (!response.ok) {
    const detail =
      data &&
      typeof data === 'object' &&
      'detail' in data &&
      typeof (data as { detail: unknown }).detail === 'string'
        ? (data as { detail: string }).detail
        : `Request failed with status ${response.status}`
    throw new ApiError(detail, response.status)
  }

  return data as T
}

export function submitEnquiry(payload: EnquiryPayload): Promise<EnquiryResponse> {
  return requestJson<EnquiryResponse>('/enquiries', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function adminLogin(
  payload: AdminLoginPayload,
): Promise<{ message: string }> {
  return requestJson<{ message: string }>('/api/admin/login', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function adminLogout(): Promise<{ message: string }> {
  return requestJson<{ message: string }>('/api/admin/logout', {
    method: 'POST',
  })
}

export function fetchAdminSession(): Promise<{ authenticated: boolean }> {
  return requestJson<{ authenticated: boolean }>('/api/admin/session')
}

export function fetchAdminStats(): Promise<AdminStats> {
  return requestJson<AdminStats>('/api/admin/stats')
}

export function fetchAdminEnquiries(
  skip = 0,
  limit = 50,
): Promise<EnquiryDetails[]> {
  return requestJson<EnquiryDetails[]>(
    `/api/admin/enquiries?skip=${skip}&limit=${limit}`,
  )
}

export function fetchAdminBots(skip = 0, limit = 50): Promise<EnquiryLog[]> {
  return requestJson<EnquiryLog[]>(
    `/api/admin/bots?skip=${skip}&limit=${limit}`,
  )
}
