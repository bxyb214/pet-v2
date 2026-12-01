<template>
  <main class="page">
    <div class="topbar">
      <BackButton to="/english/reading/home" label="返回阅读" variant="text" />
      <div class="title-wrap">
        <p class="title">{{ title }}</p>
        <p class="sub">{{ subtitle }}</p>
      </div>
      <button
        type="button"
        class="add-tool"
        :class="{ on: addMode }"
        :disabled="!text"
        :aria-pressed="addMode"
        @click="addMode = !addMode"
      >{{ addMode ? "退出添加" : "添加至我的生词" }}</button>
      <n-tag v-if="entry?.fullOnly" size="small" :bordered="false" type="warning">仅全文</n-tag>
    </div>

    <LoadingBlock v-if="loading" />

    <EmptyState v-else-if="!text" title="全文没有加载成功" desc="可能是数据尚未生成或网络异常；稍后再试。">
      <template #action>
        <n-button type="primary" @click="load">重新加载</n-button>
      </template>
    </EmptyState>

    <template v-else>
      <article v-for="p in partViews" :key="p.part" class="card">
        <p class="part-h">
          <b>Part {{ p.part }}</b>
          <span>{{ p.kind }}</span>
          <button v-if="auth.isAdmin" class="edit" @click="openEdit(p)">编辑</button>
        </p>
        <FullTextReader
          :paragraphs="p.paragraphs"
          :html="p.html"
          :pickable="addMode"
          @pick="openAdd"
          @select="openAdd"
        />
      </article>
      <p class="hint">
        <template v-if="addMode">选词模式已开启：点单词或划选短语，弹出添加界面；再次点击「退出添加」可关闭。</template>
        <template v-else>点击「添加至我的生词」后，点单词或划选短语即可手动填写释义并加入生词本。</template>
      </p>
    </template>

    <AddWordDialog v-model:show="dialogShow" :word="picked" />

    <EditFullTextDialog
      v-if="editing"
      v-model:show="editShow"
      :exam="auth.exam"
      :test-no="testNo"
      :part="editing.part"
      :kind="editing.kind"
      :initial-html="edits[editing.part] ?? ''"
      :default-html="editing.defaultHtml"
      @saved="onSaved"
      @reset="onReset"
    />
  </main>
</template>

<script setup lang="ts">
/** 阅读全文页：单个 Part 或整套全文，按段落排版；选词手动加入生词本（无运行时 AI）。 */
import { computed, onMounted, ref, watch } from "vue";
import { useRoute } from "vue-router";
import { NButton, NTag } from "naive-ui";
import AddWordDialog from "../components/AddWordDialog.vue";
import BackButton from "../components/BackButton.vue";
import EditFullTextDialog from "../components/EditFullTextDialog.vue";
import EmptyState from "../components/EmptyState.vue";
import FullTextReader from "../components/FullTextReader.vue";
import LoadingBlock from "../components/LoadingBlock.vue";
import { useAuthStore } from "../stores/auth";
import { paragraphsToHtml, splitParagraphs } from "../core/paragraphs";
import {
  fullTextUrl, loadFullEdits, loadFullIndex, loadFullText,
  type FullEditMap, type FullPart, type FullTestEntry, type FullText,
} from "../core/readingFull";

const route = useRoute();
const auth = useAuthStore();

const loading = ref(true);
const text = ref<FullText | null>(null);
const entry = ref<FullTestEntry | null>(null);
const bookName = ref("");
const edits = ref<FullEditMap>({});
const dialogShow = ref(false);
const picked = ref("");
const addMode = ref(false);
const editShow = ref(false);
const editing = ref<{ part: number; kind: string; defaultHtml: string } | null>(null);

const testNo = computed(() => Number(route.params.testNo) || 0);
const partNo = computed(() => Number(route.query.part) || 0);
const shownParts = computed(() => {
  const parts = text.value?.parts ?? [];
  if (!partNo.value) return parts;
  const one = parts.find((p) => p.part === partNo.value);
  return one ? [one] : parts;
});
const partViews = computed(() =>
  shownParts.value.map((p) => ({
    ...p,
    paragraphs: splitParagraphs(p.text),
    html: edits.value[p.part] ?? "",
  })),
);

const title = computed(() => {
  const base = text.value?.title || `Test ${testNo.value}`;
  return bookName.value ? `${bookName.value} · ${base}` : base;
});
const subtitle = computed(() => {
  const parts = shownParts.value;
  if (!text.value || !parts.length) return "";
  return parts.length === 1 ? `Part ${parts[0].part} · ${parts[0].kind}` : `${parts.length} 个 Part · 全文`;
});

async function load(): Promise<void> {
  loading.value = true;
  const exam = auth.exam;
  const [idx, full, ed] = await Promise.all([
    loadFullIndex(exam),
    loadFullText(exam, fullTextUrl(exam, testNo.value)),
    loadFullEdits(exam, testNo.value),
  ]);
  text.value = full;
  edits.value = ed;
  editing.value = null;
  editShow.value = false;
  addMode.value = false;
  dialogShow.value = false;
  picked.value = "";
  const found = idx?.tests.find((t) => t.no === testNo.value) ?? null;
  entry.value = found;
  bookName.value = idx?.books.find((b) => b.id === (found?.book ?? full?.book))?.name ?? "";
  loading.value = false;
}

onMounted(load);
watch(testNo, () => { void load(); });

function openAdd(term: string): void {
  if (!addMode.value) return;
  picked.value = term;
  dialogShow.value = true;
}

function openEdit(p: FullPart & { paragraphs: string[] }): void {
  editing.value = {
    part: p.part,
    kind: p.kind,
    defaultHtml: paragraphsToHtml(p.paragraphs),
  };
  editShow.value = true;
}

function dropEdit(part: number): void {
  const next = { ...edits.value };
  delete next[part];
  edits.value = next;
}

function onSaved(part: number, html: string): void {
  if (html) edits.value = { ...edits.value, [part]: html };
  else dropEdit(part);
}

function onReset(part: number): void {
  dropEdit(part);
}
</script>

<style scoped>
.page { width: 100%; }
.topbar { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 12px; }
.title-wrap { flex: 1; min-width: 0; }
.title { margin: 0; font-size: var(--fs-title); font-weight: 800; color: var(--c-text); }
.sub { margin: 2px 0 0; font-size: 12.5px; color: var(--c-text-2); }
.add-tool {
  flex: none; min-height: 34px; padding: 0 14px;
  border: 1px solid var(--c-primary); border-radius: var(--r-pill);
  background: #fff; color: var(--c-primary-strong);
  font: inherit; font-size: 12.5px; font-weight: 700; cursor: pointer;
  transition: background var(--dur-1) var(--ease-out), color var(--dur-1) var(--ease-out);
}
.add-tool:hover:not(:disabled) { background: var(--c-primary-soft); }
.add-tool.on { background: var(--c-primary-strong); border-color: var(--c-primary-strong); color: #fff; }
.add-tool.on:hover { background: #166534; }
.add-tool:disabled { opacity: 0.5; cursor: default; }

.card {
  max-width: 760px; margin: 0 auto 14px;
  background: var(--c-card); border: 1px solid var(--c-line);
  border-radius: var(--r-card); box-shadow: var(--shadow-1);
  padding: 22px 24px;
}
.part-h {
  display: flex; align-items: baseline; gap: 8px;
  margin: 0 0 14px; padding-bottom: 12px; border-bottom: 1px solid var(--c-line);
}
.part-h b { font-size: 13px; color: var(--c-primary-strong); }
.part-h span { font-size: 12px; color: var(--c-text-2); }
.edit {
  margin-left: auto; min-height: 32px; padding: 0 12px;
  border: 1px solid var(--c-line-strong); border-radius: var(--r-pill);
  background: #fff; color: var(--c-primary-strong);
  font-size: 12px; font-weight: 700; font-family: inherit; cursor: pointer;
}
.edit:hover { border-color: var(--c-primary); background: var(--c-primary-soft); }
.hint { max-width: 760px; margin: 0 auto; color: var(--c-text-3); font-size: 12.5px; text-align: center; }
@media (max-width: 767px) {
  .card { padding: 16px 14px; }
}
</style>
