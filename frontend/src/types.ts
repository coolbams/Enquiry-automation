export interface EnquiryPayload {
  name: string
  email: string
  message: string
  website: string
}

export interface EnquiryResponse {
  message: string
}

export interface EnquiryLog {
  status: string
  sent_confirmation_email: boolean
  is_human: boolean
  error_message: string | null
  created_at: string
}

export interface EnquiryDetails {
  id: string
  name: string
  email: string
  message: string
  received_at: string
  logs: EnquiryLog[]
}

export interface AdminStats {
  total_enquiries: number
  emails_sent: number
  emails_failed: number
  bots_blocked: number
}

export interface AdminLoginPayload {
  username: string
  password: string
}

export type AppRoute = '/' | '/login' | '/admin'
