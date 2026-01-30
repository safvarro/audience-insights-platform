import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { cn } from "@/lib/utils";

interface MarkdownContentProps {
  content: string;
  className?: string;
}

export function MarkdownContent({ content, className }: MarkdownContentProps) {
  return (
    <div
      className={cn(
        "prose prose-sm prose-neutral max-w-none",
        "prose-p:my-1 prose-p:leading-relaxed",
        "prose-headings:my-2 prose-headings:font-semibold",
        "prose-ul:my-1 prose-ol:my-1 prose-li:my-0.5",
        "prose-pre:my-2 prose-pre:rounded-md prose-pre:bg-zinc-900 prose-pre:text-zinc-100",
        "prose-code:rounded prose-code:bg-zinc-100 prose-code:px-1 prose-code:py-0.5 prose-code:text-xs prose-code:before:content-none prose-code:after:content-none",
        "prose-blockquote:my-2 prose-blockquote:border-l-zinc-300",
        "prose-table:my-2 prose-th:px-2 prose-td:px-2",
        "prose-hr:my-3",
        "prose-a:text-blue-600 prose-a:underline",
        "[&>*:first-child]:mt-0 [&>*:last-child]:mb-0",
        className,
      )}
    >
      <ReactMarkdown remarkPlugins={[remarkGfm]}>
        {content}
      </ReactMarkdown>
    </div>
  );
}
