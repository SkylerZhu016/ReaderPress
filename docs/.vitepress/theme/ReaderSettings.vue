<script setup>
import { ref, onMounted, onUnmounted, watch, computed } from 'vue'
import { useData } from 'vitepress'

const { lang } = useData()
const isEn = computed(() => lang.value === 'en')

const isOpen = ref(false)
const settingsEl = ref(null)

// 字号等级：0=小, 1=默认, 2=大, 3=特大
const fontSizeLevel = ref(1)
const fontSizeValues = ['0.95rem', '1.125rem', '1.25rem', '1.4rem']
const fontSizeLabelsZh = ['小', '标准', '大', '特大']
const fontSizeLabelsEn = ['S', 'M', 'L', 'XL']
const fontSizeLabels = computed(() => isEn.value ? fontSizeLabelsEn : fontSizeLabelsZh)

// 字体：serif (默认) 或 sans-serif
const useSerif = ref(true)

const serifStack = "'Playfair Display', 'Noto Serif SC', 'Georgia', 'Times New Roman', serif"
const sansStack = "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Microsoft YaHei', 'PingFang SC', system-ui, sans-serif"

function applySettings() {
  const root = document.documentElement
  root.style.setProperty('--vp-doc-font-size', fontSizeValues[fontSizeLevel.value])
  root.style.setProperty('--vp-font-family-base', useSerif.value ? serifStack : sansStack)
}

function saveSettings() {
  localStorage.setItem('reader_settings', JSON.stringify({
    fontSizeLevel: fontSizeLevel.value,
    useSerif: useSerif.value
  }))
}

function loadSettings() {
  try {
    const saved = localStorage.getItem('reader_settings')
    if (saved) {
      const data = JSON.parse(saved)
      if (typeof data.fontSizeLevel === 'number') fontSizeLevel.value = data.fontSizeLevel
      if (typeof data.useSerif === 'boolean') useSerif.value = data.useSerif
    }
  } catch (e) { /* ignore */ }
}

function decreaseFont() {
  if (fontSizeLevel.value > 0) fontSizeLevel.value--
}

function increaseFont() {
  if (fontSizeLevel.value < fontSizeValues.length - 1) fontSizeLevel.value++
}

function toggleFont() {
  useSerif.value = !useSerif.value
}

watch([fontSizeLevel, useSerif], () => {
  applySettings()
  saveSettings()
})

onMounted(() => {
  loadSettings()
  applySettings()
  document.addEventListener('mousedown', handleClickOutside)
})

onUnmounted(() => {
  document.removeEventListener('mousedown', handleClickOutside)
})

function handleClickOutside(e) {
  if (isOpen.value && settingsEl.value && !settingsEl.value.contains(e.target)) {
    isOpen.value = false
  }
}
</script>

<template>
  <div class="reader-settings" ref="settingsEl">
    <button class="settings-toggle" @click="isOpen = !isOpen" :title="isOpen ? (isEn ? 'Close' : '关闭设置') : (isEn ? 'Reading Settings' : '阅读设置')">
      Aa
    </button>
    <Transition name="settings-fade">
      <div v-if="isOpen" class="settings-panel">
        <div class="setting-row">
          <span class="setting-label">{{ isEn ? 'Size' : '字号' }}</span>
          <div class="font-size-controls">
            <button @click="decreaseFont" :disabled="fontSizeLevel <= 0">A-</button>
            <span class="size-indicator">{{ fontSizeLabels[fontSizeLevel] }}</span>
            <button @click="increaseFont" :disabled="fontSizeLevel >= fontSizeValues.length - 1">A+</button>
          </div>
        </div>
        <div class="setting-row">
          <span class="setting-label">{{ isEn ? 'Font' : '字体' }}</span>
          <button class="font-toggle" @click="toggleFont">
            {{ useSerif ? (isEn ? 'Serif' : '衬线体') : (isEn ? 'Sans' : '无衬线') }}
          </button>
        </div>
      </div>
    </Transition>
  </div>
</template>

<style scoped>
.reader-settings {
  position: fixed;
  bottom: 2rem;
  right: 2rem;
  z-index: 100;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
}

.settings-toggle {
  width: 44px;
  height: 44px;
  border-radius: 50%;
  border: 1px solid var(--vp-c-divider);
  background: var(--vp-c-bg);
  color: var(--vp-c-text-1);
  font-size: 16px;
  font-weight: 700;
  cursor: pointer;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
  transition: background-color 0.2s ease, border-color 0.2s ease;
}

.settings-toggle:hover {
  border-color: var(--vp-c-brand-1);
  color: var(--vp-c-brand-1);
}

.settings-panel {
  position: absolute;
  bottom: 56px;
  right: 0;
  width: 200px;
  padding: 12px 16px;
  background: var(--vp-c-bg-elv);
  border: 1px solid var(--vp-c-divider);
  border-radius: 12px;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.12);
}

.setting-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 6px 0;
}

.setting-row + .setting-row {
  border-top: 1px solid var(--vp-c-divider);
  margin-top: 6px;
  padding-top: 12px;
}

.setting-label {
  font-size: 13px;
  color: var(--vp-c-text-2);
  flex-shrink: 0;
}

.font-size-controls {
  display: flex;
  align-items: center;
  gap: 6px;
}

.font-size-controls button,
.font-toggle {
  padding: 4px 10px;
  border: 1px solid var(--vp-c-divider);
  border-radius: 6px;
  background: var(--vp-c-bg);
  color: var(--vp-c-text-1);
  font-size: 13px;
  cursor: pointer;
  transition: border-color 0.2s ease, color 0.2s ease;
}

.font-size-controls button:hover,
.font-toggle:hover {
  border-color: var(--vp-c-brand-1);
  color: var(--vp-c-brand-1);
}

.font-size-controls button:disabled {
  opacity: 0.35;
  cursor: not-allowed;
}

.size-indicator {
  font-size: 12px;
  color: var(--vp-c-text-2);
  min-width: 28px;
  text-align: center;
}

/* Transition */
.settings-fade-enter-active,
.settings-fade-leave-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
}
.settings-fade-enter-from,
.settings-fade-leave-to {
  opacity: 0;
  transform: translateY(8px);
}
</style>
