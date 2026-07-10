import { ChatMessage } from '@/types/api'
import { MessageBubble } from './MessageBubble'

interface ChatAreaProps {
  messages: ChatMessage[]
  isLoading: boolean
  onSaveCandidate?: (candidate: NonNullable<ChatMessage['answerResult']>['save_candidate']) => void
}

export function ChatArea({ messages, isLoading, onSaveCandidate }: ChatAreaProps) {
  return (
    <div className="flex-1 overflow-y-auto p-6 scrollbar-thin bg-slate-50">
      <div className="max-w-3xl mx-auto space-y-6">
        {messages.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full min-h-[400px] text-center">
            <div className="w-16 h-16 bg-slate-200 rounded-2xl flex items-center justify-center mb-4">
              <span className="text-2xl">🤖</span>
            </div>
            <h2 className="text-xl font-semibold text-slate-800 mb-2">欢迎使用知源</h2>
            <p className="text-slate-600 max-w-md">
              你可以向我提问，我会从知识库中搜索答案。如果知识库中没有相关内容，我会联网搜索帮你解答。
            </p>
          </div>
        ) : (
          messages.map((message) => (
            <MessageBubble
              key={message.id}
              message={message}
              onSaveCandidate={onSaveCandidate}
            />
          ))
        )}
        {isLoading && (
          <div className="flex justify-center py-4">
            <div className="flex items-center gap-2 text-slate-500">
              <div className="w-2 h-2 bg-slate-400 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
              <div className="w-2 h-2 bg-slate-400 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
              <div className="w-2 h-2 bg-slate-400 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
              <span>正在思考中...</span>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
