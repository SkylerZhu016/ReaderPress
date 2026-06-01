# ReaderPress

基于 [VitePress](https://vitepress.dev/) 的小说发布站点模板，支持**中英双语**、**阅读进度跟踪**、**字体/字号自定义**等读者功能。

## 特性

- 📖 **沉浸式阅读体验** — 衬线字体优化、段落缩进、暖色调日间/靛蓝夜间模式
- 🌏 **中英双语** — 基于 VitePress locales 的完整双语架构，自动切换
- 📍 **阅读进度记忆** — 自动保存阅读位置，跨语言同步（同一章节自动映射）
- 🔤 **字体控制** — 衬线/无衬线切换，四级字号调节
- 🚪 **语言门控** — 首次访问选择语言，后续自动跳转
- 🔧 **工具链集成** — DOCX → Markdown 转换 → AI 翻译 → 同步 → 构建 完整流水线

## 快速开始

```bash
# 安装依赖
npm install

# 启动开发服务器
npm run docs:dev

# 构建静态站点
npm run docs:build
```

## 项目结构

```
ReaderPress/
├── docs/                          # VitePress 站点
│   ├── .vitepress/
│   │   ├── config.mjs             # 站点配置（导航、侧边栏、多语言）
│   │   └── theme/                 # 自定义主题
│   │       ├── Layout.vue         # 布局组件（阅读进度、语言切换）
│   │       ├── ChapterStatus.vue  # 章节状态标记
│   │       ├── ReaderSettings.vue # 阅读设置面板
│   │       ├── LanguageGate.vue   # 语言选择门控
│   │       ├── index.js           # 主题入口
│   │       └── style.css          # 全局样式
│   ├── chapters/                  # 中文章节
│   │   ├── chapter-0.md
│   │   └── chapter-1.md
│   ├── en/                        # 英文版
│   │   ├── index.md
│   │   └── chapters/
│   ├── index.md                   # 首页
│   └── public/                    # 静态资源
├── convert/                       # 内容工具链
│   ├── docx_to_md.py              # DOCX → Markdown
│   ├── translate.py               # AI 翻译（Gemini/DeepSeek/Claude）
│   ├── sync_chapters.py           # 章节同步
│   ├── run_pipeline.py            # 统一入口
│   └── config_example.py          # API 配置模板
├── package.json
├── LICENSE                        # MIT
└── README.md
```

## 配置

### 站点配置

编辑 `docs/.vitepress/config.mjs`：
- 替换 `your-domain.com` 为你的实际域名
- 替换 `[Author Name]` 为你的名称
- 修改标题、描述、导航栏等

### 工具链配置

复制并编辑 API 配置：

```bash
cp convert/config_example.py convert/config.py
# 编辑 convert/config.py 填入你的 API 密钥
```

详细用法参见 [convert/README.md](./convert/README.md)。

## 部署

构建后生成静态文件：

```bash
npm run docs:build
```

输出目录：`docs/.vitepress/dist/`

可直接部署到 GitHub Pages、Netlify、Vercel、Cloudflare Pages 等。

## 开源协议

本项目基于 [MIT License](./LICENSE) 开源，与 VitePress 相同。
