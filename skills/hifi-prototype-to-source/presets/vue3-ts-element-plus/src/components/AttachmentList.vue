<template>
  <section class="ops-attachment">
    <div class="ops-attachment__head">
      <div class="ops-attachment__title">{{ title }}</div>
      <button
        v-if="showBatchDownload && files.length"
        type="button"
        class="ops-attachment__batch"
        @click="o"
      >
        <AppIcon name="notice/notice-download" /> 批量下载 
      </button>
    </div>
    <div v-if="files.length" class="ops-attachment__list">
      <div v-for="e in files" :key="e" class="ops-attachment__item">
        <span class="ops-attachment__name"><AppIcon name="notice/notice-doc" /> {{ e }}</span>
        <span class="ops-attachment__actions">
          <button type="button" class="ops-attachment__preview" @click="i(e)">
            <AppIcon name="login/login-form-password-visible" /> 在线预览 
          </button>
          <button type="button" class="ops-attachment__download" @click="a(e)">
            <AppIcon name="notice/notice-download" /> 附件下载 
          </button>
        </span>
      </div>
    </div>
    <div v-else class="ops-attachment__empty">暂无附件</div>

    <el-dialog
      v-model="previewOpen"
      class="ops-dialog ap-preview"
      width="min(1240px, 96vw)"
      align-center
      append-to-body
      :close-on-click-modal="false"
    >
      <template #header>
        <div class="ap-preview-head">
          <span class="ap-preview-head__name">{{ previewName }}</span>
        </div>
      </template>
      <div class="ap-preview-stage">
        <div class="ap-preview-empty">当前页面暂无可预览内容。</div>
      </div>
      <template #footer>
        <div class="ap-preview-foot">
          <p class="ap-preview-note">支持分页与缩放；关闭后返回原页面。</p>
          <el-button type="primary" native-type="button" @click="downloadCurrent">下载</el-button>
        </div>
      </template>
    </el-dialog>
  </section>
</template>

<script lang="ts">
export default { __scopeId: 'data-v-3d9cf966' };
</script>

<script setup lang="ts">
import { ref } from 'vue';
import AppIcon from '@/components/AppIcon.vue';
import { xC } from '@/utils/message';

const props = withDefaults(
  defineProps<{ files: string[]; title?: string; showBatchDownload?: boolean }>(),
  { title: '附件', showBatchDownload: false },
);

const previewOpen = ref(false);
const previewName = ref('');

function i(e: string) {
  previewName.value = e;
  previewOpen.value = true;
}
function a(e: string) {
  xC(`已开始下载「${e}」`);
}
function o() {
  props.files.length && xC(`已开始批量下载 ${props.files.length} 个附件`);
}
function downloadCurrent() {
  xC(`已开始下载「${previewName.value}」`);
}
</script>