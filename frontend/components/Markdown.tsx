import ReactMarkdown from "react-markdown";

// Single line breaks matter in our replies (crisis numbers, bilingual lines), so keep them.
const keepLineBreaks = (text: string) => text.replace(/([^\n])\n(?!\n)/g, "$1  \n");

/** Renders the assistant's Markdown safely (react-markdown never injects raw HTML). */
export function Markdown({ children }: { children: string }) {
  return (
    <div className="prose-mama">
      <ReactMarkdown>{keepLineBreaks(children)}</ReactMarkdown>
    </div>
  );
}
