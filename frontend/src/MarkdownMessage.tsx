import type { ReactNode } from 'react';
import { isValidElement, useMemo } from 'react';
import ReactMarkdown, { type Components } from 'react-markdown';
import remarkGfm from 'remark-gfm';
import type { PluggableList } from 'unified';
import { visit } from 'unist-util-visit';
import type { Link, Parent, Root, Text } from 'mdast';

interface MarkdownMessageProps {
  content: string;
  sourceRefs?: SourceReference[];
  onSourceClick?: (sourceId: string) => void;
  shouldHighlightBlock?: (text: string) => boolean;
}

export interface SourceReference {
  sourceId: string;
  number: number;
}

const CITATION_PREFIX = '#ref:';

function escapeRegExp(value: string): string {
  return value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

/**
 * 把正文里的 `ref-001` / `[ref-001]` 改写成内部链接 `#ref:ref-001`，
 * 再由下面的 `a` 组件渲染成可点击角标。
 *
 * 用 remark 插件而不是字符串替换：引用标记会进入真正的语法树，标题、列表、
 * 加粗里的引用都能正确处理，代码块里的同名字符串不会被误伤。
 */
function remarkSourceRefs(sourceIds: string[]) {
  const pattern = new RegExp(`\\[?(${sourceIds.map(escapeRegExp).join('|')})\\]?`, 'g');

  // 第一个返回函数是 unified 的 attacher，第二个才是真正处理语法树的 transformer
  return () => (tree: Root) => {
    if (sourceIds.length === 0) return;

    visit(tree, 'text', (node: Text, index: number | undefined, parent: Parent | undefined) => {
      if (index === undefined || !parent || !node.value) return;
      const matches = Array.from(node.value.matchAll(pattern));
      if (matches.length === 0) return;

      const replacements: Array<Text | Link> = [];
      let consumed = 0;
      matches.forEach((match) => {
        const start = match.index ?? 0;
        if (start > consumed) {
          replacements.push({ type: 'text', value: node.value.slice(consumed, start) });
        }
        replacements.push({
          type: 'link',
          url: `${CITATION_PREFIX}${match[1]}`,
          children: [{ type: 'text', value: match[1] }],
        });
        consumed = start + match[0].length;
      });
      if (consumed < node.value.length) {
        replacements.push({ type: 'text', value: node.value.slice(consumed) });
      }

      parent.children.splice(index, 1, ...replacements);
      // 跳过刚插入的节点，避免 visit 再次进入它们
      return index + replacements.length;
    });
  };
}

function safeHref(href: string): boolean {
  const value = href.trim().toLowerCase();
  if (!value) return false;
  if (value.startsWith('http://') || value.startsWith('https://')) return true;
  return value.startsWith('/') || value.startsWith('#');
}

function isExternal(href: string): boolean {
  return /^https?:\/\//i.test(href.trim());
}

function textOfChildren(children: ReactNode): string {
  if (typeof children === 'string' || typeof children === 'number') return String(children);
  if (Array.isArray(children)) return children.map(textOfChildren).join('');
  if (isValidElement(children)) {
    return textOfChildren((children.props as { children?: ReactNode }).children);
  }
  return '';
}

export function MarkdownMessage({
  content,
  sourceRefs = [],
  onSourceClick,
  shouldHighlightBlock,
}: MarkdownMessageProps) {
  const components = useMemo<Components>(() => {
    const refNumbers = new Map(sourceRefs.map((item) => [item.sourceId, item.number]));

    return {
      // 标题整体降两级：卡片里只需要 h3~h6，与 styles/chat/markdown.css 的选择器对齐
      h1: ({ node: _node, ...props }) => <h3 {...props} />,
      h2: ({ node: _node, ...props }) => <h4 {...props} />,
      h3: ({ node: _node, ...props }) => <h5 {...props} />,
      h4: ({ node: _node, ...props }) => <h6 {...props} />,
      h5: ({ node: _node, ...props }) => <h6 {...props} />,
      h6: ({ node: _node, ...props }) => <h6 {...props} />,
      p: ({ node: _node, children, ...props }) => {
        const highlighted = shouldHighlightBlock?.(textOfChildren(children)) ?? false;
        return (
          <p className={highlighted ? 'is-highlighted' : undefined} {...props}>
            {children}
          </p>
        );
      },
      table: ({ node: _node, children, ...props }) => (
        <div className="markdown-table-wrap">
          <table {...props}>{children}</table>
        </div>
      ),
      a: ({ node: _node, href = '', children, ...props }) => {
        if (href.startsWith(CITATION_PREFIX)) {
          const sourceId = href.slice(CITATION_PREFIX.length);
          const number = refNumbers.get(sourceId);
          if (number === undefined) return <>{children}</>;
          return (
            <button
              className="source-citation"
              type="button"
              onClick={() => onSourceClick?.(sourceId)}
            >
              [{number}]
            </button>
          );
        }
        if (!safeHref(href)) return <>{children}</>;
        const external = isExternal(href);
        return (
          <a
            href={href}
            target={external ? '_blank' : undefined}
            rel={external ? 'noreferrer' : undefined}
            {...props}
          >
            {children}
          </a>
        );
      },
    };
  }, [onSourceClick, shouldHighlightBlock, sourceRefs]);

  const remarkPlugins = useMemo<PluggableList>(
    () => [remarkGfm, remarkSourceRefs(sourceRefs.map((item) => item.sourceId))],
    [sourceRefs],
  );

  return (
    <div className="markdown-message">
      <ReactMarkdown remarkPlugins={remarkPlugins} components={components}>
        {content}
      </ReactMarkdown>
    </div>
  );
}