<template>
  <div class="chat-input-wrap">
    <div class="chat-input-bar">
      <textarea
        v-model="text"
        class="chat-textarea"
        :disabled="disabled"
        rows="1"
        @keydown.enter.exact.prevent="handleSend"
      ></textarea>
      <!-- 轮换操作提示：覆盖层 + 淡入淡出（输入内容后自动隐藏） -->
      <div class="hint-overlay">
        <Transition name="hint-fade" mode="out-in">
          <span v-if="!text" :key="hintIndex" class="hint-text">{{ placeholder }}</span>
        </Transition>
      </div>
      <div class="input-side">
        <select v-model="model" class="model-select" :disabled="disabled" title="模型">
          <option value="fast">DeepSeek-V4-Flash</option>
          <option value="reason">DeepSeek-V4-Pro</option>
        </select>
        <button v-if="streaming" class="btn-stop" title="停止生成" @click="$emit('stop')">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="6" width="12" height="12" rx="2"/></svg>
        </button>
        <button v-else class="btn-send" :disabled="disabled || !text.trim()" @click="handleSend">
          ➤
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'

const props = defineProps({
  disabled: { type: Boolean, default: false },
  streaming: { type: Boolean, default: false },
})

const emit = defineEmits(['send', 'stop'])

const text = ref('')
const model = ref('fast')

// 轮换占位提示：几条操作引导，每 3 秒切换（输入内容后占位符自动隐藏）
const HINTS = [
  '向 AI 助手提问热点问题，例如「今天微博最热的话题是什么？」',
  '帮你分析趋势、识别上升话题，试试「帮我分析今天的整体热点」',
  '创作选题？试试「今天有什么值得写的热点」',
  '试试「生成热点关键词图表」或「把热点导出成 Excel」',
  '想推送速报？试试「把今天的速报推送到飞书」',
  '操作提示：Enter 发送，Shift+Enter 换行',
]
const hintIndex = ref(0)
const placeholder = computed(() => HINTS[hintIndex.value])
let hintTimer = null

onMounted(() => {
  hintTimer = setInterval(() => {
    hintIndex.value = (hintIndex.value + 1) % HINTS.length
  }, 8000) // 8 秒一换，配合淡入淡出
})
onBeforeUnmount(() => clearInterval(hintTimer))

function handleSend() {
  const t = text.value.trim()
  if (!t || props.disabled) return
  emit('send', t, model.value)
  text.value = ''
}
</script>

<style scoped>
.chat-input-wrap {
  /* 悬浮在消息列上方：绝对定位贴底，叠在滚动区之上 */
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 5;
  background: transparent;
  max-width: 980px;
  margin: 0 auto;
  width: 100%;
  box-sizing: border-box;
  padding: 16px 28px 20px;
}
/* 统一圆角容器：框住 textarea + 模型切换 + 发送/停止按钮 */
.chat-input-bar {
  position: relative; /* 提示覆盖层定位参照 */
  display: flex;
  gap: 10px;
  align-items: flex-end;
  border: 1px solid var(--border-color);
  border-radius: 20px;
  background: var(--bg-secondary);
  padding: 8px 12px 12px 18px; /* 顶部内边距减小 → 文字贴近顶部 */
  box-shadow: var(--shadow-card);
  transition: border-color 0.2s, box-shadow 0.2s;
}
/* 轮换提示覆盖层：对齐 textarea 文本起点，淡入淡出 */
.hint-overlay {
  position: absolute;
  left: 22px; /* 盒子 18px + textarea 4px */
  top: 13px;  /* 盒子 8px + textarea 5px */
  right: 130px; /* 避开右侧模型 + 按钮区 */
  pointer-events: none;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  text-align: left;
}
.hint-text {
  font-size: 15px;
  line-height: 1.6;
  color: var(--text-muted);
  font-family: inherit;
}
.hint-fade-enter-active,
.hint-fade-leave-active {
  transition: opacity 2s ease;
}
.hint-fade-enter-from,
.hint-fade-leave-to {
  opacity: 0;
}
.chat-input-bar:focus-within {
  border-color: var(--color-accent);
  box-shadow: 0 0 0 3px rgba(79, 124, 255, 0.12);
}
.chat-textarea {
  flex: 1;
  resize: none;
  border: none;
  background: transparent;
  padding: 5px 4px 10px; /* 顶部内边距减小 → 文字贴近输入框顶部 */
  font-size: 15px;
  font-family: inherit;
  line-height: 1.6;
  color: var(--text-primary);
  min-height: 80px; /* 更高（往底部延伸） */
  max-height: 200px;
  outline: none;
}
.chat-textarea:disabled {
  opacity: 0.6;
}
.input-side {
  display: flex;
  gap: 6px;
  align-items: center;
  flex: none;
}
.model-select {
  appearance: none;
  -webkit-appearance: none;
  border: none;
  background-color: transparent;
  /* 自定义下拉箭头（轻量，不突兀） */
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 24 24' fill='none' stroke='%2394a3b8' stroke-width='2.5' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M6 9l6 6 6-6'/%3E%3C/svg%3E");
  background-repeat: no-repeat;
  background-position: right 6px center;
  padding: 6px 24px 6px 8px;
  font-size: 12px;
  color: var(--text-muted);
  cursor: pointer;
  max-width: 150px;
  border-radius: 8px;
  transition: background-color 0.15s;
}
.model-select:hover {
  background-color: var(--bg-node-hover);
}
.btn-send,
.btn-stop {
  border: none;
  color: #fff;
  width: 42px;
  height: 42px;
  border-radius: 21px;
  font-size: 16px;
  cursor: pointer;
  transition: background 0.2s;
  flex: none;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}
.btn-send {
  background: var(--color-accent);
}
.btn-send:hover:not(:disabled) {
  background: var(--color-accent-strong);
}
.btn-send:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.btn-stop {
  background: var(--color-error);
}
.btn-stop:hover {
  opacity: 0.85;
}
</style>
