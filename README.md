# 技术文章导航

本仓库提供技术文章索引。文章正文保留在 CSDN 或原发布平台，本仓库维护链接、标题、分类和导航页面。

## 如何维护文章

**日常只需要编辑 `data/articles.json`，不要手工修改压缩文件。**

打开 [data/articles.json](data/articles.json)，每篇文章对应一个对象：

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
| `url` | 原文或下载资源链接 | 必填，不能重复 |
| `title` | 页面显示标题 | 必填，尽量使用原文完整标题 |
| `category` | 分类名称 | 必填；文章沿用已有技术分类，下载资源使用 `下载资源`，外部链接使用 `外部文章` |
| `type` | 内容类型 | `article`、`download` 或 `external` |
| `title_status` | 标题核实状态 | 可选；人工确认可填 `from_owner_confirmation`，待核实填 `needs_verification` |
| `published_at` | 原文发布时间 | 可选，建议使用 `YYYY-MM-DD` |

### 新增文章

1. 在 `articles` 数组末尾复制一个对象。
2. 修改链接、标题、分类和类型。
3. 如果知道原文发布时间，填写 `published_at`。
4. 保存并提交到 `main` 分支。

### 修改或删除文章

- 修改标题、分类或链接：编辑对应对象。
- 删除文章：删除对应对象；不要只删除其中某个字段。
- 调整分类：只有确认原始分类确实有误时才调整。

### GitHub 网页端编辑

1. 打开仓库中的 `data/articles.json`。
2. 点击铅笔图标编辑。
3. 修改后点击 **Commit changes**。
4. 提交后网站会读取更新后的数据；等待 GitHub Pages 完成发布后刷新网页。

## 数据校验与排序\n\n每次修改 `data/articles.json` 都会触发 GitHub Actions 校验，检查必填字段、HTTPS 链接、重复 URL、内容类型和日期格式。校验结果可在仓库的 Actions 页面查看。\n\n当前迁移的 565 条记录尚未补入发布时间；因此目前全部文章仍按原始清单顺序显示。后续逐步补充 `published_at` 后，列表才会体现真实发布时间排序。\n\n## 文件说明

- `data/articles.json`：人工维护的唯一数据源。
- `data/articles.json.gz.b64`：旧版压缩数据，迁移完成后不再作为维护入口。
- `index.html`：静态导航页面。
- `.github/workflows/`：自动化工作流。

## 数据口径

初始数据来自整理时提供的 URL 清单。原始清单有 566 条 URL，按 URL 完全一致去重后为 565 条：

- 493 条 CSDN 文章链接
- 69 条 CSDN 下载资源链接
- 3 条外部链接

原有分类以最初整理的清单为准。缺少标题的记录应明确标记待核实，不要根据 URL 或文章 ID 猜测标题。
