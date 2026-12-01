<template>
  <div class="rte">
    <div class="tools" role="toolbar" aria-label="格式">
      <button
        v-for="t in tools"
        :key="t.key"
        type="button"
        class="tb"
        :title="t.title"
        @mousedown.prevent="run(t)"
      >{{ t.label }}</button>
    </div>
    <div
      ref="box"
      class="box"
      contenteditable="true"
      role="textbox"
      aria-multiline="true"
      @input="onInput"
      @paste="onPaste"
    ></div>
  </div>
</template>

<script setup lang="ts">
/** 轻量富文本编辑器（contenteditable + execCommand，无新增依赖），输出白名单标签 HTML。 */
import { onMounted, ref, watch } from "vue";

interface Tool { key: string; label: string; title: string; cmd: string; arg?: string }

const props = defineProps<{ modelValue: string }>();
const emit = defineEmits<{ "update:modelValue": [value: string] }>();
const box = ref<HTMLElement | null>(null);

const tools: Tool[] = [
  { key: "b", label: "B", title: "加粗", cmd: "bold" },
  { key: "i", label: "I", title: "斜体", cmd: "italic" },
  { key: "u", label: "U", title: "下划线", cmd: "underline" },
  { key: "s", label: "S", title: "删除线", cmd: "strikeThrough" },
  { key: "h", label: "H", title: "小标题", cmd: "formatBlock", arg: "h3" },
  { key: "p", label: "¶", title: "正文段落", cmd: "formatBlock", arg: "p" },
  { key: "ul", label: "•", title: "无序列表", cmd: "insertUnorderedList" },
  { key: "ol", label: "1.", title: "有序列表", cmd: "insertOrderedList" },
  { key: "q", label: "❝", title: "引用", cmd: "formatBlock", arg: "blockquote" },
  { key: "clear", label: "清除格式", title: "清除格式", cmd: "removeFormat" },
  { key: "undo", label: "↺", title: "撤销", cmd: "undo" },
  { key: "redo", label: "↻", title: "重做", cmd: "redo" },
];

function syncFromProp(): void {
  if (box.value && box.value.innerHTML !== props.modelValue) box.value.innerHTML = props.modelValue;
}

onMounted(() => {
  document.execCommand("defaultParagraphSeparator", false, "p");
  syncFromProp();
});

watch(() => props.modelValue, syncFromProp);

function onInput(): void {
  emit("update:modelValue", box.value?.innerHTML ?? "");
}

function run(t: Tool): void {
  box.value?.focus();
  document.execCommand(t.cmd, false, t.arg);
  onInput();
}

/** 粘贴只保留纯文本，避免带入外部样式/脚本。 */
function onPaste(e: ClipboardEvent): void {
  e.preventDefault();
  const text = e.clipboardData?.getData("text/plain") ?? "";
  document.execCommand("insertText", false, text);
}
</script>

<style scoped>
.rte { border: 1px solid var(--c-line-strong); border-radius: var(--r-btn); background: #fff; overflow: hidden; }
.tools {
  display: flex; flex-wrap: wrap; gap: 2px;
  padding: 6px; border-bottom: 1px solid var(--c-line);
  background: #fafcfb;
}
.tb {
  min-width: 34px; min-height: 32px; padding: 0 8px;
  border: 0; border-radius: 8px; background: none;
  color: var(--c-text); font-size: 13px; font-weight: 700; font-family: inherit;
  cursor: pointer;
}
.tb:hover { background: var(--c-primary-soft); color: var(--c-primary-strong); }
.box {
  min-height: 320px; max-height: 60vh; overflow: auto;
  padding: 14px 16px;
  font-family: var(--font-en);
  font-size: 16.5px; line-height: 1.8; color: var(--c-text);
  outline: none; overflow-wrap: break-word;
}
.box:focus { box-shadow: inset 0 0 0 2px var(--c-primary-soft); }
.box :deep(p), .box :deep(div) { margin: 0 0 0.8em; }
.box :deep(h3) { margin: 0.6em 0 0.4em; font-size: 1.08em; }
.box :deep(ul), .box :deep(ol) { margin: 0 0 0.8em; padding-left: 1.4em; }
.box :deep(blockquote) {
  margin: 0 0 0.8em; padding-left: 12px;
  border-left: 3px solid var(--c-line-strong); color: var(--c-text-2);
}
</style>
