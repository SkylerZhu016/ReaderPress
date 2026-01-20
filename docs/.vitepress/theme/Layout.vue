<script setup>
import DefaultTheme from 'vitepress/theme-without-fonts'
import ReaderSettings from './ReaderSettings.vue'
import { useRouter, useRoute } from 'vitepress'
import { onMounted, ref, nextTick, computed } from 'vue'

// ============================================================
// 1. View Transition API — 路由切换时淡入淡出
// ============================================================
const router = useRouter()

onMounted(() => {
  const originalGo = router.go

  router.go = async (href) => {
    if (
      typeof document !== 'undefined' &&
      'startViewTransition' in document &&
      window.matchMedia('(prefers-reduced-motion: no-preference)').matches
    ) {
      await document.startViewTransition(() => originalGo(href)).finished
    } else {
      await originalGo(href)
    }
  }
})

// ============================================================
// 2. 阅读进度记忆 — 中英文共享进度
//    map 结构: { "/chapters/chapter-3": 1500, "__last": "/chapters/chapter-3" }
//    切换语言时自动转换到对应语言的同一章节
// ============================================================
const PROGRESS_KEY = 'reader_progress'

function isChapterPath(path) {
  return (path || '').includes('/chapters/')
}

function isEnPath(path) {
  return (path || '').startsWith('/en')
}

function getProgressMap() {
  try { return JSON.parse(localStorage.getItem(PROGRESS_KEY) || '{}') } catch { return {} }
}

function saveCurrentScroll() {
  const path = router.route.path
  if (!path || !isChapterPath(path)) return
  if (path.includes('_beforelang')) return
  const map = getProgressMap()
  map[path] = window.scrollY
  map.__last = path
  localStorage.setItem(PROGRESS_KEY, JSON.stringify(map))
}

function restoreScroll(path) {
  if (!isChapterPath(path)) return
  const map = getProgressMap()
  const y = map[path]
  if (y > 0) {
    nextTick(() => window.scrollTo(0, y))
    setTimeout(() => window.scrollTo({ top: y, behavior: 'auto' }), 100)
  }
}

function getLastChapterPath() {
  const map = getProgressMap()
  return map.__last || null
}

// 将路径转换为目标语言的路径
function convertPathToTargetLanguage(path, targetIsEn) {
  if (!path) return null
  const isEn = isEnPath(path)
  if (isEn === targetIsEn) return path // 已经是目标语言
  
  if (targetIsEn) {
    // 中文转英文：/chapters/xxx -> /en/chapters/xxx
    return '/en' + path
  } else {
    // 英文转中文：/en/chapters/xxx -> /chapters/xxx
    return path.replace(/^\/en/, '')
  }
}

// ============================================================
// 2b. 动态更新导航栏"继续阅读"链接
// ============================================================
function updateNavLink() {
  const isEn = window.location.pathname.startsWith('/en')
  const lastPath = getLastChapterPath()
  if (!lastPath) return

  // 将保存的路径转换为当前语言的路径
  const targetPath = convertPathToTargetLanguage(lastPath, isEn)

  nextTick(() => {
    const navLinks = document.querySelectorAll('.VPNavBarMenu a, .VPNavScreenMenu a')
    navLinks.forEach(a => {
      if (a.getAttribute('href') && a.getAttribute('href').includes('/chapters/')) {
        a.setAttribute('href', targetPath)
        if (!a._progressPatched) {
          a._progressPatched = true
          a.addEventListener('click', (e) => {
            e.preventDefault()
            e.stopPropagation()
            const currentIsEn = window.location.pathname.startsWith('/en')
            const savedPath = getLastChapterPath()
            const target = convertPathToTargetLanguage(savedPath, currentIsEn)
            router.go(target || targetPath)
          }, true)
        }
      }
    })
  })
}

// ============================================================
// 2c. 切换语言时：跳转到对应语言的同一章节
// ============================================================
function isLanguageSwitch(from, to) {
  return isEnPath(from) !== isEnPath(to)
}

function getLanguageSwitchTarget(to) {
  const lastPath = getLastChapterPath()
  if (!lastPath) return null
  
  // 将保存的路径转换为目标语言的路径
  const targetIsEn = isEnPath(to)
  return convertPathToTargetLanguage(lastPath, targetIsEn)
}

// ============================================================
// 2d. 提示弹窗（退出章节时）
// ============================================================
const showModal = ref(false)
const modalText = ref('')
const dontShowAgain = ref(false)

function maybeShowModal(fromPath) {
  if (!isChapterPath(fromPath)) return
  if (localStorage.getItem('reader_toast_dismissed') === '1') return

  const isEn = isEnPath(fromPath)
  modalText.value = isEn
    ? 'Progress saved. You can click "Continue Reading" in the top bar to resume next time.'
    : '进度已保存。下次可以点击右上角的「继续阅读」按钮恢复阅读。'
  showModal.value = true
}

function closeModal() {
  if (dontShowAgain.value) {
    localStorage.setItem('reader_toast_dismissed', '1')
  }
  showModal.value = false
}

// ============================================================
// 2e. 语言门控 — 侧边栏链接动态切换
//     未选择语言时：chapter-1 -> chapter-1_beforelang
//     已选择语言后：保持 chapter-1
// ============================================================
const GATE_KEY = 'reader_language_gate'

function getGateState() {
  try { return JSON.parse(localStorage.getItem(GATE_KEY) || '{}') } catch { return {} }
}

function updateSidebarLinks() {
  const gate = getGateState()
  const hasChosen = !!gate.chosen

  nextTick(() => {
    // Find all sidebar and nav links that point to chapter-1
    const allLinks = document.querySelectorAll(
      '.VPSidebar a, .VPNavBarMenu a, .VPNavScreenMenu a'
    )
    allLinks.forEach(a => {
      const href = a.getAttribute('href')
      if (!href) return

      if (hasChosen) {
        // Chosen: swap beforelang -> chapter-1
        if (href.includes('chapter-1_beforelang')) {
          a.setAttribute('href', href.replace('chapter-1_beforelang', 'chapter-1'))
        }
      } else {
        // Not chosen: swap chapter-1 -> beforelang
        // But only for chapter-1, not chapter-10, chapter-11, etc.
        if (/chapter-1(?!\d|_)/.test(href) && !href.includes('beforelang')) {
          a.setAttribute('href', href.replace('chapter-1', 'chapter-1_beforelang'))
        }
      }
    })
  })
}

// ============================================================
// 2f. 默认语言 — 首次访问首页时自动跳转到已选择的语言
// ============================================================
function maybeRedirectToChosenLanguage() {
  const gate = getGateState()
  if (!gate.chosen || !gate.lang) return

  const path = window.location.pathname
  // Only redirect if on the root home page (not already in /en/)
  if (path === '/' && gate.lang === 'en') {
    _redirecting = true
    setTimeout(() => router.go('/en/'), 0)
  }
}

// ============================================================
// 2g. 挂载钩子
// ============================================================
let scrollTimer = null
let _redirecting = false

onMounted(() => {
  router.onBeforeRouteChange = (to) => {
    if (_redirecting) {
      _redirecting = false
      return
    }

    saveCurrentScroll()
    const from = router.route.path

    // Skip language-switch intercept when leaving a _beforelang page:
    // the LanguageGate has already set the correct target path.
    if (isLanguageSwitch(from, to) && isChapterPath(from) && !from.includes('_beforelang')) {
      const target = getLanguageSwitchTarget(to)
      if (target) {
        _redirecting = true
        setTimeout(() => router.go(target), 0)
        return false
      }
    }

    maybeShowModal(from)
  }

  router.onAfterRouteChange = (to) => {
    restoreScroll(to)
    updateNavLink()
    updateSidebarLinks()
  }

  window.addEventListener('scroll', () => {
    clearTimeout(scrollTimer)
    scrollTimer = setTimeout(saveCurrentScroll, 800)
  }, { passive: true })

  window.addEventListener('beforeunload', saveCurrentScroll)

  restoreScroll(router.route.path)
  updateNavLink()
  updateSidebarLinks()
  maybeRedirectToChosenLanguage()
})

// ============================================================
// 3. 404 — 响应式中英文，基于 useRoute().path
// ============================================================
const route = useRoute()
const isEn404 = computed(() => route.path.startsWith('/en'))

const notFoundHomeLink = computed(() => isEn404.value ? '/en/' : '/')
const notFoundTitle = computed(() => isEn404.value ? 'Page Not Found' : '页面未找到')
const notFoundQuote = computed(() => isEn404.value ? 'This is a wasteland without words.\nThe author is working hard to fix it.' : '这里是没有文字的荒原。\n作者正在努力修补。')
const notFoundButtonText = computed(() => isEn404.value ? 'Go Home' : '返回首页')
</script>

<template>
  <DefaultTheme.Layout>
    <template #not-found>
      <div class="not-found-content">
        <p class="code">404</p>
        <h1 class="title">{{ notFoundTitle }}</h1>
        <blockquote class="quote">{{ notFoundQuote }}</blockquote>
        <div class="action">
          <a class="link" :href="notFoundHomeLink" aria-label="go to home">{{ notFoundButtonText }}</a>
        </div>
      </div>
    </template>
  </DefaultTheme.Layout>
  <ReaderSettings />

  <!-- 退出章节时的提示弹窗 -->
  <Transition name="modal-fade">
    <div v-if="showModal" class="modal-overlay" @click.self="closeModal">
      <div class="modal-box">
        <p class="modal-text">{{ modalText }}</p>
        <label class="modal-checkbox">
          <input type="checkbox" v-model="dontShowAgain" />
          <span>{{ isEnPath(router.route.path) ? "Don't show again" : '不再提示' }}</span>
        </label>
        <button class="modal-btn" @click="closeModal">OK</button>
      </div>
    </div>
  </Transition>
</template>

<style scoped>
/* 404 page */
.not-found-content {
  padding: 64px 24px 96px;
  text-align: center;
}

.not-found-content .code {
  font-size: 64px;
  font-weight: 900;
  line-height: 1;
  background: var(--vp-home-hero-name-background);
  -webkit-background-clip: text;
  background-clip: text;
  -webkit-text-fill-color: transparent;
}

.not-found-content .title {
  padding-top: 12px;
  font-size: 20px;
  font-weight: 700;
  letter-spacing: 0.02em;
  line-height: 1.4;
  color: var(--vp-c-text-1);
}

.not-found-content .quote {
  margin: 24px auto 32px;
  max-width: 280px;
  font-family: 'Noto Serif SC', 'Playfair Display', serif;
  font-style: italic;
  font-size: 14px;
  color: var(--vp-c-text-2);
  border-left: 2px solid var(--vp-c-brand-1);
  padding-left: 12px;
  white-space: pre-wrap;
}

.not-found-content .link {
  display: inline-block;
  padding: 8px 24px;
  border: 1px solid var(--vp-c-brand-1);
  border-radius: 8px;
  font-size: 14px;
  font-weight: 500;
  color: var(--vp-c-brand-1);
  transition: background-color 0.25s ease, color 0.25s ease;
  text-decoration: none;
}

.not-found-content .link:hover {
  background: var(--vp-c-brand-1);
  color: var(--vp-c-bg);
}

/* 提示弹窗 */
.modal-overlay {
  position: fixed;
  inset: 0;
  z-index: 300;
  background: rgba(0, 0, 0, 0.4);
  display: flex;
  align-items: center;
  justify-content: center;
}

.modal-box {
  background: var(--vp-c-bg-elv);
  border: 1px solid var(--vp-c-divider);
  border-radius: 12px;
  padding: 24px 28px;
  max-width: 380px;
  width: 90%;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.2);
  text-align: center;
}

.modal-text {
  font-size: 14px;
  line-height: 1.7;
  color: var(--vp-c-text-1);
  margin-bottom: 16px;
  text-indent: 0;
}

.modal-checkbox {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  font-size: 13px;
  color: var(--vp-c-text-2);
  margin-bottom: 16px;
  cursor: pointer;
}

.modal-checkbox input {
  cursor: pointer;
}

.modal-btn {
  padding: 6px 28px;
  border: 1px solid var(--vp-c-brand-1);
  border-radius: 8px;
  background: var(--vp-c-brand-1);
  color: var(--vp-c-bg);
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  transition: opacity 0.2s ease;
}

.modal-btn:hover {
  opacity: 0.85;
}

.modal-fade-enter-active,
.modal-fade-leave-active {
  transition: opacity 0.25s ease;
}
.modal-fade-enter-from,
.modal-fade-leave-to {
  opacity: 0;
}
</style>
