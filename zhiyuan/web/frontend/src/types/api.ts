export interface Reference {
  title: string
  url: string
  snippet: string
  source?: string
  page?: string
}

export interface SaveCandidate {
  content: string
  metadata: Record<string, any>
  source_id: string
}

export interface AnswerResult {
  answer: string
  answer_source: string
  references: Reference[]
  save_candidate?: SaveCandidate
}

export interface KBStatus {
  collection_name: string
  doc_count: number
  sources: string[]
  source_pages: Record<string, string[]>
}

export interface MessageResponse {
  message: string
  status: string
}

export interface ChatMessage {
  id: string
  type: 'user' | 'assistant'
  content: string
  timestamp: Date
  answerResult?: AnswerResult
}
