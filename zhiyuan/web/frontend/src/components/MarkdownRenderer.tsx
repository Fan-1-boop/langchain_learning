import React from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import rehypeSanitize from 'rehype-sanitize';

interface MarkdownRendererProps {
  content: string;
  className?: string;
}

export const MarkdownRenderer: React.FC<MarkdownRendererProps> = ({ content, className }) => {
  return (
    <div className={`prose prose-slate max-w-none dark:prose-invert ${className || ''}`}>
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        rehypePlugins={[rehypeSanitize]}
        components={{
          h1: ({ ...props }) => <h1 className="text-2xl font-bold mb-4 text-slate-800" {...props} />,
          h2: ({ ...props }) => <h2 className="text-xl font-bold mb-3 mt-4 text-slate-800" {...props} />,
          h3: ({ ...props }) => <h3 className="text-lg font-semibold mb-2 mt-3 text-slate-700" {...props} />,
          h4: ({ ...props }) => <h4 className="text-base font-semibold mb-1 mt-2 text-slate-600" {...props} />,
          p: ({ ...props }) => <p className="mb-3 text-slate-700 leading-relaxed" {...props} />,
          ul: ({ ...props }) => <ul className="list-disc list-outside mb-3 ml-6 text-slate-700" {...props} />,
          ol: ({ ...props }) => <ol className="list-decimal list-outside mb-3 ml-6 text-slate-700" {...props} />,
          li: ({ ...props }) => <li className="mb-1" {...props} />,
          a: ({ href, children, ...props }) => (
            <a
              href={href}
              target="_blank"
              rel="noopener noreferrer nofollow"
              className="text-blue-600 hover:text-blue-800 hover:underline"
              {...props}
            >
              {children}
            </a>
          ),
          blockquote: ({ ...props }) => (
            <blockquote
              className="border-l-4 border-slate-300 pl-4 py-1 my-4 bg-slate-50 text-slate-600 italic"
              {...props}
            />
          ),
          code: ({ className, children, ...props }) => {
            const match = /language-(\w+)/.exec(className || '');
            const isInline = !className;
            if (isInline) {
              return (
                <code
                  className="bg-slate-100 text-slate-800 px-1.5 py-0.5 rounded text-sm font-mono"
                  {...props}
                >
                  {children}
                </code>
              );
            }
            return (
              <div className="relative group my-4">
                <div className="flex justify-between items-center bg-slate-800 text-slate-200 px-4 py-2 text-xs rounded-t-md">
                  <span>{match ? match[1] : 'code'}</span>
                  <button
                    onClick={() => {
                      const codeText = Array.isArray(children)
                        ? children.map(c => (typeof c === 'string' ? c : '')).join('')
                        : String(children || '');
                      navigator.clipboard.writeText(codeText);
                    }}
                    className="opacity-0 group-hover:opacity-100 transition-opacity hover:text-white"
                    title="复制代码"
                  >
                    复制
                  </button>
                </div>
                <pre className="bg-slate-900 p-4 rounded-b-md overflow-x-auto">
                  <code className={`text-slate-100 text-sm font-mono ${className || ''}`} {...props}>
                    {children}
                  </code>
                </pre>
              </div>
            );
          },
          table: ({ ...props }) => (
            <div className="overflow-x-auto my-4">
              <table className="min-w-full border-collapse border border-slate-300" {...props} />
            </div>
          ),
          thead: ({ ...props }) => <thead className="bg-slate-100" {...props} />,
          tbody: ({ ...props }) => <tbody className="divide-y divide-slate-200" {...props} />,
          tr: ({ ...props }) => <tr className="hover:bg-slate-50" {...props} />,
          th: ({ ...props }) => (
            <th className="px-4 py-2 text-left text-sm font-semibold text-slate-700 border border-slate-300" {...props} />
          ),
          td: ({ ...props }) => (
            <td className="px-4 py-2 text-sm text-slate-600 border border-slate-300" {...props} />
          ),
          strong: ({ ...props }) => <strong className="font-semibold text-slate-800" {...props} />,
          em: ({ ...props }) => <em className="italic" {...props} />,
          hr: ({ ...props }) => <hr className="my-6 border-slate-200" {...props} />,
          img: ({ src, alt, ...props }) => (
            <img
              src={src}
              alt={alt}
              className="max-w-full h-auto rounded-lg my-4"
              loading="lazy"
              {...props}
            />
          ),
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
};
