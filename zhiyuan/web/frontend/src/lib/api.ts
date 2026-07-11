import type { AnswerResult, KBStatus, Reference, MessageResponse, SaveCandidate } from '@/types/api'

const API_BASE = '/api'

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${url}`, {
    headers: {
      'Content-Type': 'application/json',
      ...options?.headers,
    },
    ...options,
  })

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: response.statusText }))
    throw new Error(error.detail || response.statusText)
  }

  return response.json()
}

export const api = {
  chat: (question: string, enableWebSearch: boolean = true, searchMode: string = "normal"): Promise<AnswerResult> =>
    request('/chat', {
      method: 'POST',
      body: JSON.stringify({ question, enable_web_search: enableWebSearch, search_mode: searchMode }),
    }),

  getKBStatus: (): Promise<KBStatus> =>
    request('/kb/status'),

  listSources: (): Promise<string[]> =>
    request('/kb/sources'),

  addSource: (path: string, mode?: string): Promise<MessageResponse> =>
    request('/kb/add', {
      method: 'POST',
      body: JSON.stringify({ path, mode }),
    }),

  deleteSource: (source: string): Promise<MessageResponse> =>
    request(`/kb/source/${encodeURIComponent(source)}`, {
      method: 'DELETE',
    }),

  saveCandidate: (candidate: SaveCandidate): Promise<MessageResponse> =>
    request('/kb/save-candidate', {
      method: 'POST',
      body: JSON.stringify(candidate),
    }),

  webSearch: (query: string, maxResults?: number): Promise<Reference[]> =>
    request('/web/search', {
      method: 'POST',
      body: JSON.stringify({ query, max_results: maxResults || 6 }),
    }),

  healthCheck: (): Promise<{ status: string; service: string }> =>
    request('/health'),
}
