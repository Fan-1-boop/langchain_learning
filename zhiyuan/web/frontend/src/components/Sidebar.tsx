import { Button } from '@/components/ui/Button'
import { BookOpen, Plus, Trash2, Search, Database } from 'lucide-react'

interface SidebarProps {
  onListSources: () => void
  onAddDocument: () => void
  onDeleteSource: () => void
  onWebSearch: () => void
}

export function Sidebar({
  onListSources,
  onAddDocument,
  onDeleteSource,
  onWebSearch,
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
          <Button
            variant="outline"
            className="w-full justify-start gap-2"
            onClick={onWebSearch}
          >
            <Search className="w-4 h-4" />
            <span>联网搜索</span>
          </Button>
        </div>
      </div>

      <div className="mt-auto text-xs text-slate-500 px-2">
        <p>多源融合多模态知识问答系统</p>
      </div>
    </div>
  )
}
