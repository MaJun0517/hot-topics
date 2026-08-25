<template>
  <div class="chat-input-wrap">
    <div class="chat-input-bar">
      <textarea
        v-model="text"
        class="chat-textarea"
        placeholder="输入问题，Enter 发送，Shift+Enter 换行"
        :disabled="disabled"
        rows="1"
        @keydown.enter.exact.prevent="handleSend"
      ></textarea>
      <div class="input-side">
        <select v-model="model" class="model-select" :disabled="disabled">
          <option value="fast">fast</option>
          <option value="reason">reason</option>
        </select>
        <button class="btn-send" :disabled="disabled || !text.trim()" @click="handleSend">
          ➤
        </button>
      </div>
    </div>
    <div v-if="disabled" class="streaming-hint">⏳ AI 思考中…</div>
  </div>
</template>

<script setup>
import { ref } from 'vue'

const props = defineProps({
  disabled: { type: Boolean, default: false },
})

const emit = defineEmits(['send'])

const text = ref('')
const model = ref('fast')

function handleSend() {
  const t = text.value.trim()
  if (!t || props.disabled) return
  emit('send', t, model.value)
  text.value = ''
}
</script>

<style scoped>
.chat-input-wrap {
  border-top: 1px solid var(--border-color);
  background: var(--bg-card);
  padding: 12px 16px;
}
.chat-input-bar {
  display: flex;
  gap: 8px;
  align-items: flex-end;
}
.chat-textarea {
  flex: 1;
  resize: none;
  border: 1px solid var(--border-color);
  border-radius: 12px;
  padding: 10px 12px;
  font-size: 14px;
  font-family: inherit;
  color: var(--text-primary);
  background: var(--bg-secondary);
  min-height: 40px;
  max-height: 140px;
  outline: none;
  transition: border-color 0.2s;
}
.chat-textarea:focus {
  border-color: var(--color-accent);
}
.chat-textarea:disabled {
  opacity: 0.6;
}
.input-side {
  display: flex;
  gap: 8px;
  align-items: center;
}
.model-select {
  border: 1px solid var(--border-color);
  border-radius: 10px;
  padding: 8px 6px;
  font-size: 13px;
  color: var(--text-secondary);
  background: var(--bg-secondary);
}
.btn-send {
  border: none;
  background: var(--color-accent);
  color: #fff;
  width: 40px;
  height: 40px;
  border-radius: 20px;
  font-size: 16px;
  cursor: pointer;
  transition: background 0.2s;
}
.btn-send:hover:not(:disabled) {
  background: var(--color-accent-strong);
}
.btn-send:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.streaming-hint {
  font-size: 12px;
  color: var(--text-muted);
  margin-top: 6px;
}
</style>
