import { Children, isValidElement, cloneElement, type ReactNode } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

// Renders markdown and turns [S1] citations into clickable chips that highlight the matching source card.
function withCitations(node: ReactNode, onCite?: (id: string) => void): ReactNode {
  return Children.map(node, (child) => {
    if (typeof child === "string") {
      const parts = child.split(/(\[S\d+\])/g);
      if (parts.length === 1) return child;
      return parts.map((p, i) => {
        const m = p.match(/^\[(S\d+)\]$/);
        return m ? (
          <button key={i} className="cite" onClick={() => onCite?.(m[1])} title={`Source ${m[1]}`}>
            {m[1].slice(1)}
          </button>
        ) : (
          p
        );
      });
    }
    if (isValidElement(child) && (child.props as any).children && typeof child.type === "string" && child.type !== "code") {
      return cloneElement(child as any, {}, withCitations((child.props as any).children, onCite));
    }
    return child;
  });
}

/** `[[Page]]` / `[[Page|label]]` → links handled by onWikiLink (wiki pages). */
const WIKI_LINK = /\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|([^\]]+))?\]\]/g;

export function Markdown({ text, onCite, streaming, onWikiLink }: {
  text: string; onCite?: (id: string) => void; streaming?: boolean; onWikiLink?: (title: string) => void;
}) {
  if (onWikiLink) text = text.replace(WIKI_LINK, (_m, t: string, label?: string) => `[${label || t}](#wiki:${encodeURIComponent(t.trim())})`);
  const wrap = (Tag: any) => ({ children, node: _n, ...props }: any) => <Tag {...props}>{withCitations(children, onCite)}</Tag>;
  return (
    <div className="md">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          p: wrap("p"), li: wrap("li"), td: wrap("td"), h1: wrap("h1"), h2: wrap("h2"), h3: wrap("h3"), strong: wrap("strong"), em: wrap("em"),
          a: ({ children, node: _n, href, ...props }: any) =>
            onWikiLink && href?.startsWith("#wiki:") ? (
              <a href={href} className="wikilink" onClick={(e) => { e.preventDefault(); onWikiLink(decodeURIComponent(href.slice(6))); }}>{children}</a>
            ) : (
              <a href={href} {...props} target="_blank" rel="noreferrer noopener">{children}</a>
            ),
        }}
      >
        {text}
      </ReactMarkdown>
      {streaming && <span className="caret" />}
    </div>
  );
}
