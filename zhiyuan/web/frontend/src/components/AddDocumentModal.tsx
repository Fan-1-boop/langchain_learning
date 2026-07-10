import { Modal } from '@/components/ui/Modal'
import { Input } from '@/components/ui/Input'
import { Button } from '@/components/ui/Button'
import { useState } from 'react'
import { Loader2 } from 'lucide-react'

interface AddDocumentModalProps {
  isOpen: boolean
  onClose: () => void
  onAdd: (path: string, mode?: string) => Promise<void>
  isLoading: boolean
}

export function AddDocumentModal({
  isOpen,
  onClose,
  onAdd,
  isLoading,
}: AddDocumentModalProps) {
  const [path, setPath] = useState('')
  const [mode, setMode] = useState<string>('')

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!path.trim()) return

    await onAdd(path.trim(), mode || undefined)
    setPath('')
    setMode('')
    onClose()
  }

  return (
    <Modal isOpen={isOpen} onClose={onClose} title="添加文档到知识库">
      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">
            文件路径或 URL
          </label>
          <Input
            value={path}
            onChange={(e) => setPath(e.target.value)}
            placeholder="例如: /path/to/file.pdf 或 https://example.com"
            disabled={isLoading}
          />
          <p className="text-xs text-slate-500 mt-1">
            支持 PDF、PPTX、MD、TXT 文件，或在线 URL
          </p>
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">
            切分模式（可选）
          </label>
          <select
            value={mode}
            onChange={(e) => setMode(e.target.value)}
            disabled={isLoading}
            className="w-full px-4 py-2 border border-slate-300 rounded-lg bg-white text-slate-900"
          >
            <option value="">自动</option>
            <option value="fast">快速（大块）</option>
            <option value="balanced">平衡（默认）</option>
            <option value="fine">精细（小块）</option>
          </select>
        </div>

        <div className="flex justify-end gap-3 pt-4">
          <Button type="button" variant="outline" onClick={onClose} disabled={isLoading}>
            取消
          </Button>
          <Button type="submit" disabled={isLoading || !path.trim()} className="gap-2">
            {isLoading && <Loader2 className="w-4 h-4 animate-spin" />}
            添加
          </Button>
        </div>
      </form>
    </Modal>
  )
}
