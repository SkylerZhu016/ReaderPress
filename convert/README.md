# Convert 工作流

## 概述
这是你的小说项目的工具链目录，用于将 DOCX 源文件转换为网页可用的 Markdown，翻译成英文，同步到 VitePress 站点。

## 目录结构
```
convert/
├── run_pipeline.py      # 统一入口（推荐使用）
├── docx_to_md.py         # DOCX → Markdown 转换
├── translate.py          # 中文 → 英文翻译
├── sync_chapters.py      # 章节同步到 docs/
├── config.py             # API 配置文件
├── README.md             # 本文件
├── 翻译流程.md           # 翻译 Prompt 模板
├── glossary.json         # 专有名词表
├── 视觉特效代码库.md     # HTML 特效参考
├── 对话量统计.py         # 对话字数统计（可选）
├── source/               # 源章节 .md
├── output/
│   ├── chapters/         # 中文 MD 章节
│   └── en/chapters/      # 英文 MD 章节
└── temp/                 # 翻译分块缓存
```

## 快速开始

1. **配置 API（仅翻译时需要）**
   直接编辑 `config.py` 填入你的 API 信息。

2. **运行完整流程（转换 + 同步 + 构建）**
   ```bash
   python run_pipeline.py all
   ```

3. **预览站点**
   ```bash
   cd ..
   npm run docs:dev
   ```

## 工作流阶段

### 1. 转换 (Convert)
将 DOCX 源文件转为 Markdown：
```bash
python run_pipeline.py convert
python run_pipeline.py convert --dry-run  # 预览不执行
python run_pipeline.py convert --chapter 5  # 仅转换第5章
```
> **源文件位置**：`C:\path\to\your\docx\source\chapters`

### 2. 翻译 (Translate)
将中文 Markdown 翻译为英文 Markdown（需要 API 配置）：
```bash
python run_pipeline.py translate --model deepseek
python run_pipeline.py translate --model gemini --chapter 1
```

### 3. 同步 (Sync)
将生成的 Markdown 章节文件复制到 VitePress 的 `docs/` 目录：
```bash
python run_pipeline.py sync --diff    # 查看差异
python run_pipeline.py sync --copy    # 复制到 docs/
```

### 4. 构建 (Build)
生成静态站点：
```bash
python run_pipeline.py build
```
该命令等效于在 `reader/` 目录下运行 `npm run docs:build`。

## 配置

### config.py 配置文件
在 `config.py` 中直接填入你的 API 密钥、地址和模型名称：
- `gemini`: `api_key` / `base_url` / `model`
- `deepseek`: `api_key` / `base_url` / `model`
- `claude`: `api_key` / `base_url` / `model`

### 路径配置
所有路径均可通过命令行参数进行覆盖，可以运行以下命令查看默认值及帮助信息：
```bash
python run_pipeline.py --help
```

## 常见操作

### 修改正文后更新网站
运行完整流程：
```bash
python run_pipeline.py all
```

### 仅翻译某一章
```bash
python run_pipeline.py translate --model gemini --chapter 3
```

### 检查哪些章节需要同步
```bash
python run_pipeline.py sync --diff
```

### 重新翻译某一章
删除 `temp/` 下对应的分块缓存文件，然后再次运行翻译命令。

## 安全说明

### HTML 保护
如果 `docs/chapters/` 或 `docs/en/chapters/` 下的 `.md` 文件已包含自定义 HTML 样式（例如 `<span style=...>` 等渲染特效），同步脚本会自动检测并跳过覆盖，改为在同级目录下生成带有 `.draft.md` 后缀的预览文件。
由于 HTML 特效通常为手动打磨添加，此保护机制能防止自动转换流程覆写这些精细的特效样式。

如需强制覆盖，可使用 `--force` 参数（此时终端仍会显示警告提示）。

### 单向同步
本工具链的流程为单向：DOCX 源文件 → Markdown → `docs/`。
流程绝不会进行反向复制。如果直接在 `docs/` 目录下手动修改了 Markdown 文件，请在同步前运行带有 `--diff` 参数的命令进行差异比对检查。

### API 密钥
所有 API 密钥保存在 `config.py` 中。请注意不要在 `config.py` 中提交真实的 API 密钥到公共代码仓库。
