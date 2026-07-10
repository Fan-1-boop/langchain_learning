import { Button } from '@/components/ui/Button'
import { Textarea } from '@/components/ui/Textarea'
import { Send } from 'lucide-react'
import { useState } from 'react'

interface InputAreaProps {
  onSend: (text: string) => void
  isLoading: boolean
}

export function InputArea({ onSend, isLoading }: InputAreaProps) {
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

  return (
    <div className="border-t border-slate-200 bg-white p-4">
      <form onSubmit={handleSubmit} className="max-w-3xl mx-auto">
        <div className="flex gap-3">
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
            type="submit"
            disabled={isLoading || !input.trim()}
            className="gap-2"
          >
            <Send className="w-4 h-4" />
            <span className="hidden sm:inline">发送</span>
          </Button>
        </div>
      </form>
    </div>
  )
}
