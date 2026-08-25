<template>
  <div class="report-card">
    <div class="report-info">
      <span class="report-icon">📄</span>
      <div>
        <div class="report-title">{{ filename }}</div>
        <div v-if="report.total != null" class="report-meta">共 {{ report.total }} 条热点</div>
      </div>
    </div>
    <button class="report-btn" :disabled="downloading" @click="handleDownload">
      {{ downloading ? '下载中…' : '⬇ 下载' }}
    </button>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { downloadReport } from '../../api/ai'

const props = defineProps({
  report: { type: Object, required: true },
})

const downloading = ref(false)
const filename = computed(() => props.report?.filename || 'report.xlsx')

async function handleDownload() {
  downloading.value = true
  try {
    await downloadReport(filename.value)
  } catch (e) {
    alert('下载失败：' + (e.message || e))
  } finally {
    downloading.value = false
  }
}
</script>

<style scoped>
.report-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  border: 1px solid var(--border-color);
  border-radius: 10px;
  background: var(--bg-card);
  padding: 10px 14px;
  max-width: 560px;
}
.report-info {
  display: flex;
  align-items: center;
  gap: 10px;
}
.report-icon {
  font-size: 22px;
}
.report-title {
  font-weight: 600;
  font-size: 13px;
  color: var(--text-primary);
  word-break: break-all;
}
.report-meta {
  font-size: 12px;
  color: var(--text-muted);
}
.report-btn {
  border: none;
  background: var(--color-accent);
  color: #fff;
  font-size: 13px;
  padding: 6px 14px;
  border-radius: 14px;
  cursor: pointer;
  transition: background 0.2s;
  white-space: nowrap;
}
.report-btn:hover:not(:disabled) {
  background: var(--color-accent-strong);
}
.report-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
</style>
