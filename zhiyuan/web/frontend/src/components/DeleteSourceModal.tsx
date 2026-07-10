import { Modal } from '@/components/ui/Modal'
import { Button } from '@/components/ui/Button'
import { useState, useEffect } from 'react'
import { Loader2, Trash2 } from 'lucide-react'

interface DeleteSourceModalProps {
  isOpen: boolean
  onClose: () => void
  onDelete: (source: string) => Promise<void>
  isLoading: boolean
  sources: string[]
}

export function DeleteSourceModal({
  isOpen,
  onClose,
  onDelete,
  isLoading,
  sources,
}: DeleteSourceModalProps) {
  const [selectedSource, setSelectedSource] = useState<string>('')

  useEffect(() => {
    if (!isOpen) {
      setSelectedSource('')
    }
  }, [isOpen])

  const handleDelete = async () => {
    if (!selectedSource) return
    await onDelete(selectedSource)
    setSelectedSource('')
    onClose()
  }

  return (
    <Modal isOpen={isOpen} onClose={onClose} title="删除知识库来源">
      <div className="space-y-4">
        {sources.length === 0 ? (
          <p className="text-slate-600 text-center py-4">知识库中没有来源</p>
        ) : (
          <>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">
                选择要删除的来源
              </label>
              <select
                value={selectedSource}
                onChange={(e) => setSelectedSource(e.target.value)}
                disabled={isLoading}
                className="w-full px-4 py-2 border border-slate-300 rounded-lg bg-white text-slate-900"
              >
                <option value="">请选择...</option>
                {sources.map((source) => (
                  <option key={source} value={source}>
                    {source}
                  </option>
                ))}
              </select>
            </div>

            <div className="bg-red-50 border border-red-200 rounded-lg p-4">
              <p className="text-sm text-red-700">
                ⚠️ 此操作将从知识库中删除该来源的所有内容，且不可恢复。
              </p>
            </div>
          </>
        )}

        <div className="flex justify-end gap-3 pt-4">
          <Button type="button" variant="outline" onClick={onClose} disabled={isLoading}>
            取消
          </Button>
          {sources.length > 0 && (
            <Button
              type="button"
              variant="danger"
              disabled={isLoading || !selectedSource}
              onClick={handleDelete}
              className="gap-2"
            >
              {isLoading && <Loader2 className="w-4 h-4 animate-spin" />}
              <Trash2 className="w-4 h-4" />
              删除
            </Button>
          )}
        </div>
      </div>
    </Modal>
  )
}
