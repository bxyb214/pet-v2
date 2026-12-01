<template>
  <div class="stem-editor">
    <div v-if="editor" class="tools" role="toolbar" aria-label="题干格式">
      <button type="button" class="tb" title="加粗" :class="{ on: editor.isActive('bold') }" @click="run('bold')"><b>B</b></button>
      <button type="button" class="tb" title="斜体" :class="{ on: editor.isActive('italic') }" @click="run('italic')"><i>I</i></button>
      <button type="button" class="tb" title="下划线" :class="{ on: editor.isActive('underline') }" @click="run('underline')"><u>U</u></button>
      <button type="button" class="tb" title="删除线" :class="{ on: editor.isActive('strike') }" @click="run('strike')"><s>S</s></button>
      <button type="button" class="tb" title="上标" :class="{ on: editor.isActive('superscript') }" @click="run('superscript')">x²</button>
      <button type="button" class="tb" title="下标" :class="{ on: editor.isActive('subscript') }" @click="run('subscript')">x₂</button>
      <span class="sep" aria-hidden="true"></span>
      <button type="button" class="tb slot" title="在光标处插入答案空位" @click="insertSlot">插入空位</button>
      <span class="sep" aria-hidden="true"></span>
      <button type="button" class="tb" title="清除格式" @click="clearMarks">清除格式</button>
      <button type="button" class="tb" title="撤销" @click="undo">↺</button>
      <button type="button" class="tb" title="重做" @click="redo">↻</button>
    </div>
    <EditorContent :editor="editor" class="box" />
  </div>
</template>

<script setup lang="ts">
/** 高思题干富文本编辑器：行内格式 + 答案空位节点（TipTap）。 */
import { watch } from "vue";
import { EditorContent, useEditor } from "@tiptap/vue-3";
import StarterKit from "@tiptap/starter-kit";
import Underline from "@tiptap/extension-underline";
import Superscript from "@tiptap/extension-superscript";
import Subscript from "@tiptap/extension-subscript";
import { Node, mergeAttributes } from "@tiptap/core";

const props = defineProps<{ modelValue: string }>();
const emit = defineEmits<{
  "update:modelValue": [value: string];
  "slot-added": [id: string];
}>();

/** 题干里的答案占位：序列化为 span[data-gaosi-slot]，编辑器内显示「空」标签。 */
const GaosiSlot = Node.create({
  name: "gaosiSlot",
  inline: true,
  group: "inline",
  atom: true,
  selectable: true,
  addAttributes() {
    return {
      id: {
        default: "",
        parseHTML: (element: HTMLElement) => element.getAttribute("data-gaosi-slot") ?? "",
        renderHTML: (attributes: { id?: string }) => ({
          "data-gaosi-slot": attributes.id ?? "",
        }),
      },
    };
  },
  parseHTML() {
    return [{ tag: "span[data-gaosi-slot]" }];
  },
  renderHTML({ HTMLAttributes }) {
    return ["span", mergeAttributes(HTMLAttributes)];
  },
  addNodeView() {
    return () => {
      const dom = document.createElement("span");
      dom.className = "slot-chip";
      dom.textContent = "空";
      dom.setAttribute("contenteditable", "false");
      dom.title = "答案空位";
      return { dom };
    };
  },
});

let seq = 0;
function newSlotId(): string {
  seq += 1;
  return `s${Date.now().toString(36)}${seq.toString(36)}`;
}

const editor = useEditor({
  content: props.modelValue,
  extensions: [
    StarterKit.configure({
      heading: false,
      bulletList: false,
      orderedList: false,
      listItem: false,
      blockquote: false,
      codeBlock: false,
      code: false,
      horizontalRule: false,
    }),
    Underline,
    Superscript,
    Subscript,
    GaosiSlot,
  ],
  editorProps: {
    attributes: { class: "rte-content", "aria-label": "题干", spellcheck: "false" },
  },
  onUpdate: ({ editor: ed }) => emit("update:modelValue", ed.getHTML()),
});

watch(
  () => props.modelValue,
  (value) => {
    const ed = editor.value;
    if (ed && value !== ed.getHTML()) ed.commands.setContent(value, false);
  },
);

function run(name: "bold" | "italic" | "underline" | "strike" | "superscript" | "subscript"): void {
  const ed = editor.value;
  if (!ed) return;
  const chain = ed.chain().focus();
  if (name === "bold") chain.toggleBold().run();
  else if (name === "italic") chain.toggleItalic().run();
  else if (name === "underline") chain.toggleUnderline().run();
  else if (name === "strike") chain.toggleStrike().run();
  else if (name === "superscript") chain.toggleSuperscript().run();
  else chain.toggleSubscript().run();
}

function insertSlot(): void {
  const ed = editor.value;
  if (!ed) return;
  const id = newSlotId();
  ed.chain().focus().insertContent({ type: "gaosiSlot", attrs: { id } }).run();
  emit("slot-added", id);
}

function clearMarks(): void {
  editor.value?.chain().focus().unsetAllMarks().run();
}

function undo(): void {
  editor.value?.chain().focus().undo().run();
}

function redo(): void {
  editor.value?.chain().focus().redo().run();
}
</script>

<style scoped>
.stem-editor {
  border: 1px solid var(--c-line-strong); border-radius: var(--r-btn);
  background: #fff; overflow: hidden;
}
.tools {
  display: flex; flex-wrap: wrap; align-items: center; gap: 2px;
  padding: 5px 6px; border-bottom: 1px solid var(--c-line);
  background: #fafcfb;
}
.tb {
  min-width: 32px; min-height: 30px; padding: 0 7px;
  border: 0; border-radius: 8px; background: none;
  color: var(--c-text); font: inherit; font-size: 13px; font-weight: 700;
  cursor: pointer;
}
.tb:hover { background: var(--c-primary-soft); color: var(--c-primary-strong); }
.tb.on { background: var(--c-primary-soft); color: var(--c-primary-strong); }
.tb.slot {
  padding: 0 10px; border: 1px dashed var(--c-primary);
  color: var(--c-primary-strong); font-size: 12.5px;
}
.sep { width: 1px; height: 18px; margin: 0 3px; background: var(--c-line); }
.box :deep(.rte-content) {
  min-height: 160px; max-height: 48vh; overflow: auto;
  padding: 12px 14px; outline: none;
  color: var(--c-text); font-size: 16.5px; line-height: 1.85;
  overflow-wrap: anywhere;
}
.box :deep(.rte-content p) { margin: 0 0 0.6em; }
.box :deep(.rte-content p:last-child) { margin-bottom: 0; }
.box :deep(.rte-content:focus) { box-shadow: inset 0 0 0 2px var(--c-primary-soft); }
.box :deep(.slot-chip) {
  display: inline-flex; align-items: center; justify-content: center;
  min-width: 2.2em; margin: 0 0.25em; padding: 0 0.5em;
  border-bottom: 1.5px solid var(--c-primary); border-radius: 4px 4px 0 0;
  background: var(--c-primary-soft); color: var(--c-primary-strong);
  font-size: 12px; font-weight: 700; line-height: 1.6;
  vertical-align: baseline; user-select: none; cursor: default;
}
.box :deep(.rte-content.ProseMirror-selectednode) { outline: none; }
</style>
