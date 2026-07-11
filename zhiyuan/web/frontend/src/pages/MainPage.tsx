import { useState, useCallback } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '@/lib/api'
import { generateId } from '@/lib/utils'
import { Sidebar } from '@/components/Sidebar'
import { ChatArea } from '@/components/ChatArea'
import { InputArea } from '@/components/InputArea'
import { AddDocumentModal } from '@/components/AddDocumentModal'
import { DeleteSourceModal } from '@/components/DeleteSourceModal'
import { ListSourcesModal } from '@/components/ListSourcesModal'
import { WebSearchModal } from '@/components/WebSearchModal'
import type { ChatMessage, SaveCandidate } from '@/types/api'

export function MainPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [showAddDocument, setShowAddDocument] = useState(false)
  const [showDeleteSource, setShowDeleteSource] = useState(false)
  const [showListSources, setShowListSources] = useState(false)
  const [showWebSearch, setShowWebSearch] = useState(false)
  const [enableWebSearch, setEnableWebSearch] = useState(true)
  const [searchMode, setSearchMode] = useState<'normal' | 'deep'>('normal')

  const queryClient = useQueryClient()

  const sourcesQuery = useQuery({
    queryKey: ['sources'],
    queryFn: api.listSources,
    enabled: false,
  })

  const kbStatusQuery = useQuery({
    queryKey: ['kbStatus'],
    queryFn: api.getKBStatus,
    enabled: false,
  })

  const chatMutation = useMutation({
    mutationFn: (question: string) => api.chat(question, enableWebSearch, searchMode),
    onSuccess: (result, question) => {
      const userMessage: ChatMessage = {
        id: generateId(),
        type: 'user',
        content: question,
        timestamp: new Date(),
      }

      const assistantMessage: ChatMessage = {
        id: generateId(),
        type: 'assistant',
        content: result.answer,
        timestamp: new Date(),
        answerResult: result,
      }

      setMessages((prev) => [...prev, userMessage, assistantMessage])
    },
  })

  const addSourceMutation = useMutation({
    mutationFn: ({ path, mode }: { path: string; mode?: string }) =>
      api.addSource(path, mode),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['sources'] })
      queryClient.invalidateQueries({ queryKey: ['kbStatus'] })
    },
  })

  const deleteSourceMutation = useMutation({
    mutationFn: api.deleteSource,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['sources'] })
      queryClient.invalidateQueries({ queryKey: ['kbStatus'] })
    },
  })

  const saveCandidateMutation = useMutation({
    mutationFn: api.saveCandidate,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['sources'] })
      queryClient.invalidateQueries({ queryKey: ['kbStatus'] })
    },
  })

  const webSearchMutation = useMutation({
    mutationFn: api.webSearch,
  })

  const handleSend = useCallback((text: string) => {
    chatMutation.mutate(text)
  }, [chatMutation])

  const handleListSources = useCallback(async () => {
    setShowListSources(true)
    await kbStatusQuery.refetch()
  }, [kbStatusQuery])

  const handleAddDocument = useCallback(
    async (path: string, mode?: string) => {
      await addSourceMutation.mutateAsync({ path, mode })
    },
    [addSourceMutation]
  )

  const handleDeleteSource = useCallback(
    async (source: string) => {
      await deleteSourceMutation.mutateAsync(source)
    },
    [deleteSourceMutation]
  )

  const handleSaveCandidate = useCallback(
    async (candidate: SaveCandidate) => {
      await saveCandidateMutation.mutateAsync(candidate)
    },
    [saveCandidateMutation]
  )

  const handleWebSearch = useCallback(
    async (query: string) => {
      return await webSearchMutation.mutateAsync(query)
    },
    [webSearchMutation]
  )

  return (
    <div className="flex h-screen bg-slate-50">
      <Sidebar
        onListSources={handleListSources}
        onAddDocument={() => setShowAddDocument(true)}
        onDeleteSource={() => {
          sourcesQuery.refetch()
          setShowDeleteSource(true)
        }}
        onWebSearch={() => setShowWebSearch(true)}
        enableWebSearch={enableWebSearch}
        onToggleWebSearch={setEnableWebSearch}
      />

      <div className="flex-1 flex flex-col">
        <div className="flex-1 flex flex-col overflow-hidden">
          <ChatArea
            messages={messages}
            isLoading={chatMutation.isPending}
            onSaveCandidate={handleSaveCandidate}
          />
          <InputArea
            onSend={handleSend}
            isLoading={chatMutation.isPending}
            searchMode={searchMode}
            onSearchModeChange={setSearchMode}
          />
        </div>
      </div>

      <AddDocumentModal
        isOpen={showAddDocument}
        onClose={() => setShowAddDocument(false)}
        onAdd={handleAddDocument}
        isLoading={addSourceMutation.isPending}
      />

      <DeleteSourceModal
        isOpen={showDeleteSource}
        onClose={() => setShowDeleteSource(false)}
        onDelete={handleDeleteSource}
        isLoading={deleteSourceMutation.isPending}
        sources={sourcesQuery.data || []}
      />

      <ListSourcesModal
        isOpen={showListSources}
        onClose={() => setShowListSources(false)}
        kbStatus={kbStatusQuery.data || null}
        isLoading={kbStatusQuery.isLoading}
      />

      <WebSearchModal
        isOpen={showWebSearch}
        onClose={() => setShowWebSearch(false)}
        onSearch={handleWebSearch}
        isLoading={webSearchMutation.isPending}
      />
    </div>
  )
}
