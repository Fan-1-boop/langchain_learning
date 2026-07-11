import { ChatMessage } from '@/types/api';
import { Button } from '@/components/ui/Button';
import { Save, BookOpen, Globe } from 'lucide-react';
import { MarkdownRenderer } from './MarkdownRenderer';

interface MessageBubbleProps {
  message: ChatMessage;
  onSaveCandidate?: (candidate: NonNullable<ChatMessage['answerResult']>['save_candidate']) => void;
}

export function MessageBubble({ message, onSaveCandidate }: MessageBubbleProps) {
  const isUser = message.type === 'user';
  const result = message.answerResult;

  const getSourceIcon = () => {
    if (!result) return null;
    if (result.answer_source === 'web_search') return <Globe className="w-4 h-4" />;
    if (result.answer_source === 'knowledge_base') return <BookOpen className="w-4 h-4" />;
    return null;
  };

  const getSourceLabel = () => {
    if (!result) return '';
    if (result.answer_source === 'web_search') return '联网搜索';
    if (result.answer_source === 'knowledge_base') return '知识库';
    if (result.answer_source === 'direct_reply') return '直接回复';
    if (result.answer_source === 'hybrid') return '混合搜索';
    return result.answer_source;
  };

  const isMarkdownContent = () => {
    if (!result) return false;
    const content = message.content;
    return /^##\s|^###\s|`{3}|\[.+\]\(.+\)|\*\*[^*]+\*\*/m.test(content);
  };

  return (
    <div className={`flex ${isUser ? 'justify-end' : 'justify-start'}`}>
      <div className={`max-w-[80%] ${isUser ? '' : 'w-full'}`}>
        <div className="flex items-start gap-3">
          {!isUser && (
            <div className="w-8 h-8 bg-slate-800 rounded-lg flex items-center justify-center flex-shrink-0">
              <span className="text-white font-bold text-sm">知</span>
            </div>
          )}
          <div className="flex-1">
            <div
              className={`px-4 py-3 rounded-2xl ${
                isUser
                  ? 'bg-slate-800 text-white rounded-tr-md'
                  : 'bg-white text-slate-900 rounded-tl-md border border-slate-200'
              }`}
            >
              {!isUser && result && (
                <div className="flex items-center gap-2 mb-2 text-xs text-slate-500">
                  {getSourceIcon()}
                  <span>{getSourceLabel()}</span>
                </div>
              )}
              {isUser ? (
                <p className="whitespace-pre-wrap">{message.content}</p>
              ) : isMarkdownContent() ? (
                <MarkdownRenderer content={message.content} />
              ) : (
                <p className="whitespace-pre-wrap">{message.content}</p>
              )}
            </div>

            {!isUser && result && result.references.length > 0 && !/##\s*参考来源/.test(message.content) && (
              <div className="mt-3 pl-11">
                <div className="bg-slate-100 rounded-lg p-3">
                  <p className="text-xs font-semibold text-slate-700 mb-2">参考来源：</p>
                  <div className="space-y-2">
                    {result.references.map((ref, idx) => (
                      <div key={idx} className="text-sm">
                        {ref.url ? (
                          <a
                            href={ref.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-blue-600 hover:underline"
                          >
                            {ref.title || ref.url}
                          </a>
                        ) : (
                          <span className="text-slate-700">
                            {ref.source || '未知来源'}
                            {ref.page && <span className="text-slate-500 ml-1">第 {ref.page} 页</span>}
                          </span>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}

            {!isUser && result && result.save_candidate && onSaveCandidate && (
              <div className="mt-3 pl-11">
                <Button
                  variant="outline"
                  size="sm"
                  className="gap-2"
                  onClick={() => onSaveCandidate(result.save_candidate!)}
                >
                  <Save className="w-4 h-4" />
                  保存到知识库
                </Button>
              </div>
            )}
          </div>
          {isUser && (
            <div className="w-8 h-8 bg-blue-500 rounded-lg flex items-center justify-center flex-shrink-0">
              <span className="text-white font-bold text-sm">你</span>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
