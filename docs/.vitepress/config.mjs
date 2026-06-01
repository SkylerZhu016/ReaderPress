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

  sitemap: {
    hostname: 'https://your-domain.com'
  },

  head: [
    ['link', { rel: 'icon', href: '/favicon.png', type: 'image/png' }],
    ['link', { rel: 'preconnect', href: 'https://fonts.googleapis.com' }],
    ['link', { rel: 'preconnect', href: 'https://fonts.gstatic.com', crossorigin: '' }],
    ['link', { rel: 'alternate', hreflang: 'zh-CN', href: 'https://your-domain.com/' }],
    ['link', { rel: 'alternate', hreflang: 'en', href: 'https://your-domain.com/en/' }],
    ['link', { rel: 'alternate', hreflang: 'x-default', href: 'https://your-domain.com/' }],
    ['meta', { name: 'theme-color', content: '#9a6b34' }],
    ['meta', { property: 'og:type', content: 'website' }],
    ['meta', { property: 'og:site_name', content: 'My Novel' }],
    ['meta', { property: 'og:description', content: 'A VitePress-based novel project template.' }],
    ['meta', { property: 'og:locale', content: 'zh_CN' }],
    ['meta', { property: 'og:locale:alternate', content: 'en' }],
    ['script', { type: 'application/ld+json' }, JSON.stringify({
      '@context': 'https://schema.org',
      '@type': 'WebSite',
      'name': 'My Novel',
      'alternateName': 'My Novel',
      'url': 'https://your-domain.com'
    })],
  ],

  themeConfig: {
    logo: '/favicon.png',

    footer: {
      message: 'Built with <a href="https://vitepress.dev/" target="_blank">VitePress</a>',
      copyright: '© [Year] [Author Name] — Released under the <a href="https://opensource.org/licenses/MIT" target="_blank">MIT License</a>'
    },
  },

  locales: {
    root: {
      label: '中文',
      lang: 'zh-CN',
      title: 'My Novel',
      description: 'VitePress-powered novel project template.',
      themeConfig: {
        nav: [
          { text: '首页', link: '/' },
          { text: '继续阅读', link: '/chapters/chapter-0' },
          { text: '知识库', link: '/api-examples' }
        ],
        sidebar: {
          '/chapters/': [
            {
              text: '小说正文',
              items: scanSidebar('chapters', '')
            }
          ],
          '/': [
            {
              text: '知识库',
              items: [
                { text: '角色百科', link: '/api-examples' }
              ]
            }
          ]
        },
        outline: { label: '本页目录' },
        docFooter: { prev: '上一页', next: '下一页' },
        darkModeSwitchLabel: '主题',
        lightModeSwitchTitle: '切换到浅色模式',
        darkModeSwitchTitle: '切换到深色模式',
        sidebarMenuLabel: '菜单',
        returnToTopLabel: '返回顶部',
        langMenuLabel: '切换语言',
      }
    },
    en: {
      label: 'English',
      lang: 'en',
      title: 'My Novel',
      description: 'The official site of a VitePress-powered novel project.',
      themeConfig: {
        nav: [
          { text: 'Home', link: '/en/' },
          { text: 'Continue Reading', link: '/en/chapters/chapter-0' },
          { text: 'Knowledge Base', link: '/en/api-examples' }
        ],
        sidebar: {
          '/en/chapters/': [
            {
              text: 'Novel',
              items: scanSidebar('en/chapters', '/en')
            }
          ],
          '/en/': [
            {
              text: 'Wiki',
              items: [
                { text: 'Character Wiki', link: '/en/api-examples' }
              ]
            }
          ]
        },
        outline: { label: 'On this page' },
        docFooter: { prev: 'Previous', next: 'Next' },
      }
    }
  }
})
