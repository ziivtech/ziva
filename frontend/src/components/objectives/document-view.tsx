import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";

/**
 * An agent's document, shown as formatted text. Any HTML inside it is shown as text, never
 * run, because documents may quote web pages.
 */
export function DocumentView({ content }: { content: string }) {
  return (
    <div className="document max-w-none overflow-x-auto text-sm leading-relaxed text-text/90">
      <Markdown remarkPlugins={[remarkGfm]} skipHtml>
        {content}
      </Markdown>
    </div>
  );
}
