#!/usr/bin/env python3
"""Generate static, crawlable topic pages and site discovery feeds from source data."""
import hashlib, html, json, re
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
<style>body{{margin:0;background:#f5f7fb;color:#18263b;font:15px/1.7 system-ui,'Microsoft YaHei',sans-serif}}a{{color:#315b89;text-decoration:none}}a:hover{{text-decoration:underline}}.wrap{{width:min(1100px,calc(100% - 32px));margin:auto}}header{{background:#14243b;padding:15px 0}}header a{{color:#fff;margin-right:18px}}main{{padding:28px 0 55px}}h1{{font-size:clamp(27px,4vw,36px);line-height:1.3}}h2{{font-size:18px;margin:0 0 8px}}.intro,.meta,.note{{color:#718096}}.card,.section,.topic-card{{background:#fff;border:1px solid #e3e9f1;border-radius:10px;padding:16px;margin:12px 0}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px}}.section ul{{padding-left:28px}}.article{{padding:7px 0;border-bottom:1px solid #edf1f6}}.article a{{color:#18263b;font-weight:600}}.meta{{font-size:12px}}footer{{padding:20px 0;color:#718096;font-size:12px}}.back-to-top{{position:fixed;right:22px;bottom:22px;z-index:50;width:48px;height:48px;border:1px solid #cbd7e5;border-radius:50%;background:#fff;color:#315b89;box-shadow:0 5px 18px #172b4526;cursor:pointer;font-size:13px;font-weight:700}}.back-to-top[hidden]{{display:none}}@media(max-width:520px){{.back-to-top{{right:14px;bottom:16px;width:42px;height:42px}}}}.map-shell{{background:#fff;border:1px solid #e3e9f1;border-radius:12px;padding:12px;overflow:hidden}}.map-toolbar{{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:4px 0 10px}}.map-toolbar button{{border:1px solid #d8e0eb;background:#fff;border-radius:7px;padding:7px 11px;color:#315b89;cursor:pointer}}.map-stage{{height:min(72vh,780px);min-height:460px;overflow:auto;background:#f8fafc;border:1px solid #edf1f6;border-radius:9px;touch-action:pan-x pan-y}}#knowledgeGraph{{width:1060px;height:auto;max-width:none;display:block;cursor:grab}}#knowledgeGraph.dragging{{cursor:grabbing}}.map-edge{{fill:none;stroke:#c5d2e0;stroke-width:1.6}}.map-category rect{{fill:#e8f0f8;stroke:#7d9cbd;stroke-width:1.5}}.map-section rect{{fill:#fff;stroke:#b8c8d9;stroke-width:1.3}}.map-node{{cursor:pointer}}.map-node text{{font:13px system-ui,'Microsoft YaHei',sans-serif;fill:#263f5d;pointer-events:none}}.map-node .count{{font-size:11px;fill:#718096}}.map-node.selected rect{{stroke:#315b89;stroke-width:3;fill:#edf3fa}}.map-details{{display:grid;grid-template-columns:minmax(0,1fr);gap:8px;margin-top:12px}}.map-details ul{{margin:8px 0;padding-left:24px;max-height:420px;overflow:auto}}.map-details li{{padding:6px 0;border-bottom:1px solid #edf1f6}}@media(max-width:600px){{.map-stage{{height:58vh;min-height:380px}}}}</style></head><body><header><div class="wrap"><a href="/articles/">首页</a><a href="/articles/topics/">全部专题</a><a href="/articles/learning/">系列阅读路线</a><a href="/articles/knowledge-map/">知识地图</a><a href="/articles/rss.xml">RSS</a></div></header><main class="wrap">{body}</main><button class="back-to-top" id="backToTop" type="button" aria-label="返回顶部" title="返回顶部" hidden>↑ 顶部</button><footer class="wrap">技术文章与实践笔记导航 · 正文保留在原发布平台。</footer><script>(function(){{var b=document.getElementById('backToTop');function u(){{b.hidden=window.scrollY<360}}b.addEventListener('click',function(){{window.scrollTo({{top:0,behavior:'smooth'}})}});window.addEventListener('scroll',u,{{passive:true}});u()}})();</script></body></html>"""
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
    # Match the interactive topic view: numbered entries first, then unnumbered;
    # keep the original relative order when serial numbers are equal.
    indexed = list(enumerate(rows))
    indexed.sort(
        key=lambda item: (
            article_number(item[1]) is None,
            article_number(item[1]) or (),
            item[0],
        )
    )
    return [row for _, row in indexed]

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
        section_articles = order_numbered([by_url[url] for url in section.get("article_urls", []) if url in by_url])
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
    supplemental = order_numbered([a for a in rows if a["url"] not in used and a["url"] not in guide_urls])
    if supplemental:
        sections.append('<section class="section"><h2>'+e(conf.get("supplemental_title","其他收录内容"))+'</h2><p class="intro">'+e(conf.get("supplemental_description"))+'</p><ul>'+''.join(map(article_item,supplemental))+'</ul></section>')
    description = conf.get("description", category+" 专题文章与资料目录。")
    body = '<p class="intro">技术专题 / '+e(category)+'</p><h1>'+e(conf.get("title",category))+' 专题</h1><p class="intro">'+e(description)+'</p><p class="note">'+str(len(rows))+' 条收录内容</p>'
    if guides: body += '<div class="card"><b>作者索引</b><p>'+guides+'</p></div>'
    body += ''.join(sections)+'<p><a href="/articles/topics/">返回全部专题</a></p>'
    page_url = BASE+"topics/"+slug(category)+"/"
    target = ROOT/"topics"/slug(category)/"index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(shell(category+"专题",description,page_url,body),encoding="utf-8")
    sitemap.append(page_url)
    topic_cards.append('<a class="topic-card" href="/articles/topics/'+slug(category)+'/"><h2>'+e(category)+'</h2><p>'+e(description)+'</p></a>')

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
        section_articles = order_numbered([by_url[u] for u in section.get("article_urls", []) if u in by_url])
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

# Draw a navigable hierarchy from the verified category/section/article structure.
# Article links remain in the detail panel so the graph stays readable at this scale.
map_nodes, map_edges, graph_categories = [], [], []
map_y = 70
for category in categories:
    conf = TOPICS.get(category, {})
    rows = [a for a in ARTICLES if a["category"] == category]
    sections = conf.get("sections", [])
    group_sections = []
    if sections:
        for section in sections:
            section_articles = [by_url[u] for u in section.get("article_urls", []) if u in by_url]
            group_sections.append({
                "id": category + "::" + section.get("id", section.get("title", "")),
                "title": section.get("title", "专题板块"),
                "description": section.get("description", ""),
                "articles": [{"title": a["title"], "url": a["url"], "type": a.get("type", "article")} for a in section_articles],
                "count": len(section_articles)
            })
        section_urls = {u for section in sections for u in section.get("article_urls", [])}
        guide_urls = {u for guide in conf.get("source_guides", []) for u in (guide.get("url"), guide.get("catalogued_url")) if u}
        supplemental_rows = order_numbered([a for a in rows if a["url"] not in section_urls and a["url"] not in guide_urls])
        if supplemental_rows:
            group_sections.append({
                "id": category + "::supplemental",
                "title": conf.get("supplemental_title", "其他收录内容"),
                "description": conf.get("supplemental_description", ""),
                "articles": [{"title": a["title"], "url": a["url"], "type": a.get("type", "article")} for a in supplemental_rows],
                "count": len(supplemental_rows)
            })
    else:
        group_sections.append({
            "id": category + "::all",
            "title": "专题文章",
            "description": "该专题未细分目录，展示分类下全部文章。",
            "articles": [{"title": a["title"], "url": a["url"], "type": a.get("type", "article")} for a in rows],
            "count": len(rows)
        })
    group_height = max(1, len(group_sections)) * 76
    cat_y = map_y + group_height / 2
    cat_index = len(graph_categories)
    graph_categories.append({
        "name": category, "count": len(rows),
        "description": conf.get("description", ""),
        "url": "/articles/topics/" + slug(category) + "/",
        "sections": group_sections
    })
    map_nodes.append('<g class="map-node map-category" data-category="' + str(cat_index) + '" tabindex="0" role="button" aria-label="' + e(category) + '专题，' + str(len(rows)) + '篇"><rect x="70" y="' + str(cat_y-23) + '" width="245" height="46" rx="9"/><text x="86" y="' + str(cat_y-2) + '">' + e(category) + '</text><text class="count" x="86" y="' + str(cat_y+14) + '">' + str(len(rows)) + ' 篇</text></g>')
    for si, section in enumerate(group_sections):
        sy = map_y + si * 76 + 38
        map_edges.append('<path class="map-edge" d="M315 ' + str(cat_y) + ' C390 ' + str(cat_y) + ',390 ' + str(sy) + ',470 ' + str(sy) + '"/>')
        map_nodes.append('<g class="map-node map-section" data-category="' + str(cat_index) + '" data-section="' + str(si) + '" tabindex="0" role="button" aria-label="' + e(section["title"]) + '，' + str(section["count"]) + '篇"><rect x="470" y="' + str(sy-23) + '" width="520" height="46" rx="8"/><text x="486" y="' + str(sy-2) + '">' + e(section["title"][:48]) + '</text><text class="count" x="486" y="' + str(sy+14) + '">' + str(section["count"]) + ' 篇</text></g>')
    map_y += group_height + 28

graph_height = map_y + 20
graph_data = json.dumps(graph_categories, ensure_ascii=False).replace("</", "<\\/")
map_body = (
    '<h1>技术知识地图</h1><p class="intro">从技术分类进入专题板块，再查看板块内的文章。点击节点可展开内容。</p>' +
    '<div class="map-shell"><div class="map-toolbar"><button type="button" id="mapZoomIn">放大 +</button><button type="button" id="mapZoomOut">缩小 −</button><button type="button" id="mapReset">重置视图</button><span class="meta">分类 → 专题板块 → 文章</span></div>' +
    '<div class="map-stage" id="mapStage"><svg id="knowledgeGraph" viewBox="0 0 1060 ' + str(graph_height) + '" role="img" aria-label="技术分类与专题板块关系图"><g id="mapViewport">' + ''.join(map_edges) + ''.join(map_nodes) + '</g></svg></div>' +
    '<div class="map-details card" id="mapDetails" aria-live="polite"><h2>选择一个技术分类或专题板块</h2><p class="intro">左侧节点代表技术分类，右侧节点代表已配置专题板块。</p></div></div>' +
    '<script>const graphData = ' + graph_data + ';(function(){const svg=document.getElementById("knowledgeGraph"),stage=document.getElementById("mapStage"),view=document.getElementById("mapViewport"),details=document.getElementById("mapDetails");let scale=1,tx=0,ty=0,drag=null;function apply(){view.setAttribute("transform","translate("+tx+" "+ty+") scale("+scale+")")}function esc(s){return String(s||"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;","\\"":"&quot;"}[c]))}function show(ci,si){const cat=graphData[ci];if(!cat)return;document.querySelectorAll(".map-node").forEach(n=>n.classList.remove("selected"));const selector=si===null?".map-category[data-category=\\""+ci+"\\"]":".map-section[data-category=\\""+ci+"\\"][data-section=\\""+si+"\\"]";const node=document.querySelector(selector);if(node)node.classList.add("selected");const sections=si===null?cat.sections:[cat.sections[si]];let html="<h2>"+esc(cat.name)+" · "+cat.count+" 篇</h2><p>"+esc(cat.description)+"</p><p><a href=\\""+cat.url+"\\">打开专题目录 →</a></p>";sections.forEach(s=>{html+="<section><h3>"+esc(s.title)+" · "+s.count+" 篇</h3><p class=\\"intro\\">"+esc(s.description)+"</p><ul>";s.articles.forEach(a=>{html+="<li><a href=\\""+a.url+"\\" target=\\"_blank\\" rel=\\"noopener\\">"+esc(a.title)+"</a></li>"});html+="</ul></section>"});details.innerHTML=html}function zoom(f){scale=Math.max(.45,Math.min(2.5,scale*f));apply()}document.getElementById("mapZoomIn").addEventListener("click",()=>zoom(1.2));document.getElementById("mapZoomOut").addEventListener("click",()=>zoom(.8333));document.getElementById("mapReset").addEventListener("click",()=>{scale=1;tx=0;ty=0;apply()});svg.addEventListener("click",e=>{const n=e.target.closest(".map-node");if(n)show(+n.dataset.category,n.dataset.section===undefined?null:+n.dataset.section)});svg.addEventListener("keydown",e=>{if((e.key==="Enter"||e.key===" ")&&e.target.classList.contains("map-node")){e.preventDefault();show(+e.target.dataset.category,e.target.dataset.section===undefined?null:+e.target.dataset.section)}});stage.addEventListener("pointerdown",e=>{if(e.target.closest(".map-node"))return;drag={x:e.clientX-tx*scale,y:e.clientY-ty*scale};stage.setPointerCapture(e.pointerId);svg.classList.add("dragging")});stage.addEventListener("pointermove",e=>{if(!drag)return;tx=(e.clientX-drag.x)/scale;ty=(e.clientY-drag.y)/scale;apply()});stage.addEventListener("pointerup",()=>{drag=null;svg.classList.remove("dragging")});stage.addEventListener("pointercancel",()=>{drag=null;svg.classList.remove("dragging")});})();</script>'
)
(ROOT/"knowledge-map").mkdir(exist_ok=True)
(ROOT/"knowledge-map"/"index.html").write_text(
    shell("技术知识地图","按技术分类、专题板块和文章归属展示的可交互知识地图。",BASE+"knowledge-map/",map_body),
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
print("Generated",len(categories),"topic pages and static discovery files.")
