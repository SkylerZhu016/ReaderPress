<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vitepress'

const GATE_KEY = 'reader_language_gate'
const PROGRESS_KEY = 'reader_progress'

const router = useRouter()
const chosen = ref(false)

function isEnPath(path) {
  return (path || '').startsWith('/en')
}

function getGateState() {
  try { return JSON.parse(localStorage.getItem(GATE_KEY) || '{}') } catch { return {} }
}

function chooseLanguage(lang) {
  // Save gate state with chosen language
  const gate = { chosen: true, lang }
  localStorage.setItem(GATE_KEY, JSON.stringify(gate))

  // Save progress: set __last to the full chapter-1 of the chosen language
  const map = (() => {
    try { return JSON.parse(localStorage.getItem(PROGRESS_KEY) || '{}') } catch { return {} }
  })()
  const targetPath = lang === 'en' ? '/en/chapters/chapter-1' : '/chapters/chapter-1'
  map.__last = targetPath
  localStorage.setItem(PROGRESS_KEY, JSON.stringify(map))

  // Navigate to the full chapter-1 in the chosen language
  router.go(targetPath)
}

onMounted(() => {
  const gate = getGateState()
  chosen.value = !!gate.chosen
})
</script>

<template>
  <div id="language-gate" class="language-gate">
    <div v-if="!chosen" class="gate-choices">
      <span class="gate-links">
        <a href="#" @click.prevent="chooseLanguage('zh')">【简体中文】</a><br><br>
        <a href="#" @click.prevent="chooseLanguage('en')">【English】</a>
      </span>
    </div>
    <div v-else class="gate-chosen-indicator">
      <span v-if="isEnPath(router.route.path)">[ Language Selected ]<br>[ Clear Site Data to Select Again ]</span>
      <span v-else>【语言已选择】<br>【清除站点数据以重选】</span>
    </div>
  </div>
</template>

<style scoped>
.language-gate {
  text-align: center;
  margin: 2.5em 0;
  padding: 1.5em;
  border-top: 2px solid var(--vp-c-danger-1);
  border-bottom: 2px solid var(--vp-c-danger-1);
  background-color: rgba(255, 77, 0, 0.05);
}

.gate-links {
  font-size: 1.3em;
  font-weight: bold;
  line-height: 1.6;
}

.gate-links a {
  color: var(--vp-c-danger-1);
  text-decoration: none;
}

.gate-chosen-indicator {
  font-size: 1.3em;
  font-weight: bold;
  color: var(--vp-c-danger-1);
  opacity: 0.6;
}
</style>
