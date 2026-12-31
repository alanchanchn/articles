#!/usr/bin/env python3
# Refreshed after catalog title/date enrichment; generated outputs must match the latest catalog.
"""Generate crawlable topic pages, SEO metadata, and site discovery feeds from the single catalog source."""
import hashlib, html, json, re
from pathlib import Path
from datetime import datetime, timezone
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[2]
CATALOG = json.loads((ROOT / "data/catalog.json").read_text(encoding="utf-8"))
ARTICLES = CATALOG["articles"]
TOPICS = CATALOG.get("topics", {})
BASE = "https://alanchanchn.github.io/articles/"
SLUGS = {
 "ChatBI":"chatbi","Flink":"flink","运维监控":"operations-monitoring","Hadoop":"hadoop",
 "下载资源":"downloads","Zookeeper":"zookeeper","ClickHouse":"clickhouse","DataX":"datax",
 "Sqoop":"sqoop","Kafka":"kafka","Apache NiFi":"apache-nifi","Azkaban":"azkaban",
 "Druid":"druid","HBase":"hbase","Hive":"hive","CDH":"cdh","Java":"java","Spark":"spark",
 "Kylin":"kylin","Kudu":"kudu","Impala":"impala","Elasticsearch":"elasticsearch",
 "Superset":"superset","Flink电子书":"flink-book","Spring AI":"spring-ai","Spring":"spring",
 "Spring Batch":"spring-batch","外部文章":"external-articles","应用实例":"application-cases"
}
def slug(name): return SLUGS.get(name, "topic-" + hashlib.sha1(name.encode()).hexdigest()[:12])
def e(value): return html.escape(str(value or ""), quote=True)
def collection_schema(title, desc, canonical, items=None, page_type="CollectionPage"):
    page = {
        "@type": page_type,
        "name": title + "｜技术知识库",
        "description": desc,
        "url": canonical,
        "inLanguage": "zh-CN",
        "isPartOf": {"@type": "WebSite", "name": "技术知识库｜一瓢一瓢的饮", "url": BASE},
    }
    if items is not None:
        page["mainEntity"] = {
            "@type": "ItemList",
            "numberOfItems": len(items),
            "itemListElement": [
                {"@type": "ListItem", "position": i, "name": item["title"], "url": item["url"]}
                for i, item in enumerate(items, 1)
            ],
        }
    return {
        "@context": "https://schema.org",
        "@graph": [
            page,
            {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "首页", "item": BASE},
                {"@type": "ListItem", "position": 2, "name": title, "item": canonical},
            ]},
        ],
    }


def shell(title, desc, canonical, body, structured_data=None):
    if structured_data is None:
        structured_data = collection_schema(title, desc, canonical)
    schema_json = json.dumps(structured_data, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}｜技术知识库</title><meta name="description" content="{e(desc[:155])}"><link rel="canonical" href="{canonical}"><meta name="robots" content="index,follow">
<meta property="og:type" content="website"><meta property="og:site_name" content="技术知识库｜一瓢一瓢的饮"><meta property="og:title" content="{e(title)}｜技术知识库"><meta property="og:description" content="{e(desc[:200])}"><meta property="og:url" content="{canonical}">
<meta name="twitter:card" content="summary"><meta name="twitter:title" content="{e(title)}｜技术知识库"><meta name="twitter:description" content="{e(desc[:200])}">
<link rel="alternate" type="application/rss+xml" title="技术知识库 RSS" href="/articles/rss.xml">
<script type="application/ld+json">{schema_json}</script>
<style>body{{margin:0;background:#f5f7fb;color:#18263b;font:15px/1.7 system-ui,'Microsoft YaHei',sans-serif}}a{{color:#315b89;text-decoration:none}}a:hover{{text-decoration:underline}}.wrap{{width:min(1100px,calc(100% - 32px));margin:auto}}header{{background:#14243b;padding:15px 0}}header a{{color:#fff;margin-right:18px}}main{{padding:28px 0 55px}}h1{{font-size:clamp(27px,4vw,36px);line-height:1.3}}h2{{font-size:18px;margin:0 0 8px}}.intro,.meta,.note{{color:#718096}}.card,.section,.topic-card{{background:#fff;border:1px solid #e3e9f1;border-radius:10px;padding:16px;margin:12px 0}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px}}.section ul{{padding-left:28px}}.article{{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:9px 0;border-bottom:1px solid #edf1f6}}.article-main{{min-width:0;flex:1}}.article-main>a{{display:block;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:#18263b;font-weight:600}}.article-cta{{flex:0 0 auto;padding:5px 9px;border:1px solid #d8e2ed;border-radius:7px;background:#f7f9fc;color:#315b89;font-size:12px;font-weight:650;white-space:nowrap}}.article-cta:hover{{background:#edf3fa;text-decoration:none}}.chatbi-proof{{margin:16px 0;padding:16px;background:#edf4fb;border:1px solid #d7e4f1;border-radius:10px}}.chatbi-proof p{{margin:6px 0;color:#52647a;font-size:13px}}.chatbi-metrics{{display:flex;flex-wrap:wrap;gap:10px 18px;margin:12px 0}}.chatbi-metrics span{{font-size:12px;color:#52647a}}.chatbi-metrics b{{display:block;color:#183b60;font-size:20px}}.meta{{font-size:12px}}.copyright-float{{position:fixed;left:50%;bottom:14px;transform:translateX(-50%);z-index:60;max-width:calc(100% - 28px);padding:8px 16px;border:1px solid #dce5ef;border-radius:999px;background:rgba(255,255,255,.94);backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);box-shadow:0 5px 20px #172b4520;color:#52647a;font-size:11px;line-height:1.5;text-align:center;white-space:normal}}@media(max-width:520px){{.copyright-float{{bottom:10px;padding:7px 12px;border-radius:13px;font-size:10px}}}}.back-to-top{{position:fixed;right:24px;bottom:70px;z-index:50;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:1px;width:48px;height:48px;border:1px solid #cbd7e5;border-radius:50%;background:#fff;color:#315b89;box-shadow:0 5px 18px #172b4526;cursor:pointer;font-size:20px;line-height:1}}.back-to-top span{{font-size:10px;line-height:1.2}}.back-to-top:hover{{background:#edf3fa;border-color:#9db5d0}}.back-to-top[hidden]{{display:none!important}}@media(max-width:520px){{.back-to-top{{right:14px;bottom:66px;width:42px;height:42px}}}}.map-shell{{background:#fff;border:1px solid #e3e9f1;border-radius:12px;padding:12px;overflow:hidden}}.map-tabs{{display:flex;gap:8px;flex-wrap:wrap;margin:18px 0 12px;padding:5px;background:#eaf0f6;border:1px solid #dce5ef;border-radius:10px}}.map-tab{{border:1px solid transparent;border-radius:7px;background:transparent;color:#52647a;padding:9px 15px;font:inherit;font-size:13px;font-weight:650;cursor:pointer}}.map-tab:hover{{color:#315b89;background:#fff}}.map-tab.active{{background:#fff;border-color:#d7e1ec;color:#244b75;box-shadow:0 2px 7px #172b4510}}.map-pane{{min-width:0}}.map-intro{{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 16px;margin:18px 0 12px;padding:0 2px}}.map-intro b{{font-size:17px}}.map-intro>span{{align-self:center;color:#718096;font-size:12px}}.map-intro p{{grid-column:1/-1;margin:0;color:#718096;font-size:13px}}.map-source{{margin:12px 2px 2px;font-size:13px;font-weight:650}}.map-stage svg{{width:1060px;height:auto;max-width:none;display:block;cursor:grab}}.map-stage svg.dragging{{cursor:grabbing}}.resource-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px}}.resource-card{{min-width:0;background:#fff;border:1px solid #e3e9f1;border-radius:10px;padding:0 14px}}.resource-card summary{{display:flex;align-items:center;gap:10px;min-height:66px;cursor:pointer;list-style:none}}.resource-card summary::-webkit-details-marker{{display:none}}.resource-icon{{display:flex;align-items:center;justify-content:center;width:34px;height:34px;border-radius:8px;background:#edf3fa;color:#315b89;font-size:19px}}.resource-title{{display:grid;gap:2px;min-width:0;flex:1}}.resource-title b{{font-size:14px}}.resource-title small{{color:#718096;font-size:11px}}.resource-toggle{{color:#315b89;font-size:17px}}.resource-card[open] .resource-toggle{{transform:rotate(45deg)}}.resource-card>p{{font-size:12px}}.resource-card ul{{padding-left:22px;margin:6px 0 14px}}.resource-card .article{{font-size:13px;overflow-wrap:anywhere}}.resource-kind{{display:inline-block;margin-right:6px;color:#718096;font-size:10px}}.map-details section{{padding-top:8px;border-top:1px solid #edf1f6}}.map-details section h3{{font-size:15px;margin:8px 0}}.map-details li{{overflow-wrap:anywhere}}.map-toolbar{{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:4px 0 10px}}.map-toolbar button{{border:1px solid #d8e0eb;background:#fff;border-radius:7px;padding:7px 11px;color:#315b89;cursor:pointer}}.map-stage{{height:min(72vh,780px);min-height:460px;overflow:auto;background:#f8fafc;border:1px solid #edf1f6;border-radius:9px;touch-action:pan-x pan-y}}.map-edge{{fill:none;stroke:#c5d2e0;stroke-width:1.6}}.map-category rect{{fill:#e8f0f8;stroke:#7d9cbd;stroke-width:1.5}}.map-section rect{{fill:#fff;stroke:#b8c8d9;stroke-width:1.3}}.map-node{{cursor:pointer}}.map-node text{{font:13px system-ui,'Microsoft YaHei',sans-serif;fill:#263f5d;pointer-events:none}}.map-node .count{{font-size:11px;fill:#718096}}.map-node.selected rect{{stroke:#315b89;stroke-width:3;fill:#edf3fa}}.map-details{{display:grid;grid-template-columns:minmax(0,1fr);gap:8px;margin-top:12px}}.map-details ul{{margin:8px 0;padding-left:24px;max-height:420px;overflow:auto}}.map-details li{{padding:6px 0;border-bottom:1px solid #edf1f6}}@media(max-width:600px){{.map-stage{{height:58vh;min-height:380px}}.map-tabs{{gap:4px}}.map-tab{{flex:1 1 auto;padding:8px 9px;font-size:12px}}.map-intro{{grid-template-columns:1fr}}.map-intro>span{{align-self:start}}.resource-grid{{grid-template-columns:1fr}}}}.chatbi-featured{{margin:18px 0 22px}}.chatbi-entry-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px;margin:12px 0}}.chatbi-entry{{display:flex;flex-direction:column;align-items:flex-start;gap:9px;background:#fff;border:1px solid #dce5ef;border-radius:10px;padding:14px;min-width:0}}.chatbi-entry b{{font-size:14px;line-height:1.5;color:#1e3550}}.chatbi-entry p{{margin:0;color:#718096;font-size:12px;line-height:1.6;flex:1}}.chatbi-entry-actions{{display:flex;align-items:center;gap:12px;flex-wrap:wrap}}.chatbi-entry-actions a{{font-size:12px;font-weight:650}}.chatbi-entry .article-cta{{display:inline-flex}}
/* Full-width responsive layout shared by generated pages */
:root{{--site-gutter:clamp(16px,2vw,36px)}}
*{{box-sizing:border-box}}
html{{scroll-padding-top:84px}}
body{{min-width:320px}}
.wrap{{width:calc(100% - var(--site-gutter) - var(--site-gutter));max-width:none;margin-inline:auto}}
main{{min-width:0}}
img,video,iframe,svg{{max-width:100%}}
pre,code{{max-width:100%;overflow-wrap:anywhere}}
table{{max-width:100%}}
.card,.section,.topic-card,.article,.article-main{{min-width:0}}
.intro,.note,.meta,.article-main{{overflow-wrap:anywhere}}
.grid,.resource-grid,.chatbi-entry-grid{{grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr))}}
.article{{align-items:flex-start;flex-wrap:wrap}}
.article-cta{{max-width:100%;white-space:normal}}
@media(max-width:760px){{
 :root{{--site-gutter:18px}}
 main{{padding-top:20px}}
 header .wrap{{display:flex;flex-wrap:wrap;gap:8px}}
 header a{{margin-right:10px}}
 .grid,.resource-grid,.chatbi-entry-grid{{grid-template-columns:minmax(0,1fr)}}
 .map-tabs{{gap:4px}}
 .map-tab{{flex:1 1 auto;padding:8px 9px;font-size:12px}}
 .map-intro{{grid-template-columns:1fr}}
 .map-intro>span{{align-self:start}}
 .map-stage{{height:58vh;min-height:360px}}
 .map-stage svg{{max-width:none}}
}}
@media(max-width:520px){{
 :root{{--site-gutter:14px}}
 .wrap{{width:calc(100% - 28px)}}
 .card,.section,.topic-card,.map-shell{{padding:12px}}
 .article{{gap:8px}}
 .article-main{{flex:1 1 100%}}
 .article-cta{{flex:0 1 auto}}
 .map-stage{{height:55vh;min-height:340px}}
}}
@media(min-width:1600px){{
 :root{{--site-gutter:36px}}
 main{{padding-bottom:64px}}
}}
</style><script>(function(){{try{{var p=new URLSearchParams(location.search);if(p.get("analytics")==="off")localStorage.setItem("siteAnalyticsOptOut","1");if(p.get("analytics")==="on")localStorage.removeItem("siteAnalyticsOptOut");if(localStorage.getItem("siteAnalyticsOptOut")==="1")return}}catch(e){{}}var s=document.createElement("script");s.defer=true;s.src="https://cloud.umami.is/script.js";s.setAttribute("data-website-id","706b5fa1-f8c3-4c5b-9f58-e8c94c70969a");document.head.appendChild(s)}})();</script></head><body><header><div class="wrap"><a href="/articles/">首页</a><a href="/articles/topics/">全部专题</a><a href="/articles/learning/">系列阅读路线</a><a href="/articles/knowledge-map/">知识地图</a><a href="/articles/about/">关于本站</a><a href="/articles/rss.xml">RSS</a></div></header><main class="wrap">{body}</main><button class="back-to-top" id="backToTop" type="button" aria-label="返回顶部" title="返回顶部" hidden>↑<span>顶部</span></button><div class="copyright-float" role="contentinfo">©2026 alanchanchn · 文章正文与版权归原发布平台及作者所有，本页仅提供索引入口。</div><script>(function(){{var b=document.getElementById('backToTop');function u(){{b.hidden=window.scrollY<360}}b.addEventListener('click',function(){{window.scrollTo({{top:0,behavior:'smooth'}})}});window.addEventListener('scroll',u,{{passive:true}});u();function analyticsAllowed(){{try{{return localStorage.getItem('siteAnalyticsOptOut')!=='1'}}catch(e){{return true}}}}document.addEventListener('click',function(ev){{var a=ev.target.closest('a[data-article-link="true"]');if(!a||!analyticsAllowed())return;var payload={{title:a.getAttribute('data-article-title')||a.textContent.trim(),category:a.getAttribute('data-article-category')||'',type:a.getAttribute('data-article-type')||'article',url:a.href,page:location.pathname,placement:'static_topic_page'}};if(window.umami&&typeof window.umami.track==='function')window.umami.track('article_click',payload);if(payload.type==='article'){{fetch('https://articles-analytics.alan-chan-chn.workers.dev/click',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{url:a.href}}),keepalive:true,mode:'cors'}}).catch(function(){{}})}}}})}})();</script></body></html>"""
def article_number(a):
    title = a.get("title", "")
    match = re.match(r"^\s*(\d+(?:\.\d+)*)\s*[、.．:：)）]", title)
    if match:
        return tuple(int(part) for part in match.group(1).split("."))
    match = re.search(r"——第(\d+)篇", title)
    if match:
        return (int(match.group(1)),)
    if title.startswith("专题导读"):
        return (0,)
    return None

def order_numbered(rows):
    # Numbered download resources are ordered by their article number.
    indexed = list(enumerate(rows))
    indexed.sort(
        key=lambda item: (
            article_number(item[1]) is None,
            article_number(item[1]) or (),
            item[0],
        )
    )
    return [row for _, row in indexed]


def order_by_title(rows):
    # Natural title ordering keeps numbered titles such as 2 and 10 in numeric order.
    def title_key(row):
        parts = re.split(r"(\d+)", str(row.get("title", "")).casefold())
        return tuple((0, int(part)) if part.isdigit() else (1, part) for part in parts)

    return sorted(rows, key=title_key)


def order_topic_rows(rows, category):
    return order_numbered(rows) if category == "下载资源" else order_by_title(rows)


def latest_published_at(rows):
    latest = datetime.min.replace(tzinfo=timezone.utc)
    for row in rows:
        value = row.get("published_at")
        if not value:
            continue
        try:
            parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            if parsed > latest:
                latest = parsed
        except (TypeError, ValueError):
            continue
    return latest

def article_item(a):
    kind = {"download":"下载资源","external":"外部文章"}.get(a.get("type"), "文章")
    date = str(a.get("published_at") or "")[:10]
    title, url, category, content_type = e(a["title"]), e(a["url"]), e(a.get("category", "")), e(a.get("type", "article"))
    attrs = ' data-article-link="true" data-article-title="'+title+'" data-article-category="'+category+'" data-article-type="'+content_type+'"'
    return '<li class="article"><div class="article-main"><a'+attrs+' href="'+url+'" target="_blank" rel="noopener">'+title+'</a><div class="meta">'+kind+(" · "+e(date) if date else "")+'</div></div><a class="article-cta"'+attrs+' href="'+url+'" target="_blank" rel="noopener">阅读原文 ↗</a></li>'

by_url = {a["url"]:a for a in ARTICLES}
categories = list(dict.fromkeys(a["category"] for a in ARTICLES))
categories.sort(
    key=lambda category: latest_published_at(
        [article for article in ARTICLES if article["category"] == category]
    ),
    reverse=True,
)
sitemap = [BASE, BASE+"about/", BASE+"topics/", BASE+"learning/", BASE+"knowledge-map/"]
topic_cards = []
for category in categories:
    conf = TOPICS.get(category, {})
    rows = [a for a in ARTICLES if a["category"] == category]
    used, sections = set(), []
    for section in conf.get("sections", []):
        entries, catalog = [], section.get("catalog_entries", [])
        section_articles = order_topic_rows([by_url[url] for url in section.get("article_urls", []) if url in by_url], category)
        for article in section_articles:
            url = article["url"]
            for item in catalog:
                if item.get("before_url") == url:
                    entries.append('<li class="article"><a href="#">'+e(item.get("title"))+'</a><div class="meta">'+e(category)+' · 系列目录条目 · 暂无文章链接</div></li>')
            entries.append(article_item(article)); used.add(url)
            for item in catalog:
                if item.get("after_url") == url:
                    entries.append('<li class="article"><a href="#">'+e(item.get("title"))+'</a><div class="meta">'+e(category)+' · 系列目录条目 · 暂无文章链接</div></li>')
        if not entries:
            entries = ['<li class="article"><a href="#">'+e(x.get("title"))+'</a><div class="meta">'+e(category)+' · 系列目录条目 · 暂无文章链接</div></li>' for x in catalog]
        sections.append('<section class="section"><h2>'+e(section.get("title"))+'</h2><p class="intro">'+e(section.get("description"))+'</p><ul>'+''.join(entries)+'</ul></section>')
    guides = ' '.join('<a href="'+e(g.get("url"))+'" target="_blank" rel="noopener">'+e(g.get("title","作者索引"))+' ↗</a>' for g in conf.get("source_guides",[]) if g.get("url"))
    guide_urls = {u for g in conf.get("source_guides",[]) for u in (g.get("url"),g.get("catalogued_url")) if u}
    supplemental = order_topic_rows([a for a in rows if a["url"] not in used and a["url"] not in guide_urls], category)
    if supplemental:
        sections.append('<section class="section"><h2>'+e(conf.get("supplemental_title","其他收录内容"))+'</h2><p class="intro">'+e(conf.get("supplemental_description"))+'</p><ul>'+''.join(map(article_item,supplemental))+'</ul></section>')
    description = conf.get("description", category+" 专题文章与资料目录。")
    body = '<p class="intro">技术专题 / '+e(category)+'</p><h1>'+e(conf.get("title",category))+' 专题</h1><p class="intro">'+e(description)+'</p><p class="note">'+str(len(rows))+' 条收录内容</p>'
    promotion = conf.get("promotion", {})
    if category == "ChatBI" and promotion:
        column_url = e(promotion.get("column_url", ""))
        body += ('<section class="chatbi-proof"><h2>ChatBI 项目实战：从零搭建完整 AI 驱动 BI 系统</h2>'
                 '<p>从项目环境、元数据管理、Schema 检索，到 Text2SQL、LangGraph 工作流、FastAPI 接口和结果可视化，按实际工程演进过程组织。可以从下方重点篇章直接进入 CSDN 原文，也可以按完整目录逐篇阅读。</p>'
                 '<a class="article-cta" data-article-link="true" data-article-title="ChatBI CSDN 专栏" data-article-category="ChatBI" data-article-type="column" href="'+column_url+'" target="_blank" rel="noopener">浏览 CSDN ChatBI 专栏 ↗</a></section>')
        featured = []
        for item in conf.get("featured_articles", []):
            article = by_url.get(item.get("url", ""))
            if not article:
                continue
            title = e(article.get("title", ""))
            url = e(article["url"])
            label = e(item.get("label", article.get("title", "")))
            summary = e(item.get("description", ""))
            attrs = ' data-article-link="true" data-article-title="'+title+'" data-article-category="ChatBI" data-article-type="article"'
            featured.append('<article class="chatbi-entry"><b>'+label+'</b><p>'+summary+'</p><div class="chatbi-entry-actions"><a class="article-cta"'+attrs+' href="'+url+'" target="_blank" rel="noopener">进入 CSDN 阅读 ↗</a></div></article>')
        if featured:
            body += '<section class="chatbi-featured"><h2>重点阅读入口</h2><p class="intro">优先展示第 7 至第 11 篇的完整篇章；如需逐节查阅，可继续浏览下方对应目录。</p><div class="chatbi-entry-grid">'+''.join(featured)+'</div></section>'
    if guides: body += '<div class="card"><b>作者索引</b><p>'+guides+'</p></div>'
    body += ''.join(sections)+'<p><a href="/articles/topics/">返回全部专题</a></p>'
    page_url = BASE+"topics/"+slug(category)+"/"
    target = ROOT/"topics"/slug(category)/"index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(shell(category+"专题",description,page_url,body,collection_schema(category+"专题",description,page_url,rows)),encoding="utf-8")
    sitemap.append(page_url)
    topic_cards.append('<a class="topic-card" href="/articles/topics/'+slug(category)+'/"><h2>'+e(category)+'</h2><p>'+e(description)+'</p></a>')

about_body = (
    '<h1>关于本站</h1>'
    '<p class="intro">技术知识库是一个按技术领域和作者系列整理的文章导航站，帮助读者发现技术文章、项目实践、学习路线与配套资料。</p>'
    '<section class="section"><h2>收录内容</h2><p>目前索引覆盖 Hadoop、Flink、Kafka、Java、Spring、ChatBI 等技术领域，并提供技术知识地图、专题目录和下载资源入口。文章按原有技术分类归档；作者明确提供系列目录时，优先沿用其篇章和阅读顺序。</p></section>'
    '<section class="section"><h2>内容组织方式</h2><p>网站提供全文检索、专题筛选、阅读路线、知识地图、RSS 订阅和本地阅读记录等功能。</p></section>'
    '<section class="section"><h2>内容更新与来源</h2><p>文章版权归原作者及原发布平台所有；如发现标题、链接或分类错误，可通过 GitHub 仓库反馈。</p><p><a href="https://github.com/alanchanchn/articles" target="_blank" rel="noopener">查看网站源代码与反馈问题 ↗</a>　<a href="https://blog.csdn.net/chenwewi520feng" target="_blank" rel="noopener">原作者 CSDN 博客 ↗</a></p></section>'
    '<p><a href="/articles/">返回技术知识库首页</a></p>'
)
(ROOT/"about").mkdir(exist_ok=True)
about_url = BASE + "about/"
(ROOT/"about"/"index.html").write_text(
    shell("关于本站","技术知识库的收录范围、内容来源、专题组织方式和更新说明。",about_url,about_body,
          collection_schema("关于本站","技术知识库的收录范围、内容来源、专题组织方式和更新说明。",about_url,page_type="AboutPage")),
    encoding="utf-8"
)

cards = '<div class="grid">' + ''.join(topic_cards) + '</div>'
(ROOT/"topics").mkdir(exist_ok=True)
(ROOT/"topics"/"index.html").write_text(shell("全部技术专题","按技术领域和作者系列索引浏览全部专题。",BASE+"topics/",'<h1>全部技术专题</h1><p class="intro">专题页由文章索引与专题结构配置生成。</p>'+cards),encoding="utf-8")
learning_body = '<h1>专题系列阅读路线</h1><p class="intro">按专题系列板块浏览文章，点击专题查看分组文章。</p>'+cards
(ROOT/"learning").mkdir(exist_ok=True)
(ROOT/"learning"/"index.html").write_text(shell("专题系列阅读路线","按专题板块浏览系列文章。",BASE+"learning/",learning_body),encoding="utf-8")
map_body = '<h1>技术知识地图</h1><p class="intro">按技术分类、专题板块和文章展示知识库内容。</p>'+cards
(ROOT/"knowledge-map").mkdir(exist_ok=True)
(ROOT/"knowledge-map"/"index.html").write_text(shell("技术知识地图","以现有技术专题为基础的知识领域索引。",BASE+"knowledge-map/",map_body),encoding="utf-8")


# Build discovery pages from the verified topic sections and article membership.
# Do not infer dependencies between separate categories.
learning_cards, map_cards = [], []
for category in categories:
    conf = TOPICS.get(category, {})
    rows = [a for a in ARTICLES if a["category"] == category]
    route_sections = []
    map_sections = []
    for index, section in enumerate(conf.get("sections", []), 1):
        section_articles = order_topic_rows([by_url[u] for u in section.get("article_urls", []) if u in by_url], category)
        if section_articles:
            article_list = '<ul>' + ''.join(article_item(a) for a in section_articles) + '</ul>'
        else:
            article_list = '<p class="meta">当前目录没有可访问的文章链接。</p>'
        route_sections.append(
            '<details class="section"><summary><b>' + e(section.get("title")) +
            '</b> · ' + str(len(section_articles)) + ' 篇</summary><p class="intro">' +
            e(section.get("description")) + '</p>' + article_list + '</details>'
        )
        map_sections.append(
            '<li><b>' + e(section.get("title")) + '</b> <span class="meta">(' +
            str(len(section_articles)) + '篇)</span><p class="intro">' +
            e(section.get("description")) + '</p></li>'
        )
    if route_sections:
        learning_cards.append(
            '<section class="card"><h2><a href="/articles/topics/' + slug(category) +
            '/">' + e(category) + '</a> · ' + str(len(route_sections)) +
            ' 个目录板块</h2><p class="intro">' + e(conf.get("description")) +
            '</p>' +
            ''.join(route_sections) + '</section>'
        )
    else:
        learning_cards.append(
            '<section class="card"><h2><a href="/articles/topics/' + slug(category) +
            '/">' + e(category) + '</a></h2><p class="intro">' +
            e(conf.get("description")) +
            '</p></section>'
        )
    map_cards.append(
        '<details class="card"><summary><b>' + e(category) + '</b> · ' +
        str(len(rows)) + ' 条文章记录 · ' + str(len(map_sections)) +
        ' 个已配置目录板块</summary><p class="intro">' +
        e(conf.get("description")) + '</p>' +
        ('<ul>' + ''.join(map_sections) + '</ul>' if map_sections else
         '<p class="meta">暂无细分目录。</p>') +
        '<p><a href="/articles/topics/' + slug(category) + '/">查看专题文章目录</a></p></details>'
    )

learning_body = (
    '<h1>专题系列阅读路线</h1><p class="intro">按专题目录中的系列板块和文章顺序整理，未细分的专题保留为分类入口。</p>' +
    '<div class="card"><b>阅读方式</b><p>先阅读专题简介，再按目录板块顺序查看文章。下载资源和基础文章保留在各自专题中。</p></div>' +
    ''.join(learning_cards)
)
(ROOT/"learning").mkdir(exist_ok=True)
(ROOT/"learning"/"index.html").write_text(
    shell("专题系列阅读路线","依据作者索引和已确认专题目录组织的按专题板块组织的系列阅读入口。",BASE+"learning/",learning_body),
    encoding="utf-8"
)

# Build three distinct content views: technology, ChatBI project practice, and downloads.
# The relationships below follow explicit category/section membership only.
def category_group(category):
    conf = TOPICS.get(category, {})
    rows = [a for a in ARTICLES if a["category"] == category]
    group_sections = []
    sections = conf.get("sections", [])
    if sections:
        for section in sections:
            section_articles = order_topic_rows([by_url[u] for u in section.get("article_urls", []) if u in by_url], category)
            group_sections.append({
                "id": category + "::" + section.get("id", section.get("title", "")),
                "title": section.get("title", "专题板块"),
                "description": section.get("description", ""),
                "articles": [{"title": a["title"], "url": a["url"], "type": a.get("type", "article")} for a in section_articles],
                "count": len(section_articles)
            })
        section_urls = {u for section in sections for u in section.get("article_urls", [])}
        guide_urls = {u for guide in conf.get("source_guides", []) for u in (guide.get("url"), guide.get("catalogued_url")) if u}
        supplemental_rows = order_topic_rows([a for a in rows if a["url"] not in section_urls and a["url"] not in guide_urls], category)
        if supplemental_rows:
            group_sections.append({
                "id": category + "::supplemental",
                "title": conf.get("supplemental_title", "其他收录内容"),
                "description": conf.get("supplemental_description", ""),
                "articles": [{"title": a["title"], "url": a["url"], "type": a.get("type", "article")} for a in supplemental_rows],
                "count": len(supplemental_rows)
            })
    else:
        ordered_rows = order_topic_rows(rows, category)
        group_sections.append({
            "id": category + "::all",
            "title": "专题文章",
            "description": "该专题未细分目录，展示分类下全部文章。",
            "articles": [{"title": a["title"], "url": a["url"], "type": a.get("type", "article")} for a in ordered_rows],
            "count": len(ordered_rows)
        })
    return {
        "name": conf.get("title", category),
        "count": len(rows),
        "description": conf.get("description", category + " 专题内容。"),
        "url": "/articles/topics/" + slug(category) + "/",
        "sections": group_sections
    }

def render_graph(groups, prefix, aria_label):
    nodes, edges, data = [], [], []
    y = 70
    for group in groups:
        sections = group["sections"]
        group_height = max(1, len(sections)) * 76
        center_y = y + group_height / 2
        category_index = len(data)
        data.append(group)
        nodes.append(
            '<g class="map-node map-category" data-category="' + str(category_index) +
            '" tabindex="0" role="button" aria-label="' + e(group["name"]) + '，' +
            str(group["count"]) + ' 条"><rect x="70" y="' + str(center_y-23) +
            '" width="245" height="46" rx="9"/><text x="86" y="' + str(center_y-2) +
            '">' + e(group["name"]) + '</text><text class="count" x="86" y="' +
            str(center_y+14) + '">' + str(group["count"]) + ' 条</text></g>'
        )
        for section_index, section in enumerate(sections):
            section_y = y + section_index * 76 + 38
            edges.append('<path class="map-edge" d="M315 ' + str(center_y) +
                ' C390 ' + str(center_y) + ',390 ' + str(section_y) +
                ',470 ' + str(section_y) + '"/>')
            nodes.append(
                '<g class="map-node map-section" data-category="' + str(category_index) +
                '" data-section="' + str(section_index) +
                '" tabindex="0" role="button" aria-label="' + e(section["title"]) +
                '，' + str(section["count"]) + ' 条"><rect x="470" y="' +
                str(section_y-23) + '" width="520" height="46" rx="8"/><text x="486" y="' +
                str(section_y-2) + '">' + e(section["title"][:48]) +
                '</text><text class="count" x="486" y="' + str(section_y+14) +
                '">' + str(section["count"]) + ' 条</text></g>'
            )
        y += group_height + 28
    height = y + 20
    data_json = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return (
        '<div class="map-stage" id="' + prefix + 'Stage"><svg id="' + prefix +
        'Graph" viewBox="0 0 1060 ' + str(height) +
        '" role="img" aria-label="' + e(aria_label) + '"><g id="' + prefix +
        'Viewport">' + ''.join(edges) + ''.join(nodes) + '</g></svg></div>' +
        '<div class="map-details card" id="' + prefix +
        'Details" aria-live="polite"><h2>选择一个分类或目录板块</h2><p class="intro">点击左侧节点查看目录，点击右侧节点查看对应内容。</p></div>' +
        '<script>const ' + prefix + 'GraphData=' + data_json + ';</script>'
    )

technology_groups = [
    category_group(category) for category in categories
    if category not in ("ChatBI", "下载资源", "外部文章")
]
project_group = category_group("ChatBI")
resource_conf = TOPICS.get("下载资源", {})
resource_sections = []
resource_urls = set()
for section in resource_conf.get("sections", []):
    entries = order_topic_rows([by_url[u] for u in section.get("article_urls", []) if u in by_url], category)
    resource_urls.update(a["url"] for a in entries)
    resource_sections.append({
        "title": section.get("title", "资源"),
        "description": section.get("description", ""),
        "articles": entries,
        "count": len(entries)
    })
remaining_resources = order_numbered([
    a for a in ARTICLES if a.get("type") == "download" and a["url"] not in resource_urls
])
if remaining_resources:
    resource_sections.append({
        "title": "其他资源",
        "description": "未归入上述资源分组的下载入口。",
        "articles": remaining_resources,
        "count": len(remaining_resources)
    })
resource_total = sum(section["count"] for section in resource_sections)

tech_graph = render_graph(technology_groups, "tech", "技术专题与目录板块关系图")
project_graph = render_graph([project_group], "project", "ChatBI 项目实践篇章关系图")
map_body = (
    '<h1>知识地图</h1><p class="intro">按内容性质分别浏览技术专题、ChatBI 项目实践和下载资源。三类内容各自组织，不混用同一层级。</p>' +
    '<div class="map-tabs" role="tablist" aria-label="内容视图">' +
    '<button type="button" class="map-tab active" data-map-tab="technology" role="tab" aria-selected="true">技术知识地图</button>' +
    '<button type="button" class="map-tab" data-map-tab="project" role="tab" aria-selected="false">ChatBI 项目实践</button>' +
    '<button type="button" class="map-tab" data-map-tab="resources" role="tab" aria-selected="false">文档与下载资源</button></div>' +
    '<section class="map-pane active" id="pane-technology" role="tabpanel"><div class="map-intro"><b>技术专题</b><span>' + str(len(technology_groups)) +
    ' 个技术领域 · ' + str(sum(g["count"] for g in technology_groups)) +
    ' 篇文章</span><p>按技术领域进入专题目录，再查看已整理的系列板块和文章。ChatBI 与下载资源不放入此图。</p></div>' +
    '<div class="map-shell"><div class="map-toolbar"><button type="button" data-zoom="in" data-graph="tech">放大 +</button><button type="button" data-zoom="out" data-graph="tech">缩小 −</button><button type="button" data-zoom="reset" data-graph="tech">重置视图</button><span class="meta">技术领域 → 专题板块 → 文章</span></div>' +
    tech_graph + '</div></section>' +
    '<section class="map-pane" id="pane-project" role="tabpanel" hidden><div class="map-intro"><b>ChatBI 项目实践</b><span>' + str(project_group["count"]) +
    ' 篇文章 · ' + str(len(project_group["sections"])) + ' 个篇章/目录</span><p>以项目开发过程为主线，保留专题导读、第 1 篇至第 11 篇及其分段文章。此图描述系列组织，不代表技术依赖关系。</p></div>' +
    '<div class="map-shell"><div class="map-toolbar"><button type="button" data-zoom="in" data-graph="project">放大 +</button><button type="button" data-zoom="out" data-graph="project">缩小 −</button><button type="button" data-zoom="reset" data-graph="project">重置视图</button><span class="meta">项目系列 → 篇章 → 文章</span></div>' +
    project_graph + '<p class="map-source"><a href="/articles/topics/chatbi/">打开 ChatBI 完整系列目录 →</a></p></div></section>' +
    '<section class="map-pane" id="pane-resources" role="tabpanel" hidden><div class="map-intro"><b>文档与下载资源</b><span>' + str(resource_total) +
    ' 项资源 · ' + str(len(resource_sections)) + ' 个技术分组</span><p>这里收录的是外部平台的下载资源入口，不作为网页文章或技术知识节点。点击资源标题会打开原下载页面。</p></div>' +
    '<div class="resource-grid">' + ''.join(
        '<details class="resource-card"><summary><span class="resource-icon" aria-hidden="true">▤</span><span class="resource-title"><b>' +
        e(section["title"]) + '</b><small>' + str(section["count"]) + ' 项资源</small></span><span class="resource-toggle">＋</span></summary>' +
        '<p class="intro">' + e(section["description"]) + '</p><ul>' +
        ''.join(article_item(a) for a in section["articles"]) + '</ul></details>'
        for section in resource_sections
    ) + '</div><p class="map-source"><a href="/articles/topics/downloads/">打开全部下载资源目录 →</a></p></section>'
)
map_script = r"""<script>
(function(){
  const tabs=[...document.querySelectorAll("[data-map-tab]")];
  tabs.forEach(tab=>tab.addEventListener("click",()=>{
    const name=tab.dataset.mapTab;
    tabs.forEach(item=>{const active=item===tab;item.classList.toggle("active",active);item.setAttribute("aria-selected",String(active));});
    document.querySelectorAll(".map-pane").forEach(pane=>{const active=pane.id==="pane-"+name;pane.hidden=!active;pane.classList.toggle("active",active);});
  }));
  function bindGraph(prefix,data){
    const svg=document.getElementById(prefix+"Graph"),stage=document.getElementById(prefix+"Stage"),view=document.getElementById(prefix+"Viewport"),details=document.getElementById(prefix+"Details");
    if(!svg||!stage||!view||!details)return;
    let scale=1,tx=0,ty=0,drag=null;
    function apply(){view.setAttribute("transform","translate("+tx+" "+ty+") scale("+scale+")");}
    function esc(s){return String(s||"").replace(/[&<>]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;"}[c]));}
    function show(ci,si){
      const group=data[ci];if(!group)return;
      svg.querySelectorAll(".map-node").forEach(n=>n.classList.remove("selected"));
      const selector=si===null?".map-category[data-category='"+ci+"']":".map-section[data-category='"+ci+"'][data-section='"+si+"']";
      const node=svg.querySelector(selector);if(node)node.classList.add("selected");
      const sections=si===null?group.sections:[group.sections[si]];
      let html="<h2>"+esc(group.name)+" · "+group.count+" 条</h2><p>"+esc(group.description)+"</p><p><a href='"+group.url+"'>打开专题目录 →</a></p>";
      sections.forEach(section=>{
        html+="<section><h3>"+esc(section.title)+" · "+section.count+" 条</h3><p class='intro'>"+esc(section.description)+"</p><ul>";
        section.articles.forEach(article=>{
          const kind=article.type==="download"?"<span class='resource-kind'>下载资源</span>":"";
          html+="<li>"+kind+"<a href='"+article.url+"' target='_blank' rel='noopener'>"+esc(article.title)+"</a></li>";
        });
        html+="</ul></section>";
      });
      details.innerHTML=html;
      details.scrollIntoView({behavior:"smooth",block:"start"});
    }
    function zoom(f){scale=Math.max(.45,Math.min(2.5,scale*f));apply();}
    svg.addEventListener("click",event=>{const node=event.target.closest(".map-node");if(node)show(+node.dataset.category,node.dataset.section===undefined?null:+node.dataset.section);});
    svg.addEventListener("keydown",event=>{if((event.key==="Enter"||event.key===" ")&&event.target.classList.contains("map-node")){event.preventDefault();show(+event.target.dataset.category,event.target.dataset.section===undefined?null:+event.target.dataset.section);}});
    stage.addEventListener("pointerdown",event=>{if(event.target.closest(".map-node"))return;drag={x:event.clientX-tx*scale,y:event.clientY-ty*scale};stage.setPointerCapture(event.pointerId);svg.classList.add("dragging");});
    stage.addEventListener("pointermove",event=>{if(!drag)return;tx=(event.clientX-drag.x)/scale;ty=(event.clientY-drag.y)/scale;apply();});
    stage.addEventListener("pointerup",()=>{drag=null;svg.classList.remove("dragging");});
    stage.addEventListener("pointercancel",()=>{drag=null;svg.classList.remove("dragging");});
    document.querySelectorAll("[data-zoom][data-graph='"+prefix+"']").forEach(button=>button.addEventListener("click",()=>{
      const action=button.dataset.zoom;if(action==="in")zoom(1.2);else if(action==="out")zoom(.8333);else{scale=1;tx=0;ty=0;apply();}
    }));
  }
  bindGraph("tech",techGraphData);
  bindGraph("project",projectGraphData);
})();
</script>"""
map_body += map_script
(ROOT/"knowledge-map").mkdir(exist_ok=True)
(ROOT/"knowledge-map"/"index.html").write_text(
    shell("知识地图","分别展示技术专题、ChatBI 项目实践和文档下载资源的内容地图。",BASE+"knowledge-map/",map_body),
    encoding="utf-8"
)

# Cross-topic subject index: use explicit section metadata as well as article titles.
# This is a discovery index, not a claim that keyword matches imply technical dependency.
TAG_TERMS = [
 ("Flink", ["flink"]), ("Flink SQL", ["flink sql"]), ("Text2SQL", ["text2sql"]),
 ("CDC", ["cdc"]), ("SQL", ["sql"]), ("ChatBI", ["chatbi"]), ("LLM", ["llm"]),
 ("元数据", ["元数据"]), ("向量检索", ["向量检索"]), ("Hadoop", ["hadoop"]),
 ("HDFS", ["hdfs"]), ("MapReduce", ["mapreduce"]), ("Hive", ["hive"]),
 ("Impala", ["impala"]), ("HBase", ["hbase"]), ("ZooKeeper", ["zookeeper"]),
 ("Kafka", ["kafka"]), ("Java", ["java"]), ("Spring", ["spring"]),
 ("Prometheus", ["prometheus"]), ("Grafana", ["grafana"]), ("InfluxDB", ["influxdb"]),
 ("Elasticsearch", ["elasticsearch"]), ("ClickHouse", ["clickhouse"]),
 ("DataX", ["datax"]), ("Sqoop", ["sqoop"]), ("NiFi", ["nifi"]),
 ("Spark", ["spark"]), ("Kylin", ["kylin"]), ("Druid", ["druid"]),
 ("Superset", ["superset"])
]
article_context = {a["url"]: a.get("title", "") for a in ARTICLES}
for category, conf in TOPICS.items():
    for section in conf.get("sections", []):
        context = " ".join([category, section.get("title", ""), section.get("description", "")]).casefold()
        for url in section.get("article_urls", []):
            if url in article_context:
                article_context[url] += " " + context
tag_sections, tag_links = [], []
for label, needles in TAG_TERMS:
    matched = [a for a in ARTICLES if any(term in article_context.get(a["url"], "").casefold() for term in needles)]
    if not matched: continue
    anchor = "tag-" + hashlib.sha1(label.encode()).hexdigest()[:10]
    tag_links.append('<a class="topic-card" href="#'+anchor+'"><h2>'+e(label)+'</h2><p>'+str(len(matched))+' 篇跨专题内容</p></a>')
    tag_sections.append('<details class="section" id="'+anchor+'"><summary><b>'+e(label)+'</b> · '+str(len(matched))+' 篇</summary><ul>'+''.join(article_item(a) for a in matched)+'</ul></details>')
tag_body = (
    '<h1>技术主题索引</h1><p class="intro">根据文章标题和专题目录关键词整理，同一篇文章可能出现在多个主题中。</p>' +
    '<div class="grid">' + ''.join(tag_links) + '</div>' + ''.join(tag_sections)
)
(ROOT/"tags").mkdir(exist_ok=True)
(ROOT/"tags"/"index.html").write_text(
    shell("技术主题索引","按文章标题和已确认专题板块关键词聚合的跨专题内容索引。",BASE+"tags/",tag_body),
    encoding="utf-8"
)
sitemap.append(BASE+"tags/")

dated = [a for a in ARTICLES if a.get("published_at")]
dated.sort(key=lambda a:a["published_at"], reverse=True)
items = []
for a in dated[:50]:
    pub = ""
    try: pub = datetime.fromisoformat(a["published_at"].replace("Z","+00:00")).astimezone(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S GMT")
    except ValueError: pass
    items.append('<item><title>'+escape(a["title"])+'</title><link>'+escape(a["url"])+'</link><guid isPermaLink="true">'+escape(a["url"])+'</guid><category>'+escape(a["category"])+'</category>'+('<pubDate>'+pub+'</pubDate>' if pub else '')+'</item>')
rss = '<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>技术知识库｜一瓢一瓢的饮</title><link>'+BASE+'</link><description>技术文章更新。</description><language>zh-CN</language>'+''.join(items)+'</channel></rss>'
(ROOT/"rss.xml").write_text(rss,encoding="utf-8")
(ROOT/"robots.txt").write_text("User-agent: *\nAllow: /\nSitemap: "+BASE+"sitemap.xml\n",encoding="utf-8")
(ROOT/"sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join('<url><loc>'+u+'</loc></url>' for u in sitemap)+'</urlset>',encoding="utf-8")
print("Generated",len(categories),"topic pages, about page, and static discovery files.")
