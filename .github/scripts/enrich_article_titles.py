#!/usr/bin/env python3
"""Resolve article titles from CSDN's public author-list API and linked-page metadata.

No title is guessed: only titles returned by CSDN or by the linked page itself
replace a placeholder. Failed lookups remain explicitly marked for review.
"""
import html
import json
import re
import time
from datetime import datetime, timezone, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import Counter
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

DATA = "data/articles.json"
API = "https://blog.csdn.net/community/home-api/v1/get-business-list"
UA = "Mozilla/5.0 (compatible; ArticleIndexBot/1.0; +https://github.com/alanchanchn/articles)"

# Titles explicitly confirmed by the site owner.
MANUAL_TITLES = {
    "87813728": "1、Druid（Imply-3.0.4）介绍及部署（centos6.10）、验证",
    "87813732": "2、Druid的入门示例（使用三种不同的方式摄入数据和提交任务）",
    "87813733": "3、Druid的load data 示例（实时kafka数据和离线-本地或hdfs数据）",
    "87813735": "4、java操作druid api",
    "87813739": "5、Druid配置文件详细介绍以及示例",
    "87813747": "6、Druid的Roll up详细介绍及示例",
    "87837719": "1、Apache Sqoop介绍及部署",
    "87837728": "2、sqoop导入（RMDB-mysql、sybase到HDFS-hive）",
    "87837741": "3、Sqoop导出(HDFS到RMDB-mysql)",
    "87837753": "4、Sqoop job任务",
    "87837785": "1、azkaban介绍、三种（solo-server、two-server和multiple-executor）部署方式及验证",
    "87837799": "2、azkaban-3.51.0 任务类型（Jobtypes，详细介绍command、java2种类型及示例）",
    "87837815": "3、azkaban-3.51.0 条件工作流flow和参数传递",
    "87837818": "4、azkaban-3.51.0 通过api进行操作azkaban界面功能",
    "87837877": "1、ClickHouse介绍",
    "87837897": "2、clickhouse安装与简单验证（centos）",
    "87837910": "3、ClickHouse表引擎-MergeTree引擎",
    "87837916": "4、clickhouse的Log系列表引擎、外部集成表引擎和其他特殊的表引擎介绍及使用",
    "87837925": "5、ClickHouse查看数据库容量、表的指标、表分区、数据大小等",
    "87837949": "1、datax3.0部署与验证",
    "87837959": "2、通过datax同步mysql相关-mysql同步到mysql、mysql和hdfs相互同步",
    "87837966": "3、通过datax同步oracle相关-oracle到hdfs",
    "87838074": "4、datax同步sybase相关-sybase到hdfs",
    "87838083": "5、ETL工具的比较(DataPipeline，Kettle，Talend，Informatica，Datax ，Oracle ",
    "87838105": "RESTFUL的实现-springboot2.0版本",
    "87838131": "1、zookeeper3.7.1安装与验证",
    "87838140": "2、zookeeper基本操作及应用示例（shell、java api、应用场景示例）",
    "87838151": "3、zookeeper的选举",
    "87838158": "4、zookeeper的java三种客户端介绍-Curator（crud、事务操作、监听、分布式计数器、分布式锁）",
    "87838164": "5、zookeeper的java -Curator（服务注册与发现）",
    "87838169": "1、通过亿级数据量在hive和impala中查询比较text、orc和parquet性能表现（一）",
    "87838175": "1、通过亿级数据量在hive和impala中查询比较text、orc和parquet性能表现（二）",
    "87838796": "1、kafka（2.12-3.0.0）介绍、部署及验证、基准测试",
    "87838798": "2、java调用kafka api",
    "87838800": "3、kafka重要概念介紹及示例",
    "87838806": "4、kafka分区、副本介绍及示例、高级API与低级API",
    "87838908": "5、kafka监控工具Kafka-Eagle介绍及使用",
    "87838914": "1、nifi-1.9.2介绍、单机部署及简单验证",
    "87838919": "2、NIFI应用示例-GetFile和PutFile应用",
    "87838924": "3、NIFI处理器介绍、FlowFlie常见属性、模板介绍和运行情况信息查看",
    "87838930": "4、NIFI集群部署及验证",
    "87838935": "5、NiFi FileFlow示例和NIFI模板示例",
    "87838936": "6、NIFI应用场景-离线同步Mysql数据到HDFS中",
    "87838937": "7、NIFI综合应用场景-将mysql查询出的json数据转换成txt后存储至HDFS中",
    "87839041": "8、NIFI综合应用场景-NiFi监控MySQL binlog进行实时同步到hive",
    "87839046": "9、NIFI综合应用场景-通过NIFI配置kafka的数据同步",
    "87839074": "1、hadoop3.1.4简单介绍及部署、简单验证",
    "87839082": "2、HDFS操作 - shell客户端",
    "87839084": "3、HDFS的使用（读写、上传、下载、遍历、查找文件、整个目录拷贝、只拷贝文件、列出文件夹下文件、删除文件及目录、获取文件及文件",
    "87839086": "4、HDFS-java操作类HDFSUtil及junit测试（HDFS的常见操作以及HA环境的配置）",
    "87839089": "5、HDFS API的RESTful风格-WebHDFS",
    "87839094": "6、HDFS的HttpFS-代理服务",
    "87839106": "7、大数据中常见的文件存储格式以及hadoop中支持的压缩算法",
    "87839110": "8、HDFS内存存储策略支持和“冷热温”存储",
    "87839168": "9、hadoop高可用HA集群部署及三种方式验证",
    "87839174": "10、HDFS小文件解决方案-Archive",
    "87839181": "11、hadoop环境下的Sequence File的读写与合并",
    "87839184": "12、HDFS Trash垃圾桶回收介绍与示例",
    "87839200": "13、HDFS Snapshot快照",
    "87839204": "14、HDFS 透明加密KMS",
    "87839212": "15、MapReduce介绍及wordcount",
    "87839218": "16、MapReduce的基本用法示例-自定义序列化、排序、分区、分组和topN",
    "87839227": "17、MapReduce的分区Partition介绍",
    "87839234": "18、MapReduce的计数器与通过MapReduce读取-写入数据库示例",
    "87839246": "19、Join操作map side join 和 reduce side join",
    "87839249": "20、MapReduce 工作流介绍",
    "87839256": "21、MapReduce读写SequenceFile、MapFile、ORCFile和ParquetFile文件",
    "87839260": "22、MapReduce使用Gzip压缩、Snappy压缩和Lzo压缩算法写文件和读取相应的文件",
    "87839263": "23、hadoop集群中yarn运行mapreduce的内存、CPU分配调度计算与优化",
    "133433144": "29、Flink SQL之UPDATE、DELETE（3）"
}


def get(url, referer="https://blog.csdn.net/"):
    request = Request(url, headers={
        "User-Agent": UA,
        "Accept": "application/json,text/html,*/*",
        "Referer": referer,
    })
    with urlopen(request, timeout=25) as response:
        return response.read()


def clean_title(value):
    if not value:
        return ""
    value = html.unescape(re.sub(r"<[^>]+>", "", str(value)))
    value = re.sub(r"\s+", " ", value).strip()
    value = re.sub(r"\s*[-_|]\s*CSDN(?:博客|下载)?\s*$", "", value, flags=re.I)
    return value


def account_for(url):
    parsed = urlparse(url)
    host = parsed.hostname or ""
    if host.endswith(".blog.csdn.net"):
        return host.split(".")[0]
    parts = [part for part in parsed.path.split("/") if part]
    return parts[0] if parts else ""


def normalize_post_time(value):
    """Normalize CSDN publication time; naive CSDN times are China Standard Time."""
    if isinstance(value, (int, float)):
        try:
            seconds = value / 1000 if value > 100000000000 else value
            return datetime.fromtimestamp(seconds, timezone.utc).isoformat(timespec="seconds")
        except (OverflowError, OSError, ValueError):
            return ""
    if not isinstance(value, str) or not value.strip():
        return ""
    raw = value.strip()
    china_tz = timezone(timedelta(hours=8))
    for pattern in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(raw, pattern).replace(tzinfo=china_tz).isoformat(timespec="seconds")
        except ValueError:
            pass
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=china_tz)
        return parsed.isoformat(timespec="seconds")
    except ValueError:
        return ""


def fetch_account_titles(username):
    found = {}
    for page in range(1, 31):
        params = {
            "page": page, "size": 100, "businessType": "blog", "orderby": "",
            "noMore": "false", "year": "", "month": "", "username": username,
        }
        url = API + "?" + urlencode(params)
        try:
            payload = json.loads(get(url).decode("utf-8", "replace"))
            data = payload.get("data") or {}
            items = data.get("list") or []
            if not items:
                break
            for item in items:
                article_id = str(item.get("articleId") or item.get("id") or "")
                title = clean_title(item.get("title"))
                if article_id:
                    found[article_id] = {
                        "title": title,
                        "published_at": normalize_post_time(item.get("postTime")),
                    }
            # CSDN may set noMore prematurely even when a full page is returned.
            if len(items) < 20 and data.get("noMore") is True:
                break
        except Exception as exc:
            print(f"[WARN] CSDN API {username} page {page}: {exc}", flush=True)
            break
        time.sleep(0.6)
    print(f"[INFO] {username}: fetched {len(found)} article titles", flush=True)
    return found


def fetch_page_title(url):
    parsed = urlparse(url)
    referer = f"{parsed.scheme}://{parsed.netloc}/"
    try:
        document = get(url, referer).decode("utf-8", "replace")
        patterns = (
            r'<meta[^>]+property="og:title"[^>]+content="([^"]+)',
            r'<meta[^>]+content="([^"]+)"[^>]+property="og:title"',
            r'<title[^>]*>(.*?)</title>',
        )
        for pattern in patterns:
            match = re.search(pattern, document, re.I | re.S)
            if match:
                title = clean_title(match.group(1))
                if title:
                    return title
    except Exception as exc:
        print(f"[WARN] page metadata {url}: {exc}", flush=True)
    return ""


def main():
    with open(DATA, "r", encoding="utf-8") as source:
        document = json.load(source)
    # Work with the legacy positional row shape internally; the maintained
    # JSON file itself remains a readable list of named fields.
    rows = [
        [
            item["url"],
            item["title"],
            item["category"],
            item["type"],
            item.get("title_status", ""),
            item.get("published_at"),
            item.get("date_status", ""),
        ]
        for item in document["articles"]
    ]

    accounts = sorted({account_for(row[0]) for row in rows if row[3] == "article"})
    title_maps = {username: fetch_account_titles(username) for username in accounts}

    # Legacy CSDN subdomains can be aliases of the same author account.
    # Article IDs are globally unique, so match against the union of returned IDs.
    all_titles = {}
    for titles in title_maps.values():
        all_titles.update(titles)

    updated_manual = 0
    updated_api = 0
    updated_page = 0
    updated_dates = 0
    unresolved = []

    # Only the three external links are fetched here. CSDN download pages
    # return HTTP 521 from the public runner, so do not repeatedly request them.
    page_candidates = [
        row for row in rows
        if row[3] == "external" and (
            row[4] == "needs_verification"
            or "标题待核实" in (row[1] or "")
            or (row[1] or "").startswith(("文章 ", "下载资源 ", "外部文章 "))
        )
    ]
    # A single article may be absent from the author-list API (for example,
    # an old/private/deleted post). Try its own public page before leaving it unresolved.
    for row in rows:
        if row[3] != "article":
            continue
        article_match = re.search(r"/(?:article/details/|article/)(\d+)", row[0])
        if article_match and article_match.group(1) not in all_titles:
            page_candidates.append(row)
    page_titles = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = {pool.submit(fetch_page_title, row[0]): row[0] for row in page_candidates}
        for future in as_completed(futures):
            url = futures[future]
            try:
                page_titles[url] = future.result()
            except Exception as exc:
                print(f"[WARN] page title lookup {url}: {exc}", flush=True)
                page_titles[url] = ""

    for row in rows:
        url, old_title, category, kind, status = row[:5]
        current = old_title or ""
        placeholder = (
            status == "needs_verification"
            or "标题待核实" in current
            or current.startswith(("文章 ", "下载资源 ", "外部文章 "))
        )

        if kind == "article":
            match = re.search(r"/(?:article/details/|article/)(\d+)", url)
            article_id = match.group(1) if match else ""
            manual_title = MANUAL_TITLES.get(article_id)
            metadata = all_titles.get(article_id) or {}
            title = manual_title or metadata.get("title", "")
            api_date = metadata.get("published_at", "")
            if api_date and (not row[5] or row[6] == "from_csdn_api") and row[5] != api_date:
                row[5] = api_date
                row[6] = "from_csdn_api"
                updated_dates += 1
            if manual_title and (placeholder or not current):
                row[1] = manual_title
                row[4] = "from_owner_confirmation"
                updated_manual += 1
            elif title and (placeholder or not current):
                row[1] = title
                row[4] = "from_csdn_api"
                updated_api += 1
        elif kind == "download":
            download_match = re.search(r"/(\d+)(?:[/?#]|$)", url)
            download_id = download_match.group(1) if download_match else ""
            manual_title = MANUAL_TITLES.get(download_id)
            if manual_title and (placeholder or not current):
                row[1] = manual_title
                row[4] = "from_owner_confirmation"
                updated_manual += 1

        elif kind in ("external", "article") and placeholder:
            title = page_titles.get(url, "")
            if title:
                row[1] = title
                row[4] = "from_page"
                updated_page += 1

        if row[4] == "needs_verification":
            unresolved.append({"url": url, "title": row[1], "type": kind})

    counts = Counter(row[3] for row in rows)
    document["counts"] = {
        "total_unique_urls": len(rows),
        "articles": counts["article"],
        "downloads": counts["download"],
        "external": counts["external"],
    }

    document["articles"] = [
        {
            "url": row[0],
            "title": row[1],
            "category": row[2],
            "type": row[3],
            "title_status": row[4],
            "published_at": row[5],
            **({"date_status": row[6]} if len(row) > 6 and row[6] else {}),
        }
        for row in rows
    ]
    with open(DATA, "w", encoding="utf-8") as output:
        json.dump(document, output, ensure_ascii=False, indent=2)
        output.write("\n")

    report = {
        "updated_from_owner_confirmation": updated_manual,
        "updated_from_csdn_api": updated_api,
        "updated_from_page": updated_page,
        "updated_publication_dates_from_csdn_api": updated_dates,
        "publication_dates_still_unknown": sum(1 for row in rows if not row[5]),
        "unresolved_count": len(unresolved),
        "unresolved": unresolved,
    }
    with open("data/title_enrichment_report.json", "w", encoding="utf-8") as output:
        json.dump(report, output, ensure_ascii=False, indent=2)

    print(
        f"[DONE] total={len(rows)} manual={updated_manual} api={updated_api} "
        f"page={updated_page} unresolved={len(unresolved)}",
        flush=True,
    )


if __name__ == "__main__":
    main()
