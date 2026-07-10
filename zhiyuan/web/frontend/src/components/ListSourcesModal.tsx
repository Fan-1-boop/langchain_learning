import { Modal } from '@/components/ui/Modal'
import { KBStatus } from '@/types/api'
import { Button } from '@/components/ui/Button'
import { Loader2, BookOpen, FileText } from 'lucide-react'

interface ListSourcesModalProps {
  isOpen: boolean
  onClose: () => void
  kbStatus: KBStatus | null
  isLoading: boolean
}

export function ListSourcesModal({
  isOpen,
  onClose,
  kbStatus,
  isLoading,
}: ListSourcesModalProps) {
  return (
    <Modal isOpen={isOpen} onClose={onClose} title="知识库来源列表" size="lg">
      <div className="space-y-4">
        {isLoading ? (
          <div className="flex items-center justify-center py-8">
            <Loader2 className="w-6 h-6 animate-spin text-slate-500" />
          </div>
        ) : !kbStatus ? (
          <p className="text-slate-600 text-center py-8">无法加载知识库状态</p>
        ) : (
          <>
            <div className="bg-slate-50 rounded-lg p-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <BookOpen className="w-5 h-5 text-slate-500" />
                  <span className="text-sm font-medium text-slate-700">集合名: {kbStatus.collection_name}</span>
                </div>
                <div className="text-sm font-medium text-slate-700">
                  文档片段: {kbStatus.doc_count} 个
                </div>
              </div>
            </div>

            {kbStatus.sources.length === 0 ? (
              <p className="text-slate-600 text-center py-8">知识库当前为空</p>
            ) : (
              <div className="space-y-2 max-h-96 overflow-y-auto">
                {kbStatus.sources.map((source) => (
                  <div
                    key={source}
                    className="flex items-start justify-between p-3 bg-white border border-slate-200 rounded-lg"
                  >
                    <div className="flex items-start gap-3">
                      <FileText className="w-5 h-5 text-slate-400 mt-0.5" />
                      <div>
                        <p className="font-medium text-slate-900 text-sm">{source}</p>
                        <p className="text-xs text-slate-500">
                          {kbStatus.source_pages[source]?.length || 0} 页
                        </p>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </>
        )}

        <div className="flex justify-end pt-4">
          <Button type="button" variant="outline" onClick={onClose} disabled={isLoading}>
            关闭
          </Button>
        </div>
      </div>
    </Modal>
  )
}
