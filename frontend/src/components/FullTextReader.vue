<template>
  <div ref="root" class="reader" :class="{ picking: pickable }" @mouseup="onSelect">
    <div v-if="html" class="rich" v-html="html" @click="onRichClick"></div>
    <p v-for="(para, i) in paragraphs" v-else :key="i" class="para">
      <template v-for="(p, j) in tokenizePassage(para)" :key="j"><span>{{ p.lead }}</span><span
          v-if="p.word"
          class="w"
          @click="pick(p.word)"
        >{{ p.word }}</span><span>{{ p.trail }}</span></template>
    </p>
  </div>
</template>

<script setup lang="ts">
/** 阅读全文正文：默认按段落渲染；管理员编辑后渲染富文本。开启选词模式后点词或划选短语可加入生词本。 */
import { ref } from "vue";
import { normalizeTerm, tokenizePassage } from "../core/textTokens";

const props = withDefaults(defineProps<{
  paragraphs?: string[];
  html?: string;
  /** 是否处于「添加至我的生词」选词模式；默认关闭，只阅读 */
  pickable?: boolean;
}>(), {
  paragraphs: () => [],
  html: "",
  pickable: false,
});
const emit = defineEmits<{ pick: [word: string]; select: [phrase: string] }>();

const root = ref<HTMLElement | null>(null);
const WORD_CHAR = /[A-Za-z'’\-]/;

function pick(word: string): void {
  if (!props.pickable) return;
  emit("pick", word);
}

function caretAt(x: number, y: number): Range | null {
  const doc = document as Document & {
    caretRangeFromPoint?: (x: number, y: number) => Range | null;
    caretPositionFromPoint?: (x: number, y: number) => { offsetNode: Node; offset: number } | null;
  };
  if (doc.caretRangeFromPoint) return doc.caretRangeFromPoint(x, y);
  const pos = doc.caretPositionFromPoint?.(x, y);
  if (!pos) return null;
  const range = document.createRange();
  range.setStart(pos.offsetNode, pos.offset);
  range.collapse(true);
  return range;
}

/** 富文本模式：按点击位置取所在单词（保留管理员设置的加粗/段落格式）。 */
function onRichClick(e: MouseEvent): void {
  if (!props.pickable) return;
  const sel = window.getSelection();
  if (sel && !sel.isCollapsed) return; // 划选交给 mouseup
  const range = caretAt(e.clientX, e.clientY);
  if (!range || !root.value?.contains(range.startContainer)) return;
  const node = range.startContainer;
  if (node.nodeType !== Node.TEXT_NODE) return;
  const text = node.textContent ?? "";
  let i = Math.min(range.startOffset, text.length);
  if (!WORD_CHAR.test(text[i] ?? "") && i > 0 && WORD_CHAR.test(text[i - 1])) i -= 1;
  let s = i;
  let t = i + 1;
  while (s > 0 && WORD_CHAR.test(text[s - 1])) s--;
  while (t < text.length && WORD_CHAR.test(text[t])) t++;
  const word = text.slice(s, t).replace(/^['’\-]+|['’\-]+$/g, "");
  if (/[A-Za-z]/.test(word)) emit("pick", word);
}

/** 鼠标划选：只接受正文内的英文短语，避免误触整段。 */
function onSelect(): void {
  if (!props.pickable) return;
  const sel = window.getSelection();
  if (!sel || sel.isCollapsed || !sel.rangeCount) return;
  const range = sel.getRangeAt(0);
  if (!root.value || !root.value.contains(range.commonAncestorContainer)) return;
  const text = sel.toString().replace(/\s+/g, " ").trim();
  if (!text || text.length > 60 || !/[A-Za-z]/.test(text)) return;
  if (normalizeTerm(text).split(" ").length > 5) return;
  emit("select", text);
}
</script>

<style scoped>
.reader {
  font-family: var(--font-en);
  font-size: clamp(17px, 1.9vw, 19px);
  line-height: 1.85;
  color: var(--c-text);
  overflow-wrap: break-word;
}
.para { margin: 0 0 1em; }
.para:last-child { margin-bottom: 0; }
.w {
  border-radius: 3px;
  transition: background var(--dur-1) var(--ease-out), color var(--dur-1) var(--ease-out);
}
.picking .w { cursor: pointer; }
.picking .w:hover { background: var(--c-primary-soft); color: var(--c-primary-strong); }
.rich { cursor: text; }
.rich :deep(p), .rich :deep(div) { margin: 0 0 0.8em; }
.rich :deep(p:last-child), .rich :deep(div:last-child) { margin-bottom: 0; }
.rich :deep(h2), .rich :deep(h3), .rich :deep(h4) { margin: 0.6em 0 0.4em; font-size: 1.08em; }
.rich :deep(ul), .rich :deep(ol) { margin: 0 0 0.8em; padding-left: 1.4em; }
.rich :deep(blockquote) {
  margin: 0 0 0.8em; padding-left: 12px;
  border-left: 3px solid var(--c-line-strong); color: var(--c-text-2);
}
</style>
