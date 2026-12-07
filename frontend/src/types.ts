/**
 * API domain types. These mirror the Pydantic schemas exposed by the
 * FastAPI backend at /api/v1.
 */

export type Role = 'user' | 'admin'

export interface User {
  id: string
  email: string
  full_name: string
  role: Role | string
  is_active: boolean
  created_at: string
}

export interface TokenPair {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
}

export interface AuthResponse {
  user: User
  tokens: TokenPair
}

export interface Pagination {
  page: number
  page_size: number
  total: number
  total_pages: number
}

export interface ApiEnvelope<T> {
  success: boolean
  message: string
  data: T | null
  error: { code: string; details: unknown } | null
  request_id: string | null
  pagination?: Pagination | null
}

export interface Conversation {
  id: string
  title: string
  agent_id: string | null
  knowledge_base_id: string | null
  model: string | null
  is_archived: boolean
  created_at: string
  updated_at: string
}

export interface Citation {
  document_id: string
  document_name: string
  chunk_index: number
  score: number
  snippet: string
}

export type MessageRole = 'user' | 'assistant' | 'system' | 'tool'
export type MessageStatus = 'streaming' | 'completed' | 'stopped' | 'error' | string

export interface Message {
  id: string
  conversation_id: string
  role: MessageRole
  content: string
  status: MessageStatus
  citations: Citation[] | null
  prompt_tokens: number
  completion_tokens: number
  latency_ms: number
  created_at: string
}

export interface TokenUsage {
  provider: string
  model: string
  prompt_tokens: number
  completion_tokens: number
  total_tokens: number
  latency_ms: number
}

export interface ChatResponse {
  conversation: Conversation
  user_message: Message
  assistant_message: Message
  citations: Citation[]
  usage: TokenUsage
}

export interface StreamMeta {
  conversation_id: string
  user_message_id: string
  message_id: string
}

export interface StreamDone {
  message_id: string
  conversation_id: string
  status: 'completed' | 'stopped' | 'error' | string
  citations: Citation[]
  usage: TokenUsage
}

export interface Agent {
  id: string
  name: string
  description: string
  system_prompt: string
  model: string | null
  tools: string[]
  is_public: boolean
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface Tool {
  name: string
  description: string
  parameters: Record<string, unknown>
  is_builtin: boolean
  is_enabled: boolean
}

export interface AgentStep {
  step: number
  type: string
  tool?: string | null
  arguments?: Record<string, unknown> | null
  result?: string | null
  content?: string | null
}

export interface AgentRunResult {
  output: string
  steps: AgentStep[]
  model: string
  usage: Record<string, number>
  duration_ms: number
}

export interface AgentExecution {
  id: string
  agent_id: string | null
  conversation_id: string | null
  status: string
  input: string
  output: string | null
  steps: Record<string, unknown>[]
  error: string | null
  prompt_tokens: number
  completion_tokens: number
  duration_ms: number
  created_at: string
}

export interface KnowledgeBase {
  id: string
  name: string
  description: string
  created_at: string
  updated_at: string
}

export type DocumentStatus = 'pending' | 'processing' | 'ready' | 'failed'

export interface DocumentItem {
  id: string
  knowledge_base_id: string
  original_filename: string
  content_type: string
  extension: string
  size_bytes: number
  status: DocumentStatus | string
  error: string | null
  chunk_count: number
  indexed_at: string | null
  created_at: string
  updated_at: string
}

export interface DocumentUploadResult {
  document: DocumentItem
  processing: string
}

export interface Memory {
  id: string
  key: string | null
  content: string
  importance: number
  created_at: string
  updated_at: string
}

export interface UsageByModel {
  model: string
  requests: number
  total_tokens: number
}

export interface UsageSummary {
  requests: number
  prompt_tokens: number
  completion_tokens: number
  total_tokens: number
  avg_latency_ms: number
  by_model: UsageByModel[]
}

export interface AuditLog {
  id: string
  user_id: string | null
  action: string
  resource_type: string | null
  resource_id: string | null
  ip_address: string | null
  created_at: string
}

export type RequestStatus = 'idle' | 'loading' | 'succeeded' | 'failed'
