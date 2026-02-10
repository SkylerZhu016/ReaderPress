import { defineConfig } from 'vitepress'
import fs from 'fs'
import path from 'path'
import { fileURLToPath } from 'url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))

function scanSidebar(dir, prefix) {
  const full = path.resolve(__dirname, '..', dir)
  if (!fs.existsSync(full)) return []
  
  return fs.readdirSync(full)
    .filter(f => /^chapter-(\d+)\.md$/.test(f))
    .sort((a, b) => {
      const na = parseInt(a.match(/chapter-(\d+)\.md$/)[1])
      const nb = parseInt(b.match(/chapter-(\d+)\.md$/)[1])
      return na - nb
    })
    .map(f => {
      const num = f.match(/chapter-(\d+)\.md$/)[1]
      const raw = fs.readFileSync(path.join(full, f), 'utf-8')
      const lines = raw.split('\n').slice(0, 10)
      const match = lines.find(l => /^title:\s*"/.test(l))
      let title = `Chapter ${num}`
      if (match) {
        title = match.replace(/^title:\s*"(.+)"\s*$/, '$1')
        title = `${num}. ${title}`
      }
      return { text: title, link: `${prefix}/chapters/chapter-${num}` }
    })
}

export default defineConfig({
  title: 'My Novel',
  titleTemplate: ':title | My Novel',

  head: [
    ['link', { rel: 'icon', href: '/favicon.png', type: 'image/png' }],
    ['link', { rel: 'preconnect', href: 'https://fonts.googleapis.com' }],
    ['link', { rel: 'preconnect', href: 'https://fonts.gstatic.com', crossorigin: '' }],
    ['meta', { name: 'theme-color', content: '#9a6b34' }],
  ],

  themeConfig: {
    logo: '/favicon.png',

    footer: {
      message: 'Built with <a href="https://vitepress.dev/" target="_blank">VitePress</a>',
      copyright: '© [Author Name]',
    },

    nav: [
      { text: '首页', link: '/' },
      { text: '继续阅读', link: '/chapters/chapter-0' },
    ],

    sidebar: {
      '/chapters/': [
        {
          text: '小说正文',
          items: scanSidebar('chapters', '')
        }
      ],
    },

    outline: { label: '本页目录' },
    docFooter: { prev: '上一页', next: '下一页' },
    darkModeSwitchLabel: '主题',
    lightModeSwitchTitle: '切换到浅色模式',
    darkModeSwitchTitle: '切换到深色模式',
    sidebarMenuLabel: '菜单',
    returnToTopLabel: '返回顶部',
    langMenuLabel: '切换语言',
  },
})
