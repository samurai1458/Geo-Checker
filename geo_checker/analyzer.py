"""
GEO Analyzer — 电商独立站 Generative Engine Optimization 检测模块
检测维度：结构化数据、内容质量、权威信号、引用友好度、多模态优化等
"""

import re
import json
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from dataclasses import dataclass, field
from typing import List, Optional
import os
from openai import OpenAI


# ── HTTP 请求头 ──────────────────────────────────────────────────────────────
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}


@dataclass
class GeoIssue:
    """单条 GEO 问题"""
    category: str        # 检测维度
    severity: str        # critical / warning / info
    title: str           # 简短标题
    detail: str          # 详细说明
    suggestion: str      # 优化建议


@dataclass
class AnalysisResult:
    """完整分析结果"""
    url: str
    title: str = ""
    score: int = 0           # GEO 综合得分 0-100
    issues: List[GeoIssue] = field(default_factory=list)
    ai_summary: str = ""
    error: str = ""


# ── 网站抓取 ─────────────────────────────────────────────────────────────────
def fetch_page(url: str, timeout: int = 15) -> Optional[BeautifulSoup]:
    """抓取页面并返回 BeautifulSoup 对象"""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout, allow_redirects=True)
        resp.raise_for_status()
        return BeautifulSoup(resp.text, "lxml"), resp.text
    except Exception as e:
        return None, str(e)


# ── 各维度检测函数 ────────────────────────────────────────────────────────────

def check_structured_data(soup: BeautifulSoup, issues: List[GeoIssue]):
    """检测结构化数据（Schema.org / JSON-LD）"""
    json_ld_tags = soup.find_all("script", type="application/ld+json")
    microdata = soup.find_all(attrs={"itemtype": True})

    if not json_ld_tags and not microdata:
        issues.append(GeoIssue(
            category="结构化数据",
            severity="critical",
            title="缺少 JSON-LD / Schema.org 标记",
            detail="页面未包含任何结构化数据标记。AI 搜索引擎（如 Google AI Overview、Perplexity）依赖结构化数据理解产品信息、价格、评分等关键内容。",
            suggestion="在 <head> 中添加 JSON-LD 格式的 Schema.org 标记，至少包含 Product、Organization、BreadcrumbList 类型。可使用 Google 的结构化数据标记助手生成代码。"
        ))
    else:
        # 检查是否有 Product schema
        has_product = False
        has_org = False
        has_faq = False
        for tag in json_ld_tags:
            try:
                data = json.loads(tag.string or "{}")
                t = data.get("@type", "")
                if isinstance(t, list):
                    types = t
                else:
                    types = [t]
                if "Product" in types:
                    has_product = True
                if "Organization" in types or "LocalBusiness" in types:
                    has_org = True
                if "FAQPage" in types:
                    has_faq = True
            except Exception:
                pass

        if not has_product:
            issues.append(GeoIssue(
                category="结构化数据",
                severity="warning",
                title="缺少 Product Schema 标记",
                detail="页面存在结构化数据，但未发现 Product 类型标记。AI 引擎无法准确提取产品名称、价格、SKU、评分等信息。",
                suggestion="为每个产品页面添加 Product Schema，包含 name、description、offers（price、priceCurrency）、aggregateRating 等字段。"
            ))
        if not has_org:
            issues.append(GeoIssue(
                category="结构化数据",
                severity="warning",
                title="缺少 Organization / Brand Schema",
                detail="未检测到 Organization 或 Brand 类型的结构化数据，AI 引擎难以识别品牌身份和可信度。",
                suggestion="在首页添加 Organization Schema，包含 name、url、logo、contactPoint、sameAs（社交媒体链接）等字段。"
            ))
        if not has_faq:
            issues.append(GeoIssue(
                category="结构化数据",
                severity="info",
                title="建议添加 FAQPage Schema",
                detail="FAQPage 结构化数据可显著提升在 AI 搜索引擎中被引用的概率，尤其适用于产品详情页和帮助中心。",
                suggestion="整理常见问题并以 FAQPage Schema 标记，每个问题对应一个 Question + acceptedAnswer 对象。"
            ))


def check_meta_tags(soup: BeautifulSoup, issues: List[GeoIssue]):
    """检测 Meta 标签质量"""
    title_tag = soup.find("title")
    meta_desc = soup.find("meta", attrs={"name": "description"})
    og_title = soup.find("meta", property="og:title")
    og_desc = soup.find("meta", property="og:description")
    og_image = soup.find("meta", property="og:image")

    if not title_tag or not title_tag.string:
        issues.append(GeoIssue(
            category="页面元数据",
            severity="critical",
            title="缺少页面标题（<title>）",
            detail="页面没有 <title> 标签，AI 引擎无法确定页面主题，严重影响被引用的概率。",
            suggestion="为每个页面设置独特且描述性强的标题，格式建议：「产品名 | 品牌名」，长度控制在 50-60 字符。"
        ))
    elif len(title_tag.string.strip()) < 10:
        issues.append(GeoIssue(
            category="页面元数据",
            severity="warning",
            title="页面标题过短",
            detail=f"当前标题「{title_tag.string.strip()}」过短，缺乏足够的语义信息供 AI 引擎理解页面内容。",
            suggestion="扩展标题内容，加入核心关键词和品牌名，使标题能清晰描述页面主题。"
        ))

    if not meta_desc:
        issues.append(GeoIssue(
            category="页面元数据",
            severity="critical",
            title="缺少 Meta Description",
            detail="页面缺少 meta description 标签。AI 引擎常将此内容作为摘要引用，缺失会导致 AI 自行生成可能不准确的摘要。",
            suggestion="为每个页面添加 150-160 字符的 meta description，内容应包含核心卖点、关键词，并以行动号召结尾。"
        ))

    if not og_title or not og_desc or not og_image:
        missing = []
        if not og_title: missing.append("og:title")
        if not og_desc: missing.append("og:description")
        if not og_image: missing.append("og:image")
        issues.append(GeoIssue(
            category="页面元数据",
            severity="warning",
            title=f"Open Graph 标签不完整（缺少 {', '.join(missing)}）",
            detail="Open Graph 标签影响社交媒体分享和部分 AI 引擎的内容解析，不完整会降低内容被正确理解和引用的概率。",
            suggestion=f"补充缺失的 Open Graph 标签：{', '.join(missing)}。og:image 建议使用 1200×630px 的高质量产品图。"
        ))


def check_content_quality(soup: BeautifulSoup, issues: List[GeoIssue]):
    """检测内容质量与深度"""
    # 提取正文文本
    for tag in soup(["script", "style", "nav", "footer", "header"]):
        tag.decompose()
    body_text = soup.get_text(separator=" ", strip=True)
    word_count = len(body_text.split())

    if word_count < 300:
        issues.append(GeoIssue(
            category="内容质量",
            severity="critical",
            title=f"页面内容过少（约 {word_count} 词）",
            detail="AI 搜索引擎倾向于引用内容丰富、信息密度高的页面。内容过少的页面难以被 AI 引擎识别为权威来源。",
            suggestion="产品页面建议包含至少 500 词的原创内容，包括详细产品描述、使用场景、规格参数、用户常见问题等。"
        ))
    elif word_count < 600:
        issues.append(GeoIssue(
            category="内容质量",
            severity="warning",
            title=f"页面内容较少（约 {word_count} 词）",
            detail="当前内容量偏少，建议丰富页面信息以提升 AI 引擎的引用概率。",
            suggestion="增加产品使用场景描述、对比分析、专家推荐语等内容，目标达到 800 词以上。"
        ))

    # 检测标题层级
    h1_tags = soup.find_all("h1")
    h2_tags = soup.find_all("h2")
    if not h1_tags:
        issues.append(GeoIssue(
            category="内容质量",
            severity="critical",
            title="缺少 H1 标题",
            detail="页面没有 H1 标题，AI 引擎无法确定页面的核心主题，严重影响内容理解和引用。",
            suggestion="每个页面设置唯一的 H1 标题，清晰描述页面核心内容，包含主要关键词。"
        ))
    elif len(h1_tags) > 1:
        issues.append(GeoIssue(
            category="内容质量",
            severity="warning",
            title=f"存在多个 H1 标题（共 {len(h1_tags)} 个）",
            detail="多个 H1 标题会混淆 AI 引擎对页面主题的判断。",
            suggestion="每个页面只保留一个 H1 标题，其余层级使用 H2、H3 等。"
        ))
    if not h2_tags:
        issues.append(GeoIssue(
            category="内容质量",
            severity="warning",
            title="缺少内容分节（H2 标题）",
            detail="没有 H2 标题意味着内容缺乏结构化分节，AI 引擎难以提取特定段落作为答案片段。",
            suggestion="使用 H2 标题将内容分为多个清晰的章节（如产品特点、规格参数、使用方法、常见问题），便于 AI 引擎提取引用。"
        ))


def check_authority_signals(soup: BeautifulSoup, url: str, issues: List[GeoIssue]):
    """检测权威信号（E-E-A-T）"""
    text = soup.get_text(separator=" ", strip=True).lower()

    # 检测作者/团队信息
    has_about = any(kw in text for kw in ["about us", "our team", "founded", "our story", "关于我们", "创始人"])
    if not has_about:
        issues.append(GeoIssue(
            category="权威与可信度 (E-E-A-T)",
            severity="warning",
            title="缺少品牌/团队权威信息",
            detail="AI 引擎（尤其是 Google AI Overview）高度重视 E-E-A-T（经验、专业、权威、可信）信号。缺少关于品牌背景、团队经验的内容会降低被引用的可信度评分。",
            suggestion="创建详细的「关于我们」页面，包含：品牌创立故事、团队专业背景、行业经验年限、获奖或媒体报道等内容。"
        ))

    # 检测联系信息
    has_contact = any(kw in text for kw in ["contact", "email", "phone", "address", "联系", "@"])
    if not has_contact:
        issues.append(GeoIssue(
            category="权威与可信度 (E-E-A-T)",
            severity="warning",
            title="联系信息不明显",
            detail="缺少清晰的联系方式是低可信度网站的常见特征，AI 引擎会降低此类网站的引用优先级。",
            suggestion="在页脚和联系页面提供完整联系信息：邮箱、电话、实体地址（如有）、客服工作时间。"
        ))

    # 检测用户评价
    has_reviews = any(kw in text for kw in ["review", "rating", "testimonial", "stars", "评价", "好评", "用户反馈"])
    if not has_reviews:
        issues.append(GeoIssue(
            category="权威与可信度 (E-E-A-T)",
            severity="warning",
            title="缺少用户评价/评分",
            detail="用户生成内容（UGC）是重要的权威信号。AI 引擎在推荐产品时会优先考虑有真实用户评价的页面。",
            suggestion="集成用户评价系统（如 Yotpo、Okendo、Judge.me），并在产品页面展示真实评分和评论，同时通过 Schema 标记 aggregateRating。"
        ))

    # 检测隐私政策和条款
    has_privacy = any(kw in text for kw in ["privacy policy", "terms", "隐私政策", "服务条款"])
    if not has_privacy:
        issues.append(GeoIssue(
            category="权威与可信度 (E-E-A-T)",
            severity="info",
            title="未检测到隐私政策/服务条款链接",
            detail="隐私政策和服务条款是合规经营的基本要素，也是 AI 引擎评估网站可信度的参考指标。",
            suggestion="确保页脚包含隐私政策、服务条款、退换货政策的链接，并保持内容更新。"
        ))


def check_technical_seo(soup: BeautifulSoup, url: str, html: str, issues: List[GeoIssue]):
    """检测技术层面的 GEO 因素"""
    # 检测 canonical 标签
    canonical = soup.find("link", rel="canonical")
    if not canonical:
        issues.append(GeoIssue(
            category="技术优化",
            severity="warning",
            title="缺少 Canonical 标签",
            detail="没有 canonical 标签可能导致 AI 引擎抓取到重复内容，分散页面权重。",
            suggestion="为每个页面添加 <link rel='canonical' href='...'> 标签，指向该页面的标准 URL。"
        ))

    # 检测 hreflang（多语言）
    hreflang = soup.find_all("link", rel="alternate", hreflang=True)
    if not hreflang:
        issues.append(GeoIssue(
            category="技术优化",
            severity="info",
            title="未配置 hreflang 多语言标签",
            detail="电商独立站通常面向多个国家市场。缺少 hreflang 标签会导致 AI 引擎无法识别网站的目标语言和地区，影响在不同语言市场的引用率。",
            suggestion="如网站有多语言版本，使用 hreflang 标签声明各语言版本的 URL，格式：<link rel='alternate' hreflang='en-US' href='...'>"
        ))

    # 检测图片 alt 文本
    images = soup.find_all("img")
    imgs_without_alt = [img for img in images if not img.get("alt")]
    if images and len(imgs_without_alt) / len(images) > 0.3:
        issues.append(GeoIssue(
            category="技术优化",
            severity="warning",
            title=f"大量图片缺少 Alt 文本（{len(imgs_without_alt)}/{len(images)} 张）",
            detail="图片 alt 文本是 AI 引擎理解图片内容的重要依据，也影响多模态 AI 搜索的引用。",
            suggestion="为所有产品图片添加描述性 alt 文本，格式建议：「产品名 + 关键特征 + 品牌名」，避免使用「image1.jpg」等无意义文本。"
        ))

    # 检测页面加载速度相关（简单检测内联脚本数量）
    inline_scripts = soup.find_all("script", src=False)
    if len(inline_scripts) > 10:
        issues.append(GeoIssue(
            category="技术优化",
            severity="info",
            title=f"内联脚本过多（{len(inline_scripts)} 个），可能影响页面速度",
            detail="页面加载速度是 AI 爬虫抓取效率的重要因素，过多内联脚本会拖慢渲染速度。",
            suggestion="将内联脚本提取为外部文件并启用缓存，使用异步加载（async/defer）减少渲染阻塞。"
        ))


def check_content_freshness(soup: BeautifulSoup, html: str, issues: List[GeoIssue]):
    """检测内容新鲜度信号"""
    # 检测日期标记
    date_patterns = [
        r'\d{4}-\d{2}-\d{2}',
        r'(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{1,2},?\s+\d{4}',
    ]
    has_date = any(re.search(p, html) for p in date_patterns)
    
    last_modified = soup.find("meta", attrs={"http-equiv": "last-modified"})
    
    if not has_date and not last_modified:
        issues.append(GeoIssue(
            category="内容新鲜度",
            severity="info",
            title="页面缺少内容更新日期标记",
            detail="AI 引擎（尤其是 Perplexity、ChatGPT）在回答时倾向于引用有明确时间戳的内容，以确保信息的时效性。",
            suggestion="在文章、产品描述、博客等内容中添加发布/更新日期，并使用 Schema.org 的 datePublished 和 dateModified 字段标记。"
        ))


def check_citations_and_links(soup: BeautifulSoup, issues: List[GeoIssue]):
    """检测引用和外链质量"""
    external_links = [
        a for a in soup.find_all("a", href=True)
        if a["href"].startswith("http") and "wikipedia" not in a["href"]
    ]
    
    # 检测是否有指向权威来源的外链
    authority_domains = ["ncbi.nlm.nih.gov", "who.int", "gov", "edu", "ieee.org", "nature.com"]
    has_authority_links = any(
        any(d in link["href"] for d in authority_domains)
        for link in external_links
    )
    
    if not has_authority_links and len(external_links) == 0:
        issues.append(GeoIssue(
            category="引用与链接",
            severity="info",
            title="缺少外部权威来源引用",
            detail="AI 引擎在评估内容可信度时，会参考页面是否引用了权威来源（学术机构、政府机构、行业标准等）。",
            suggestion="在产品描述、博客文章中引用相关的权威数据来源、行业报告或认证机构，并添加外链。这能显著提升内容的可信度评分。"
        ))

    # 检测博客/内容营销
    blog_signals = soup.find_all("a", href=re.compile(r"blog|article|guide|how-to|news", re.I))
    if not blog_signals:
        issues.append(GeoIssue(
            category="引用与链接",
            severity="warning",
            title="未检测到内容营销（博客/指南）板块",
            detail="AI 搜索引擎大量引用的是信息类内容（How-to、指南、对比文章），纯产品展示页面被引用的概率远低于有内容营销的网站。",
            suggestion="建立博客或知识库板块，定期发布与产品相关的深度指南、使用教程、行业趋势文章，这是提升 GEO 的最有效手段之一。"
        ))


# ── AI 智能总结 ───────────────────────────────────────────────────────────────
def generate_ai_summary(url: str, issues: List[GeoIssue], page_title: str) -> str:
    """调用 DeepSeek 生成综合优化建议"""
    try:
        # DeepSeek 使用与 OpenAI 兼容的接口，只需替换 base_url 和 api_key
        api_key = os.environ.get("DEEPSEEK_API_KEY", "")
        if not api_key:
            return "未检测到 DEEPSEEK_API_KEY 环境变量，AI 总结功能已跳过。\n请设置环境变量后重新运行：export DEEPSEEK_API_KEY=\"您的Key\""

        client = OpenAI(
            api_key=api_key,
            base_url="https://api.deepseek.com",
        )

        issues_text = "\n".join([
            f"[{i.severity.upper()}] {i.category} - {i.title}: {i.detail}"
            for i in issues
        ])

        prompt = f"""你是一位专业的 GEO（Generative Engine Optimization，生成式引擎优化）顾问。
请根据以下对电商独立站的检测结果，给出一份简洁、专业的综合优化建议报告。

网站：{url}
页面标题：{page_title}

检测发现的问题：
{issues_text if issues_text else "未发现明显问题"}

请用中文输出，格式如下：
1. 首先用2-3句话总结该网站的 GEO 整体现状
2. 列出最优先需要解决的3个问题（按重要性排序）
3. 给出一个"快速提升 GEO 得分"的行动计划（3步）

语气专业但易懂，避免过于技术性的术语。"""

        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=800,
            temperature=0.7,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        return f"AI 总结生成失败：{str(e)}\n\n请根据上方各项检测结果进行优化。"


# ── 评分计算 ──────────────────────────────────────────────────────────────────
def calculate_score(issues: List[GeoIssue]) -> int:
    """根据问题严重程度计算 GEO 得分"""
    deductions = {"critical": 15, "warning": 7, "info": 3}
    total_deduction = sum(deductions.get(i.severity, 0) for i in issues)
    return max(0, min(100, 100 - total_deduction))


# ── 主分析入口 ────────────────────────────────────────────────────────────────
def analyze_website(url: str) -> AnalysisResult:
    """分析网站 GEO 状况，返回完整结果"""
    # 规范化 URL
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    result = AnalysisResult(url=url)

    # 抓取页面
    soup, raw = fetch_page(url)
    if soup is None:
        result.error = f"无法访问页面：{raw}"
        return result

    # 页面标题
    title_tag = soup.find("title")
    result.title = title_tag.string.strip() if title_tag and title_tag.string else url

    # 逐项检测
    check_structured_data(soup, result.issues)
    check_meta_tags(soup, result.issues)
    check_content_quality(soup, result.issues)
    check_authority_signals(soup, url, result.issues)
    check_technical_seo(soup, url, raw, result.issues)
    check_content_freshness(soup, raw, result.issues)
    check_citations_and_links(soup, result.issues)

    # 计算得分
    result.score = calculate_score(result.issues)

    # AI 总结
    result.ai_summary = generate_ai_summary(url, result.issues, result.title)

    return result
