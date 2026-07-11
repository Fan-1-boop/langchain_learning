import { Button } from '@/components/ui/Button'
import { Textarea } from '@/components/ui/Textarea'
import { Send, Zap, Brain } from 'lucide-react'
import { useState } from 'react'

interface InputAreaProps {
  onSend: (text: string) => void
  isLoading: boolean
  searchMode: 'normal' | 'deep'
  onSearchModeChange: (mode: 'normal' | 'deep') => void
}

export function InputArea({ onSend, isLoading, searchMode, onSearchModeChange }: InputAreaProps) {
  const [input, setInput] = useState('')

  const handleSubmit = (e?: React.FormEvent) => {
    e?.preventDefault()
    if (input.trim() && !isLoading) {
      onSend(input.trim())
      setInput('')
    }
  }

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSubmit()
    }
  }

  const toggleSearchMode = () => {
    onSearchModeChange(searchMode === 'normal' ? 'deep' : 'normal')
  }

  return (
    <div className="border-t border-slate-200 bg-white p-4">
      <form onSubmit={handleSubmit} className="max-w-3xl mx-auto">
        <div className="flex items-end gap-3">
          <div className="flex-1">
            <Textarea
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="输入问题..."
              disabled={isLoading}
              className="min-h-[50px] max-h-[200px]"
              rows={1}
            />
          </div>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={toggleSearchMode}
            disabled={isLoading}
            className="flex items-center gap-1.5 h-12"
            title={searchMode === 'normal' ? '切换到深度搜索' : '切换到普通搜索'}
          >
            {searchMode === 'normal' ? (
              <Zap className="w-4 h-4" />
            ) : (
              <Brain className="w-4 h-4" />
            )}
            <span className="hidden sm:inline text-xs">
              {searchMode === 'normal' ? '普通' : '深度'}
            </span>
          </Button>
          <Button
            type="submit"
            disabled={isLoading || !input.trim()}
            className="gap-2 h-12"
          >
            <Send className="w-4 h-4" />
            <span className="hidden sm:inline">发送</span>
          </Button>
        </div>
      </form>
    </div>
  )
}
