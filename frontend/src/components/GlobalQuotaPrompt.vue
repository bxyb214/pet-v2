<template>
  <!-- 无可见内容：只负责注册全局「额度已用完」对话框 -->
  <span hidden aria-hidden="true" />
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted } from "vue";
import { useDialog } from "naive-ui";
import { useRouter } from "vue-router";
import { setQuotaPromptHandler } from "../core/quotaPrompt";

const dialog = useDialog();
const router = useRouter();
let open = false;

function reset(): void {
  open = false;
}

function show(): void {
  if (open) return;
  open = true;
  dialog.warning({
    title: "AI 额度已用完",
    content:
      "付费 AI 功能（跟读评分、实时对话、AI 造句）已暂停；单词、阅读、听力、题库等免费功能不受影响。可在「管理 · AI 计费」查看用量明细。",
    positiveText: "查看 AI 计费",
    negativeText: "知道了",
    onPositiveClick: () => {
      reset();
      void router.push("/manage");
    },
    onNegativeClick: reset,
    onMaskClick: reset,
    onClose: reset,
  });
}

onMounted(() => setQuotaPromptHandler(show));
onBeforeUnmount(() => setQuotaPromptHandler(null));
</script>
