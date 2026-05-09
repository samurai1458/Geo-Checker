# GEO Checker — 电商独立站 AI 搜索引擎优化检测工具

## 简介

GEO Checker 是一款桌面应用，帮助电商独立站运营者检测网站在 **GEO（Generative Engine Optimization，生成式引擎优化）** 方面的不足，并给出具体的优化建议。

随着 ChatGPT、Perplexity、Google AI Overview 等 AI 搜索引擎的兴起，传统 SEO 已不够用——网站需要针对 AI 引擎的引用逻辑进行专项优化。

---

## 功能特性

- **拖拽输入**：将网址从浏览器地址栏直接拖入应用
- **7 大检测维度**：结构化数据、页面元数据、内容质量、权威信号、技术优化、内容新鲜度、引用与链接
- **GEO 综合得分**：0-100 分的可视化评分
- **AI 智能总结**：基于 GPT-4.1 生成个性化优化建议
- **问题卡片**：按严重程度分类，点击展开详细说明和优化方案

---

## 环境要求

- Python 3.11+
- 依赖包：`PyQt6`, `requests`, `beautifulsoup4`, `lxml`, `openai`

## 安装依赖

```bash
pip install PyQt6 requests beautifulsoup4 lxml openai
```

## 配置 API Key

应用使用 OpenAI API 生成智能总结，需要配置环境变量：

```bash
export OPENAI_API_KEY="your-api-key-here"
```

或在 Windows 系统环境变量中设置 `OPENAI_API_KEY`。

## 运行

```bash
python main.py
```

---

## 检测维度说明

| 维度 | 说明 |
|------|------|
| 结构化数据 | 检测 JSON-LD / Schema.org 标记（Product、Organization、FAQPage 等） |
| 页面元数据 | 检测 Title、Meta Description、Open Graph 标签完整性 |
| 内容质量 | 检测文本深度（词数）、标题层级结构（H1/H2） |
| 权威与可信度 | 检测 E-E-A-T 信号：品牌信息、联系方式、用户评价、合规条款 |
| 技术优化 | 检测 Canonical 标签、hreflang 多语言、图片 Alt 文本 |
| 内容新鲜度 | 检测页面是否包含时间戳和更新信号 |
| 引用与链接 | 检测外部权威来源引用、内容营销板块 |

---

## 打包为独立可执行文件

使用 PyInstaller 打包：

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name "GEO Checker" main.py
```

打包后的可执行文件位于 `dist/` 目录。

---

## 版本

v1.0.0 — 初始版本
