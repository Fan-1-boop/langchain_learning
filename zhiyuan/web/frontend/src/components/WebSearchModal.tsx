import { Modal } from '@/components/ui/Modal'
import { Input } from '@/components/ui/Input'
import { Button } from '@/components/ui/Button'
import { Reference } from '@/types/api'
import { useState } from 'react'
import { Loader2, Search, ExternalLink } from 'lucide-react'

interface WebSearchModalProps {
  isOpen: boolean
  onClose: () => void
  onSearch: (query: string) => Promise<Reference[]>
  isLoading: boolean
}

export function WebSearchModal({
  isOpen,
  onClose,
  onSearch,
  isLoading,
}: WebSearchModalProps) {
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<Reference[]>([])
  const [hasSearched, setHasSearched] = useState(false)

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!query.trim()) return

    const searchResults = await onSearch(query.trim())
    setResults(searchResults)
    setHasSearched(true)
  }

  const handleClose = () => {
    setQuery('')
    setResults([])
    setHasSearched(false)
    onClose()
  }

  return (
    <Modal isOpen={isOpen} onClose={handleClose} title="联网搜索" size="lg">
      <div className="space-y-4">
        <form onSubmit={handleSearch} className="flex gap-3">
          <Input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="输入搜索关键词..."
            disabled={isLoading}
            className="flex-1"
          />
          <Button type="submit" disabled={isLoading || !query.trim()} className="gap-2">
            {isLoading ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Search className="w-4 h-4" />
            )}
            搜索
          </Button>
        </form>

        {hasSearched && !isLoading && (
          <div className="space-y-2">
            {results.length === 0 ? (
              <p className="text-slate-600 text-center py-8">没有找到相关结果</p>
            ) : (
              <div className="space-y-3 max-h-96 overflow-y-auto">
                {results.map((result, idx) => (
                  <div
                    key={idx}
                    className="p-4 bg-white border border-slate-200 rounded-lg"
                  >
                    {result.url ? (
                      <a
                        href={result.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="flex items-start gap-2 hover:bg-slate-50 -mx-4 -my-4 p-4 rounded-lg transition-colors"
                      >
                        <div className="flex-1">
                          <h3 className="font-medium text-blue-600 hover:underline flex items-center gap-2">
                            {result.title}
                            <ExternalLink className="w-3 h-3" />
                          </h3>
                          {result.snippet && (
                            <p className="text-sm text-slate-600 mt-1 line-clamp-2">
                              {result.snippet}
                            </p>
                          )}
                          {result.source && (
                            <p className="text-xs text-slate-500 mt-1">{result.source}</p>
                          )}
                        </div>
                      </a>
                    ) : (
                      <div>
                        <h3 className="font-medium text-slate-900">{result.title}</h3>
                        {result.snippet && (
                          <p className="text-sm text-slate-600 mt-1 line-clamp-2">{result.snippet}</p>
                        )}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        <div className="flex justify-end pt-4">
          <Button type="button" variant="outline" onClick={handleClose} disabled={isLoading}>
            关闭
          </Button>
        </div>
      </div>
    </Modal>
  )
}
