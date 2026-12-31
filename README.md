# 技术文章导航

本仓库提供技术文章索引。文章正文保留在 CSDN 或原发布平台，本仓库维护链接、标题、分类和导航页面。

## 如何维护文章

**日常只需要编辑 `data/catalog.json`。文章信息和专题组织配置都在这个文件中维护。**

文件顶层包含 `articles` 和 `topics` 两部分：`articles` 维护文章基本信息，`topics` 维护专题说明、系列目录、篇章和文章归属。新增文章必须填写 `published_at`；如果需要将文章放入特定系列篇章，还需要在同一文件的 `topics` 对应章节 `article_urls` 中加入该 URL。

```json
{
  "url": "https://blog.csdn.net/用户名/article/details/文章ID",
  "title": "文章完整标题",
  "category": "Hadoop",
  "type": "article",
  "title_status": "from_owner_confirmation",
  "published_at": "2026-12-30"
}
```

字段说明：

| 字段 | 含义 | 规则 |
|---|---|---|
| `url` | 原文或资源链接 | 必填，不能重复，使用 HTTPS |
| `title` | 页面显示标题 | 必填，使用完整标题 |
| `category` | 分类名称 | 必填；文章沿用现有分类，下载资源使用 `下载资源`，外部链接使用 `外部文章` |
| `type` | 内容类型 | 必填：`article`、`download` 或 `external` |
| `title_status` | 标题核实状态 | 可选；人工确认可填 `from_owner_confirmation`，待核实填 `needs_verification` |
| `published_at` | 原文发布时间 | **新增记录必填**，使用 `YYYY-MM-DD` 或 ISO 8601 日期时间 |

### 时间字段的填写原则

- `published_at` 填原文实际发布时间，不要填写文章 ID，也不要用编辑或提交 GitHub 的时间代替。
- 如果页面能查到发布时间，按页面显示填写。
- 当前迁移的 565 条历史记录暂时无法从原始索引确认发布时间，因此统一保留 `"published_at": null`，并标记 `"date_status": "legacy_unknown"`。这表示历史日期尚未核实，不代表文章没有发布时间。
- 新增记录不要复制历史记录的 `date_status` 字段；填写真实的 `published_at` 即可。

### 新增文章

1. 在 `articles` 数组末尾复制一条记录。
2. 修改链接、标题、分类和类型。
3. 填写原文发布时间 `published_at`。
4. 保存并提交到 `main` 分支。

### 修改或删除文章

- 修改标题、分类或链接：编辑对应对象。
- 删除文章：删除对应对象。
- 调整分类：只有确认原始分类确实有误时才调整。

### GitHub 网页端编辑

1. 打开仓库中的 `data/catalog.json`。
2. 点击铅笔图标编辑。
3. 修改后点击 **Commit changes**。
4. GitHub Actions 自动校验数据；校验通过后等待 GitHub Pages 发布完成，再刷新网站。

## 排序规则

“全部文章”默认按标题中的数字编号正序排列，采用数值比较（例如 2 排在 10 前面）；未编号文章排在有编号文章之后。用户也可以切换为按发布时间倒序或按标题名称排序。清空筛选后恢复编号正序。专题内文章按标题编号正序排列；编号相同的条目保持原有相对顺序，未编号条目排在后面。

## 数据校验

每次修改 `data/catalog.json` 都会触发 GitHub Actions，检查文章必填字段、HTTPS 链接、重复 URL、内容类型、日期格式、分类配置、专题引用链接、跨分类引用声明、目录锚点及篇章结构。除标记为 `legacy_unknown` 的历史记录外，`published_at` 必须填写有效 ISO 8601 日期或时间。

## 文件说明

- `data/catalog.json`：唯一人工维护的数据源，包含文章数据和专题结构。
- `data/articles.json.gz.b64`：历史压缩备份，不参与网站运行或日常维护。
- `index.html`：静态导航页面。
- `.github/workflows/`：自动化校验和部署工作流。
- `about/`：关于本站页面，由静态生成脚本自动生成。

## 数据口径

初始数据共 565 条唯一 URL：

- 493 条 CSDN 文章链接
- 69 条 CSDN 下载资源链接
- 3 条外部链接

原有分类以最初整理的清单为准。缺少标题的记录应明确标记待核实，不要根据 URL 或文章 ID 猜测标题。


## 网站功能

- 全文检索：支持按标题、分类、文章 ID 和 URL 搜索。
- 组合筛选：可同时按分类、文章类型和阅读状态筛选。
- 排序：全部文章默认按标题编号正序，另支持发布时间倒序和标题名称排序；专题内按标题编号正序，编号相同的条目保持原有相对顺序。
- 专题导航：每个原始技术分类均可进入对应专题，首页只展示部分专题入口，完整目录可在“专题”中查看；ChatBI 保留独立专题入口。
- 最近更新：有已确认 `published_at` 的文章按原文发布时间倒序；历史文章没有日期时，侧栏优先按 ChatBI 标题中的“第 N 篇”编号倒序展示，同篇内保持原始清单顺序。不用 GitHub 提交时间或文章 ID 代替发布时间。
- 阅读进度：已读状态保存在当前浏览器的 localStorage，不上传、不跨设备同步。
- 相关专题：专题详情页提供其他技术分类入口。
- 访问统计：Umami 自动统计页面访问；首页与静态专题页均通过 `article_click` 事件记录原文点击，并附带文章分类、内容类型、页面位置等属性。CSDN 原文点击同时写入 Cloudflare D1，供站内近30天点击榜使用；该数据代表站内外链点击，不等于原平台阅读量。
- 统计排除：页脚提供“关闭本浏览器统计”入口，打开 `?analytics=off` 后在当前浏览器写入 `siteAnalyticsOptOut`，后续页面访问、原文点击不再发送 Umami 或 Cloudflare 统计；打开 `?analytics=on` 可恢复。该设置仅作用于当前浏览器，不会清除此前已记录的数据。
- 原文入口：静态专题页为每条可访问文章提供明确的“阅读原文”入口；ChatBI 专题额外展示 CSDN 专栏入口及公开统计快照（53篇、21,415阅读、363收藏，采集于2026-12-30）。该快照不是实时数据，且与本站56条ChatBI索引记录口径不同。
- 文章外链监控：由 Cloudflare Worker 按 Cron 定时调度，使用 D1 记录检查结果；仅 HTTP 2xx 计为成功。每日成功检查目标按原文发布日期动态递减：发布后 30 天内每天 8 次，此后每满 1 个日历月减少 1 次，依次降至 0 次后停止；无有效发布日期不检查。监控按北京时间统计，后台“链接监控”页面展示每日目标、成功次数和检查状态。



### 搜索引擎与外部传播

- 首页和静态专题页提供独立的页面标题、摘要、规范链接（canonical）、Open Graph / Twitter 分享元信息及 Schema.org 结构化数据。
- 静态专题页使用 `CollectionPage`、`BreadcrumbList` 和目录 `ItemList` 描述页面主题及文章索引关系；这些标记用于帮助搜索引擎理解页面，不保证获得特定搜索排名或富媒体展示。
- `robots.txt` 指向自动生成的 `sitemap.xml`；RSS 提供最近更新的文章入口。
- 站长平台验证、站点地图提交及索引状态检查需要站点所有者在 Google Search Console、Bing Webmaster Tools 中完成。
- 外部推广应以发布有实际内容的技术总结、教程和问答为主，再链接到对应专题；不建议批量发布重复广告或购买低质量外链。

### 热门文章统计说明

热门文章统计独立使用 Cloudflare Workers + D1，不依赖 Umami API。Umami 继续负责页面访问统计；Worker 接收文章点击事件，D1 按文章 URL 和日期聚合点击量，首页读取近 30 天真实点击排名，并同时显示累计点击量。

#### Cloudflare 部署

1. 在 Cloudflare 创建 D1 数据库，名称为 `articles-analytics-db`。
2. 打开该数据库的 SQL Console，执行仓库中的 `cloudflare/schema.sql`。
3. 创建一个 Worker（建议命名 `articles-analytics`），将 `cloudflare/worker.js` 的完整内容粘贴到 Worker 编辑器并部署。
4. 在 Worker 的 Settings → Bindings 中添加 D1 database binding：
   - Variable name：`DB`
   - D1 database：`articles-analytics-db`
5. Worker 重新部署后，记录其 `workers.dev` URL。网站接入时只需要公开的 Worker URL，不需要把 Cloudflare API Token 或其他密钥写入网站。

Worker 提供两个接口：
- `POST /click`：请求体为 `{"url":"https://..."}`，记录一次文章点击。
- `GET /popular?days=30&limit=8`：返回近 N 天点击量及累计点击量排名。

接口仅接受来自 `https://alanchanchn.github.io` 的浏览器 Origin，并限制可统计的文章域名；不保存访客 IP、Cookie 或个人身份信息。Origin/CORS 校验不是身份认证，公开接口仍可能受到伪造请求或自动化流量影响，因此热门榜应理解为站内点击热度，而非去重访客数或 CSDN 原文阅读量。
