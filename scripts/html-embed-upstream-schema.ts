import { createMarkdownTable, MarkdownTableCell, MarkdownTableHeader } from '../src/app/core/main/editor/markdown/editor-clipboard'
import { TableRow } from '@tiptap/extension-table-row'
import StarterKit from '@tiptap/starter-kit'
import CodeBlock from '@tiptap/extension-code-block'
import { MarkdownTaskList } from '../src/app/core/main/editor/markdown/markdown-task-list'
import Underline from '@tiptap/extension-underline'
import { HtmlEmbedNode } from '../src/extensions/html-embed/node'
import { MarkdownParagraph } from '../src/app/core/main/editor/markdown/markdown-paragraph'
import { MarkdownListItem, MarkdownTaskItem } from '../src/app/core/main/editor/markdown/markdown-list-item'
import { MarkdownOrderedList } from '../src/app/core/main/editor/markdown/markdown-ordered-list'
import { ColorHighlight, TextColor } from '../src/app/core/main/editor/markdown/color-marks'
import { SchemaMarkdown } from '../src/app/core/main/editor/markdown/schema-markdown'
import { InlineMath, BlockMath, EscapedDollar } from '../src/app/core/main/editor/markdown/math-extension'
import { MermaidDiagram } from '../src/app/core/main/editor/markdown/mermaid-extension'
import { WikiMetadata } from '../src/app/core/main/editor/markdown/wiki-metadata-extension'
import { parseFencedCodeBlockToken, renderFencedCodeBlockNode } from '../src/app/core/main/editor/markdown/code-block-markdown'

/** 与生产编辑器使用相同的解析扩展及声明顺序，避免简化 schema 掩盖升级问题。 */
export function combinedMarkdownExtensions() {
  return [
    StarterKit.configure({ codeBlock: false, paragraph: false, listItem: false, orderedList: false, underline: false }),
    MarkdownParagraph, MarkdownListItem, MarkdownOrderedList,
    MarkdownTaskList, MarkdownTaskItem.configure({ nested: true }),
    CodeBlock.extend({ addAttributes() { return { ...this.parent?.(), fenceMeta: { default: '', rendered: false } } }, parseMarkdown: parseFencedCodeBlockToken, renderMarkdown: renderFencedCodeBlockNode }),
    ColorHighlight, TextColor, Underline, createMarkdownTable(), TableRow, MarkdownTableHeader, MarkdownTableCell, SchemaMarkdown,
    EscapedDollar, InlineMath, BlockMath, MermaidDiagram, WikiMetadata, HtmlEmbedNode,
  ]
}
