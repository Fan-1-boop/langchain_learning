import { Button } from '@/components/ui/Button'
import { BookOpen, Plus, Trash2, Search, Database, Globe, WifiOff } from 'lucide-react'

interface SidebarProps {
  onListSources: () => void
  onAddDocument: () => void
  onDeleteSource: () => void
  onWebSearch: () => void
  enableWebSearch: boolean
  onToggleWebSearch: (enabled: boolean) => void
}

export function Sidebar({
  onListSources,
  onAddDocument,
  onDeleteSource,
  onWebSearch,
  enableWebSearch,
  onToggleWebSearch,
}: SidebarProps) {
  return (
    <div className="w-64 bg-white border-r border-slate-200 p-4 flex flex-col gap-6">
      <div className="flex items-center gap-2 px-2">
        <div className="w-8 h-8 bg-slate-800 rounded-lg flex items-center justify-center">
          <span className="text-white font-bold text-sm">知</span>
        </div>
        <h1 className="text-lg font-bold text-slate-900">知源</h1>
      </div>

      <div className="flex flex-col gap-6">
        <div className="space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-700 px-2">
            <Database className="w-4 h-4" />
            <span>知识库管理</span>
          </div>
          <div className="space-y-2">
            <Button
              variant="outline"
              className="w-full justify-start gap-2"
              onClick={onListSources}
            >
              <BookOpen className="w-4 h-4" />
              <span>列出来源</span>
            </Button>
            <Button
              variant="outline"
              className="w-full justify-start gap-2"
              onClick={onAddDocument}
            >
              <Plus className="w-4 h-4" />
              <span>添加文档</span>
            </Button>
            <Button
              variant="outline"
              className="w-full justify-start gap-2"
              onClick={onDeleteSource}
            >
              <Trash2 className="w-4 h-4" />
              <span>删除来源</span>
            </Button>
          </div>
        </div>

        <div className="space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-700 px-2">
            <Search className="w-4 h-4" />
            <span>搜索工具</span>
          </div>

          <div className="px-2">
            <button
              onClick={() => onToggleWebSearch(!enableWebSearch)}
              className={`w-full flex items-center justify-between gap-3 px-3 py-2 rounded-lg border transition-colors ${
                enableWebSearch
                  ? 'border-green-300 bg-green-50 text-green-700'
                  : 'border-slate-200 bg-slate-50 text-slate-600'
              }`}
            >
              <div className="flex items-center gap-2">
                {enableWebSearch ? (
                  <Globe className="w-4 h-4" />
                ) : (
                  <WifiOff className="w-4 h-4" />
                )}
                <span className="text-sm font-medium">
                  {enableWebSearch ? '联网搜索: 开启' : '联网搜索: 关闭'}
                </span>
              </div>
              <div
                className={`w-10 h-6 rounded-full transition-colors relative ${
                  enableWebSearch ? 'bg-green-500' : 'bg-slate-300'
                }`}
              >
                <div
                  className={`absolute top-1 w-4 h-4 bg-white rounded-full transition-transform ${
                    enableWebSearch ? 'translate-x-5' : 'translate-x-1'
                  }`}
                />
              </div>
            </button>
          </div>

          <Button
            variant="outline"
            className="w-full justify-start gap-2"
            onClick={onWebSearch}
          >
            <Search className="w-4 h-4" />
            <span>手动联网搜索</span>
          </Button>
        </div>
      </div>

      <div className="mt-auto text-xs text-slate-500 px-2">
        <p>多源融合多模态知识问答系统</p>
      </div>
    </div>
  )
}
