<template>
  <div v-html="html" class="markdown-content" :class="className" />
</template>

<script setup lang="ts">
import DOMPurify from "dompurify";
import katex from "katex";
import "katex/dist/katex.min.css";
import { marked } from "marked";
import { markedHighlight } from "marked-highlight";
import hljs from "highlight.js";
import "highlight.js/styles/github-dark.css";
import { ref, watch } from "vue";

interface Props {
  content: string;
  className?: string;
}

const props = withDefaults(defineProps<Props>(), {
  className: "",
});

// 预处理：剥离LLM将整段内容包在代码围栏中的情况（```markdown / ``` / ~~~）
const preprocessMarkdown = (input: string): string => {
  if (!input) return "";

  // 去除BOM与零宽字符，统一换行（不要 trim，避免在流式过程中丢失关键换行）
  let text = input.replace(/^\uFEFF/, "");
  text = text
    .replace(/[\u200B-\u200D\uFEFF]/g, "")
    .replace(/\r\n/g, "\n");

  // 如果整段被一个代码围栏包裹，则解包
  const fenceRegex =
    /^(\`\`\`|~~~)[ \t]*?(?:markdown|md|txt|text)?[ \t]*\n([\s\S]*?)\n\1[ \t]*$/i;
  const match = text.match(fenceRegex);
  if (match) {
    text = match[2].trim();
  }

  return text;
};

// KaTeX 渲染函数
const renderMath = (tex: string, displayMode: boolean = false): string => {
  try {
    return katex.renderToString(tex, {
      displayMode,
      throwOnError: false,
      errorColor: "#cc0000",
      strict: false,
      trust: false,
    });
  } catch (error) {
    console.warn("KaTeX 渲染错误:", error);
    return `<span style="color: #cc0000;">[数学公式渲染错误: ${tex}]</span>`;
  }
};

// 基础：处理数学公式（不考虑代码块/行内代码）
const processMathInText = (text: string): string => {
  // 处理块级数学公式 $$...$$
  text = text.replace(/\$\$([\s\S]*?)\$\$/g, (_, tex) => {
    return renderMath(tex.trim(), true);
  });

  // 处理行内数学公式 $...$
  text = text.replace(/(^|[^$])\$([^$\n]+?)\$/g, (_, prefix, tex) => {
    return `${prefix}${renderMath(tex.trim(), false)}`;
  });

  return text;
};

// 在处理数学前，先屏蔽代码围栏与行内代码，然后再还原
const processMathOutsideCode = (input: string): string => {
  if (!input) return "";

  // 屏蔽代码围栏（```...``` 或 ~~~...~~~）
  const codeBlockRegex = /(\`\`\`[\s\S]*?\`\`\`|~~~[\s\S]*?~~~)/g;
  const codeBlocks: string[] = [];
  let shielded = input.replace(codeBlockRegex, (m) => {
    const key = codeBlocks.push(m) - 1;
    return `@@BLOCK_${key}@@`;
  });

  // 屏蔽行内代码 `...`
  const inlineCodeRegex = /`[^`]*`/g;
  const inlineCodes: string[] = [];
  shielded = shielded.replace(inlineCodeRegex, (m) => {
    const key = inlineCodes.push(m) - 1;
    return `@@CODE_${key}@@`;
  });

  // 仅对非代码部分处理数学
  let processed = processMathInText(shielded);

  // 还原行内代码
  processed = processed.replace(
    /@@CODE_(\d+)@@/g,
    (_, i) => inlineCodes[Number(i)]
  );

  // 还原代码围栏
  processed = processed.replace(
    /@@BLOCK_(\d+)@@/g,
    (_, i) => codeBlocks[Number(i)]
  );

  return processed;
};

// 代码高亮与Markdown配置
marked.use(
  markedHighlight({
    langPrefix: "hljs language-",
    highlight(code, lang) {
      if (lang && hljs.getLanguage(lang)) {
        return hljs.highlight(code, { language: lang }).value;
      }
      return hljs.highlightAuto(code).value;
    },
  })
);

marked.setOptions({
  breaks: true,
  gfm: true,
});

const html = ref("");

const render = (input: string) => {
  try {
    const source = preprocessMarkdown(input);
    const withMath = processMathOutsideCode(source);
    const normalized = /\n$/.test(withMath) ? withMath : withMath + "\n";
    const rawHtml = marked.parse(normalized) as string;
    const htmlWithSafeLinks = rawHtml.replace(
      /<a\s+([^>]*href=\"[^\"]+\"[^>]*)>/gi,
      (_match, attrs) => {
        if (/target=/.test(attrs)) return `<a ${attrs}>`;
        return `<a ${attrs} target=\"_blank\" rel=\"noopener noreferrer\">`;
      }
    );
    html.value = DOMPurify.sanitize(htmlWithSafeLinks, {
      ALLOWED_TAGS: [
        "p","br","strong","em","u","del","s","code","pre",
        "h1","h2","h3","h4","h5","h6",
        "ul","ol","li","blockquote","a","img","table","thead","tbody","tr","th","td","hr","span","div","input","label",
        "math","semantics","mrow","msup","msub","msubsup","mfrac","mroot","msqrt","mtext","mi","mo","mn","mspace","mstyle","mpadded","mphantom","mtable","mtr","mtd","annotation","annotation-xml",
      ],
      ALLOWED_ATTR: [
        "href","target","rel","src","alt","title","class","id","type","checked","disabled",
        "style","aria-hidden","role","data-*","mathvariant","mathcolor","mathbackground","mathsize","dir","fontfamily","fontsize","fontstyle","fontweight","stretchy","symmetric","maxsize","minsize","lspace","rspace","fence","separator","accent","movablelimits","notation","xml:lang","encoding","align",
      ],
      ADD_ATTR: ["target","rel"],
      FORBID_TAGS: ["script"],
      ALLOW_DATA_ATTR: true,
    });
  } catch (error) {
    console.error("Markdown 渲染错误:", error);
    html.value = DOMPurify.sanitize((input || "").replace(/\n/g, "<br>"));
  }
};

// 监听内容变更（包括流式追加），同步渲染；flush: 'sync' 确保立即更新
watch(
  () => props.content,
  (val) => {
    render(val);
  },
  { immediate: true, flush: "sync" }
);
</script>

<style>
/* 独立的 Markdown 样式系统 - 完全不依赖 Tailwind prose */
.markdown-content {
  /* 基础重置和排版 */
  line-height: 1.6;
  color: inherit;
  font-family: inherit;
  word-wrap: break-word;
  overflow-wrap: break-word;
  max-width: none;
}

/* === 标题样式 === */
.markdown-content h1 {
  display: block;
  font-size: 2rem;
  font-weight: 800;
  margin: 1.5em 0 0.75em 0;
  padding-bottom: 0.5em;
  border-bottom: 3px solid #6366f1;
  color: #000000;
  line-height: 1.2;
}

.markdown-content h2 {
  display: block;
  font-size: 1.75rem;
  font-weight: 700;
  margin: 1.5em 0 0.75em 0;
  padding-bottom: 0.3em;
  border-bottom: 2px solid #e2e8f0;
  color: #000000;
  line-height: 1.3;
}

.markdown-content h3 {
  display: block;
  font-size: 1.5rem;
  font-weight: 600;
  margin: 1.25em 0 0.6em 0;
  color: #000000;
  line-height: 1.4;
}

.markdown-content h4 {
  display: block;
  font-size: 1.25rem;
  font-weight: 600;
  margin: 1em 0 0.5em 0;
  color: #000000;
  line-height: 1.4;
}

.markdown-content h5 {
  display: block;
  font-size: 1.125rem;
  font-weight: 500;
  margin: 1em 0 0.5em 0;
  color: #000000;
  line-height: 1.5;
}

.markdown-content h6 {
  display: block;
  font-size: 1rem;
  font-weight: 500;
  margin: 0.75em 0 0.5em 0;
  color: #000000;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  line-height: 1.5;
}

/* === 段落样式 === */
.markdown-content p {
  margin: 0.5em 0;
  line-height: 1.7;
}

/* === 文本格式样式 === */
.markdown-content strong {
  font-weight: 700;
  color: #1e293b;
}

.markdown-content em {
  font-style: italic;
  color: #374155;
}

.markdown-content del,
.markdown-content s {
  text-decoration: line-through;
  color: #64748b;
  opacity: 0.8;
}

.markdown-content u {
  text-decoration: underline;
  text-underline-offset: 2px;
}

.markdown-content strong em,
.markdown-content em strong {
  font-weight: 700;
  font-style: italic;
  color: #1e293b;
}

/* === 列表样式 === */
.markdown-content ul,
.markdown-content ol {
  margin: 12px 0;
  padding-left: 24px;
  list-style-position: outside;
}

.markdown-content li {
  margin: 6px 0;
  line-height: 1.6;
  display: list-item;
}

/* 无序列表 */
.markdown-content ul {
  list-style-type: disc;
}

.markdown-content ul > li {
  list-style-type: disc;
}

.markdown-content ul > li::marker {
  color: #6366f1;
}

/* 嵌套无序列表 */
.markdown-content ul ul {
  margin: 4px 0;
  padding-left: 20px;
  list-style-type: circle;
}

.markdown-content ul ul ul {
  list-style-type: square;
}

/* 有序列表 */
.markdown-content ol {
  list-style-type: decimal;
}

.markdown-content ol > li {
  list-style-type: decimal;
}

.markdown-content ol > li::marker {
  color: #6366f1;
  font-weight: 600;
}

/* 嵌套有序列表 */
.markdown-content ol ol {
  margin: 4px 0;
  padding-left: 20px;
  list-style-type: lower-alpha;
}

.markdown-content ol ol ol {
  list-style-type: lower-roman;
}

/* === 引用块样式 === */
.markdown-content blockquote {
  border-left: 4px solid #e2e8f0;
  padding-left: 16px;
  margin: 16px 0;
  font-style: italic;
  color: #64748b;
}

/* === 代码样式 === */
.markdown-content pre {
  background-color: rgba(0, 0, 0, 0.05);
  border-radius: 8px;
  padding: 12px;
  overflow-x: auto;
  font-size: 0.875em;
  margin: 16px 0;
}

.markdown-content code {
  background-color: rgba(0, 0, 0, 0.08);
  padding: 2px 4px;
  border-radius: 4px;
  font-size: 0.875em;
  font-family: monospace;
}

.markdown-content pre code {
  background-color: transparent;
  padding: 0;
}

/* === 表格样式 === */
.markdown-content table {
  border-collapse: collapse;
  margin: 16px 0;
  width: 100%;
  border-radius: 12px;
  overflow: hidden;
  box-shadow:
    0 1px 3px 0 rgba(0, 0, 0, 0.1),
    0 1px 2px 0 rgba(0, 0, 0, 0.06);
  border: 1px solid #e2e8f0;
}

.markdown-content th,
.markdown-content td {
  padding: 12px 16px;
  text-align: left;
  border-bottom: 1px solid #e2e8f0;
  vertical-align: top;
}

.markdown-content th {
  background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%);
  font-weight: 600;
  color: #374151;
  font-size: 0.875rem;
  letter-spacing: 0.025em;
  text-transform: uppercase;
}

.markdown-content td {
  background-color: #ffffff;
  transition: background-color 0.2s ease;
}

.markdown-content tr:hover td {
  background-color: #f8fafc;
}

.markdown-content tr:last-child th,
.markdown-content tr:last-child td {
  border-bottom: none;
}

/* === 链接样式 === */
.markdown-content a {
  color: #3b82f6;
  text-decoration: underline;
}

.markdown-content a:hover {
  color: #1d4ed8;
}

/* === 分隔线样式 === */
.markdown-content hr {
  border: none;
  border-top: 1px solid #e2e8f0;
  margin: 16px 0;
}

/* === 任务列表样式 === */
.markdown-content input[type="checkbox"] {
  margin-right: 8px;
  accent-color: #6366f1;
}

/* === KaTeX 数学公式样式 === */
.markdown-content .katex-display {
  margin: 16px 0;
  text-align: center;
  padding: 12px;
  background-color: rgba(0, 0, 0, 0.02);
  border-radius: 8px;
  border: 1px solid #e2e8f0;
  overflow-x: auto;
}

.markdown-content .katex {
  font-size: 1em;
  line-height: 1.2;
}

.markdown-content .katex:not(.katex-display) {
  padding: 2px 4px;
  background-color: rgba(0, 0, 0, 0.04);
  border-radius: 4px;
  margin: 0 2px;
}

.markdown-content .katex-error {
  color: #dc2626;
  background-color: #fee2e2;
  padding: 2px 4px;
  border-radius: 4px;
  font-family: monospace;
  font-size: 0.875em;
}

/* === 暗色模式适配 === */
.dark .markdown-content h1 {
  color: #f1f5f9;
  border-bottom-color: #a78bfa;
}

.dark .markdown-content h2 {
  color: #e2e8f0;
  border-bottom-color: #475569;
}

.dark .markdown-content h3 {
  color: #cbd5e1;
}

.dark .markdown-content h4,
.dark .markdown-content h5,
.dark .markdown-content h6 {
  color: #94a3b8;
}

.dark .markdown-content strong {
  color: #f1f5f9;
}

.dark .markdown-content em {
  color: #e2e8f0;
}

.dark .markdown-content del,
.dark .markdown-content s {
  color: #94a3b8;
}

.dark .markdown-content strong em,
.dark .markdown-content em strong {
  color: #f1f5f9;
}

.dark .markdown-content ul > li::marker,
.dark .markdown-content ol > li::marker {
  color: #a78bfa;
}

.dark .markdown-content blockquote {
  border-left-color: #475569;
  color: #94a3b8;
}

.dark .markdown-content pre {
  background-color: rgba(255, 255, 255, 0.05);
}

.dark .markdown-content code {
  background-color: rgba(255, 255, 255, 0.1);
}

.dark .markdown-content table {
  border-color: #475569;
  box-shadow:
    0 1px 3px 0 rgba(0, 0, 0, 0.3),
    0 1px 2px 0 rgba(0, 0, 0, 0.2);
}

.dark .markdown-content th,
.dark .markdown-content td {
  border-color: #475569;
}

.dark .markdown-content th {
  background: linear-gradient(
    135deg,
    rgba(255, 255, 255, 0.08) 0%,
    rgba(255, 255, 255, 0.04) 100%
  );
  color: #e2e8f0;
}

.dark .markdown-content td {
  background-color: rgba(255, 255, 255, 0.02);
}

.dark .markdown-content tr:hover td {
  background-color: rgba(255, 255, 255, 0.05);
}

.dark .markdown-content hr {
  border-top-color: #475569;
}

.dark .markdown-content input[type="checkbox"] {
  accent-color: #a78bfa;
}

.dark .markdown-content .katex-display {
  background-color: rgba(255, 255, 255, 0.05);
  border-color: #475569;
}

.dark .markdown-content .katex:not(.katex-display) {
  background-color: rgba(255, 255, 255, 0.08);
}

.dark .markdown-content .katex-error {
  color: #fca5a5;
  background-color: rgba(239, 68, 68, 0.1);
}
</style>
