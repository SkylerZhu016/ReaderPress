// Use theme-without-fonts to avoid bundling Inter,
// since we import Noto Serif SC + Playfair Display via Google Fonts
import DefaultTheme from 'vitepress/theme-without-fonts'
import Layout from './Layout.vue'
import ChapterStatus from './ChapterStatus.vue'
import LanguageGate from './LanguageGate.vue'
import './style.css'

export default {
  extends: DefaultTheme,
  Layout,
  enhanceApp({ app }) {
    app.component('ChapterStatus', ChapterStatus)
    app.component('LanguageGate', LanguageGate)
  }
}
