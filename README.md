# 技术文章导航

本仓库提供 alanchanchn 已发布技术文章的公开索引。文章正文仍保留在 CSDN 或原发布平台，本仓库只保存链接、分类和导航页面。

## 页面功能

- 文章关键词搜索（标题、分类、文章 ID 和 URL）
- 按技术分类、资源类型和标题核实状态筛选
- 分页浏览
- 技术分类入口与 ChatBI 专题目录
- 点击条目后在新窗口打开原始文章或资源

## 文件结构

- `index.html`：完整静态导航页面（样式和交互脚本内嵌）
- `data/articles.json.gz.b64`：压缩后的文章索引数据，浏览器端解压
- `.nojekyll`：关闭 GitHub Pages 的 Jekyll 处理

## 数据口径

数据来自整理时提供的 URL 清单。原始清单有 566 条 URL，按 URL 完全一致去重后为 565 条：

- 493 条 CSDN 文章链接
- 69 条 CSDN 下载资源链接
- 3 条外部链接

标题仅采用清单中明确提供的标题。缺少标题的记录以文章 ID 临时标识，并标记为“标题待核实”，不推测标题。该清单不代表作者全部已发布文章；后续可继续与 CSDN 博客主页核对补齐。

## 本地预览

在仓库根目录运行：

```bash
python -m http.server 8000
```

访问 `http://localhost:8000`。页面使用浏览器的 `DecompressionStream` gzip 解压能力，建议使用近期版本的 Chrome、Edge 或 Safari。

## GitHub Pages

在仓库 Settings → Pages 中选择 Deploy from a branch，分支选择 `main`，目录选择 `/(root)`。保存并等待 GitHub Pages 部署完成。
