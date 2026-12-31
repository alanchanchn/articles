# 文章目录管理后台

管理页面：<https://alanchanchn.github.io/articles/admin/>

页面单独部署在 GitHub Pages，不修改首页。它通过现有 `articles-analytics` Cloudflare Worker 提供的管理 API 读取和提交 `data/catalog.json`。

## 功能

- GitHub OAuth 登录，并限制为 `alanchanchn` 管理账号。
- 文章列表、标题/URL 搜索、分类和类型筛选、分页。
- 新增、编辑、删除文章；编辑时保留原有来源标记等字段。
- 新增文章时自动创建最小专题配置；修改 URL 时同步更新专题文章引用；删除文章时清理专题引用。
- 维护 `counts` 统计值。
- JSON 导入/导出。
- 保存前在 Worker 端校验文章字段、HTTPS URL、重复 URL、类型、发布时间及专题关系。
- 使用 GitHub Contents API 更新 `data/catalog.json`，保留 Git 提交历史；基于 blob SHA 检查并发修改，避免覆盖他人提交。
- 保存后由现有 `generate-static-site.yml` 自动生成专题页、RSS 和 sitemap。

## 首次部署前配置

### 1. 创建 GitHub OAuth App

打开 GitHub Settings → Developer settings → OAuth Apps → New OAuth App。

- Application name：`Articles Catalog Admin`
- Homepage URL：`https://alanchanchn.github.io/articles/admin/`
- Authorization callback URL：`https://articles-analytics.alan-chan-chn.workers.dev/admin-api/callback`

创建后记录 Client ID，并生成 Client Secret。

OAuth App 只请求 `read:user`，仅用于确认管理员身份，不用于写仓库。

### 2. 创建细粒度 GitHub Personal Access Token

在 GitHub Settings → Developer settings → Personal access tokens → Fine-grained tokens 创建：

- Repository access：Only select repositories → `alanchanchn/articles`
- Repository permissions：Contents → Read and write
- 其他权限保持 No access / 默认只读。

记录生成的 Token。该 Token 仅由 Worker 在服务端使用，不发送到浏览器。

### 3. 创建 Cloudflare API Token

在 Cloudflare Dashboard → My Profile → API Tokens 创建自定义 Token，至少授予目标账户的 Workers Scripts:Edit；如部署 D1 binding 时 Wrangler 要求读取 D1 元数据，还需授予 D1:Read。记录 API Token 和 Account ID。

### 4. 在 GitHub 仓库设置 Actions Secrets

打开仓库 Settings → Secrets and variables → Actions → New repository secret，添加：

| Secret 名称 | 内容 |
|---|---|
| `CF_API_TOKEN` | Cloudflare API Token |
| `CF_ACCOUNT_ID` | Cloudflare Account ID |
| `GITHUB_OAUTH_CLIENT_ID` | OAuth App Client ID |
| `GITHUB_OAUTH_CLIENT_SECRET` | OAuth App Client Secret |
| `CATALOG_GITHUB_TOKEN` | 上一步创建的细粒度 PAT |
| `CATALOG_SESSION_SECRET` | 至少 32 字节的随机强密钥 |

可在本机使用 `openssl rand -base64 48` 生成 `CATALOG_SESSION_SECRET`。不要把任何 Secret 提交到仓库或粘贴到公开页面。

### 5. 首次部署 Worker

完成上述 Secrets 配置后，打开 GitHub Actions → **Deploy Cloudflare analytics and catalog admin Worker** → Run workflow。

该工作流会部署 `cloudflare/worker.js`，保留现有 D1 binding（`DB`），并将 OAuth 凭证、GitHub PAT 和会话密钥写入 Worker Secrets。

部署成功后访问管理页面并使用 `alanchanchn` GitHub 账号登录。

## 重要说明

- 目前部署工作流为手动触发，避免在 Secrets 尚未配置时自动部署失败。
- 管理后台页面本身可公开访问，但未登录或非管理员账号无法读取、修改数据。
- OAuth 登录会话有效期为 4 小时，Token 存放在当前浏览器标签页的 sessionStorage 中。
- 修改分类时会将文章从旧分类专题板块中移出；若该分类已无文章，其专题配置会被移除。新分类会创建空专题配置，文章进入该专题的补充内容区。
- 文章 URL 必须是 HTTPS；文章类型限定为 article、download、external。
- 发生并发提交冲突时，请重新加载最新数据后再编辑，不要重复提交旧版本。
