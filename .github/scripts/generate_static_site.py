#!/usr/bin/env python3
"""Generate static, crawlable topic pages and site discovery feeds from source data."""
import hashlib, html, json
from pathlib import Path
from datetime import datetime, timezone
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[2]
ARTICLES = json.loads((ROOT / "data/articles.json").read_text(encoding="utf-8"))["articles"]
TOPICS = json.loads((ROOT / "data/topic-structure.json").read_text(encoding="utf-8")).get("topics", {})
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
def shell(title, desc, canonical, body):
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}｜技术知识库</title><meta name="description" content="{e(desc[:155])}"><link rel="canonical" href="{canonical}"><meta name="robots" content="index,follow">
<meta property="og:type" content="website"><meta property="og:site_name" content="技术知识库｜一瓢一瓢的饮"><meta property="og:title" content="{e(title)}｜技术知识库"><meta property="og:description" content="{e(desc[:200])}"><meta property="og:url" content="{canonical}"><meta name="twitter:card" content="summary"><link rel="alternate" type="application/rss+xml" title="技术知识库 RSS" href="/articles/rss.xml">
<style>body{{margin:0;background:#f5f7fb;color:#18263b;font:15px/1.7 system-ui,'Microsoft YaHei',sans-serif}}a{{color:#315b89;text-decoration:none}}a:hover{{text-decoration:underline}}.wrap{{width:min(1100px,calc(100% - 32px));margin:auto}}header{{background:#14243b;padding:15px 0}}header a{{color:#fff;margin-right:18px}}main{{padding:28px 0 55px}}h1{{font-size:clamp(27px,4vw,36px);line-height:1.3}}h2{{font-size:18px;margin:0 0 8px}}.intro,.meta,.note{{color:#718096}}.card,.section,.topic-card{{background:#fff;border:1px solid #e3e9f1;border-radius:10px;padding:16px;margin:12px 0}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px}}.section ol{{padding-left:28px}}.article{{padding:7px 0;border-bottom:1px solid #edf1f6}}.article a{{color:#18263b;font-weight:600}}.meta{{font-size:12px}}footer{{padding:20px 0;color:#718096;font-size:12px}}</style></head><body><header><div class="wrap"><a href="/articles/">首页</a><a href="/articles/topics/">全部专题</a><a href="/articles/learning/">系列阅读路线</a><a href="/articles/knowledge-map/">知识地图</a><a href="/articles/rss.xml">RSS</a></div></header><main class="wrap">{body}</main><footer class="wrap">技术文章与实践笔记导航 · 正文保留在原发布平台。</footer></body></html>"""
def article_item(a):
    kind = {"download":"下载资源","external":"外部文章"}.get(a.get("type"), "文章")
    date = str(a.get("published_at") or "")[:10]
    return '<li class="article"><a href="'+e(a["url"])+'" target="_blank" rel="noopener">'+e(a["title"])+'</a><div class="meta">'+kind+(" · "+e(date) if date else "")+'</div></li>'

by_url = {a["url"]:a for a in ARTICLES}
categories = list(dict.fromkeys(a["category"] for a in ARTICLES))
sitemap = [BASE, BASE+"topics/", BASE+"learning/", BASE+"knowledge-map/"]
topic_cards = []
for category in categories:
    conf = TOPICS.get(category, {})
    rows = [a for a in ARTICLES if a["category"] == category]
    used, sections = set(), []
    for section in conf.get("sections", []):
        entries, catalog = [], section.get("catalog_entries", [])
        for url in section.get("article_urls", []):
            article = by_url.get(url)
            if not article: continue
            for item in catalog:
                if item.get("before_url") == url:
                    entries.append('<li class="article">'+e(item.get("title"))+' <span class="meta">（无链接目录项）</span></li>')
            entries.append(article_item(article)); used.add(url)
            for item in catalog:
                if item.get("after_url") == url:
                    entries.append('<li class="article">'+e(item.get("title"))+' <span class="meta">（无链接目录项）</span></li>')
        if not entries:
            entries = ['<li class="article">'+e(x.get("title"))+' <span class="meta">（无链接目录项）</span></li>' for x in catalog]
        sections.append('<section class="section"><h2>'+e(section.get("title"))+'</h2><p class="intro">'+e(section.get("description"))+'</p><ol>'+''.join(entries)+'</ol></section>')
    guides = ' '.join('<a href="'+e(g.get("url"))+'" target="_blank" rel="noopener">'+e(g.get("title","作者索引"))+' ↗</a>' for g in conf.get("source_guides",[]) if g.get("url"))
    guide_urls = {u for g in conf.get("source_guides",[]) for u in (g.get("url"),g.get("catalogued_url")) if u}
    supplemental = [a for a in rows if a["url"] not in used and a["url"] not in guide_urls]
    if supplemental:
        sections.append('<section class="section"><h2>'+e(conf.get("supplemental_title","其他收录内容"))+'</h2><p class="intro">'+e(conf.get("supplemental_description"))+'</p><ol>'+''.join(map(article_item,supplemental))+'</ol></section>')
    description = conf.get("description", category+" 专题文章与资料目录。")
    body = '<p class="intro">技术专题 / '+e(category)+'</p><h1>'+e(conf.get("title",category))+' 专题</h1><p class="intro">'+e(description)+'</p><p class="note">'+str(len(rows))+' 条收录内容 · 目录顺序沿用专题配置</p>'
    if guides: body += '<div class="card"><b>作者索引</b><p>'+guides+'</p></div>'
    body += '<p class="note">无链接目录项仅作结构展示，不会生成虚构文章地址。</p>'+''.join(sections)+'<p><a href="/articles/topics/">返回全部专题</a></p>'
    page_url = BASE+"topics/"+slug(category)+"/"
    target = ROOT/"topics"/slug(category)/"index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(shell(category+"专题",description,page_url,body),encoding="utf-8")
    sitemap.append(page_url)
    topic_cards.append('<a class="topic-card" href="/articles/topics/'+slug(category)+'/"><h2>'+e(category)+'</h2><p>'+e(description)+'</p></a>')

cards = '<div class="grid">' + ''.join(topic_cards) + '</div>'
(ROOT/"topics").mkdir(exist_ok=True)
(ROOT/"topics"/"index.html").write_text(shell("全部技术专题","按技术领域和作者系列索引浏览全部专题。",BASE+"topics/",'<h1>全部技术专题</h1><p class="intro">专题页由文章索引与专题结构配置生成。</p>'+cards),encoding="utf-8")
learning_body = '<h1>专题系列阅读路线</h1><p class="intro">只沿用作者已有系列目录、明确标题编号和专题原始顺序；不额外推断跨专题依赖。独立参考文章与下载资源作为查阅入口，不强行组成课程。</p>'+cards
(ROOT/"learning").mkdir(exist_ok=True)
(ROOT/"learning"/"index.html").write_text(shell("专题系列阅读路线","按作者已有系列目录整理的技术阅读入口。",BASE+"learning/",learning_body),encoding="utf-8")
map_body = '<h1>技术知识地图</h1><p class="intro">以现有技术分类和专题为节点。现有资料能够确认专题内部的目录关系；不同专题之间没有经过核实的统一依赖模型，因此不绘制虚构的前置关系。</p>'+cards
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
        section_articles = [by_url[u] for u in section.get("article_urls", []) if u in by_url]
        if section_articles:
            article_list = '<ol>' + ''.join(article_item(a) for a in section_articles) + '</ol>'
        else:
            article_list = '<p class="meta">当前目录没有可访问的文章链接。</p>'
        route_sections.append(
            '<details class="section" open><summary><b>' + e(section.get("title")) +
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
            '</p><p class="meta">板块顺序严格沿用专题结构配置；配置中的顺序是作者目录顺序或已核实的专题编排，不额外推断技术前置关系。</p>' +
            ''.join(route_sections) + '</section>'
        )
    else:
        learning_cards.append(
            '<section class="card"><h2><a href="/articles/topics/' + slug(category) +
            '/">' + e(category) + '</a></h2><p class="intro">' +
            e(conf.get("description")) +
            '</p><p class="meta">该专题目前没有经过确认的分阶段目录，作为资料入口提供，不虚构学习顺序。</p></section>'
        )
    map_cards.append(
        '<details class="card"><summary><b>' + e(category) + '</b> · ' +
        str(len(rows)) + ' 条文章记录 · ' + str(len(map_sections)) +
        ' 个已配置目录板块</summary><p class="intro">' +
        e(conf.get("description")) + '</p>' +
        ('<ol>' + ''.join(map_sections) + '</ol>' if map_sections else
         '<p class="meta">当前按分类收录，尚无经过确认的内部板块关系。</p>') +
        '<p><a href="/articles/topics/' + slug(category) + '/">查看专题文章目录</a></p></details>'
    )

learning_body = (
    '<h1>专题系列阅读路线</h1><p class="intro">这里展示的是现有专题目录中已经明确的系列、阶段和文章顺序，不是根据技术名称自动拼出的课程。'
    '有作者索引或明确编号的专题按其顺序组织；没有确认阶段的分类只提供资料入口。</p>' +
    '<div class="card"><b>阅读方式</b><p>先看每个专题的简介，再按目录阶段从上到下阅读。分段文章按专题配置顺序排列；'
    '下载资源和未纳入主线的基础文章保留在各自专题页，不擅自插入主线。</p></div>' +
    ''.join(learning_cards)
)
(ROOT/"learning").mkdir(exist_ok=True)
(ROOT/"learning"/"index.html").write_text(
    shell("专题系列阅读路线","依据作者索引和已确认专题目录组织的按专题板块组织的系列阅读入口。",BASE+"learning/",learning_body),
    encoding="utf-8"
)

map_body = (
    '<h1>技术知识地图</h1><p class="intro">地图展示当前知识库真实存在的层级：技术分类 → 已确认的系列/专题板块 → 文章。'
    '它表达的是内容归属和目录组织，不代表不同技术之间的依赖关系、难度顺序或先修要求。</p>' +
    '<div class="card"><b>图谱边界</b><p>只有专题配置中明确记录的板块关系才会展示。跨专题技术关系尚未经过逐项核实，因此不绘制推测性的连线。</p></div>' +
    ''.join(map_cards)
)
(ROOT/"knowledge-map").mkdir(exist_ok=True)
(ROOT/"knowledge-map"/"index.html").write_text(
    shell("技术知识地图","按技术分类、已确认专题板块和文章归属展示的知识目录图谱。",BASE+"knowledge-map/",map_body),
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
    tag_sections.append('<details class="section" id="'+anchor+'"><summary><b>'+e(label)+'</b> · '+str(len(matched))+' 篇</summary><ol>'+''.join(article_item(a) for a in matched)+'</ol></details>')
tag_body = (
    '<h1>技术主题索引</h1><p class="intro">按文章标题及专题目录板块的明确关键词聚合跨专题内容。'
    '同一篇文章可以出现在多个主题下；主题命中表示目录或标题包含相关关键词，不代表完整语义标注或技术依赖。</p>' +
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
rss = '<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>技术知识库｜一瓢一瓢的饮</title><link>'+BASE+'</link><description>最近发布的技术文章索引。发布时间来自原文记录，不代表本站收录时间。</description><language>zh-CN</language>'+''.join(items)+'</channel></rss>'
(ROOT/"rss.xml").write_text(rss,encoding="utf-8")
(ROOT/"robots.txt").write_text("User-agent: *\nAllow: /\nSitemap: "+BASE+"sitemap.xml\n",encoding="utf-8")
(ROOT/"sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join('<url><loc>'+u+'</loc></url>' for u in sitemap)+'</urlset>',encoding="utf-8")
print("Generated",len(categories),"topic pages and static discovery files.")
