<script setup>
import { useData } from 'vitepress'
const { frontmatter, lang } = useData()

const messages = {
  'zh-CN': {
    inprogress: '本章尚未完结，敬请期待后续更新……',
    finished: '— 本章完 —'
  },
  'en': {
    inprogress: 'This chapter is still in progress. Stay tuned for updates…',
    finished: '— End of Chapter —'
  }
}

function getMessage() {
  const status = frontmatter.value.status
  if (!status) return null
  const locale = messages[lang.value] || messages['en']
  return locale[status] || null
}
</script>

<template>
  <div v-if="getMessage()" class="chapter-status" :class="frontmatter.status">
    <p>{{ getMessage() }}</p>
  </div>
</template>

<style scoped>
.chapter-status {
  margin-top: 3rem;
  padding: 1.5rem 2rem;
  text-align: center;
  border-radius: 8px;
  font-family: 'Noto Serif SC', 'Playfair Display', serif;
  font-style: italic;
  letter-spacing: 0.05em;
}

.chapter-status.finished {
  color: var(--vp-c-text-2);
  border-top: 1px solid var(--vp-c-divider);
}

.chapter-status.inprogress {
  color: var(--vp-c-brand-1);
  background: var(--vp-c-brand-soft);
  border: 1px dashed var(--vp-c-brand-1);
}
</style>
