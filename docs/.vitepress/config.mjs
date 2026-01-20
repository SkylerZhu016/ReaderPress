import { defineConfig } from 'vitepress'

// https://vitepress.dev/reference/site-config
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
  },
})
