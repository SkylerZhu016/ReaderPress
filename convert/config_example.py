# config_example.py — 翻译 API 配置模板
# 使用方法：复制此文件，删除 _example 后缀，重命名为 config.py
# 然后在 config.py 中填入你的真实 API 信息
# config.py 已被 .gitignore 忽略，不会提交到仓库

API_CONFIG = {
    "gemini": {
        "api_key": "your_key_here",
        "base_url": "https://your-api-endpoint/v1",
        "model": "gemini-2.5-flash",
    },
    "deepseek": {
        "api_key": "your_key_here",
        "base_url": "https://your-api-endpoint/v1",
        "model": "deepseek-chat",
    },
    "claude": {
        "api_key": "your_key_here",
        "base_url": "https://your-api-endpoint/v1",
        "model": "claude-sonnet-4-20250514",
    },
}
