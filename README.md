# Beyond Prices 网站

纯静态网站，托管在 GitHub Pages。内容可以在网页后台（Pages CMS）里像填表一样修改，保存后自动上线，不需要写代码。

## 它是怎么运转的

```
在后台改内容并保存  →  修改存进本仓库的 content/  →  GitHub 自动运行 build.py  →  一两分钟后网站更新
```

| 路径 | 作用 |
| --- | --- |
| `content/` | 网站的全部内容：文字、Memo、PDF、照片、业绩数据。后台改的就是这里 |
| `.pages.yml` | 后台的配置：有哪些栏目、每个栏目有哪些字段 |
| `build.py` | 把 `content/` 套上设计，生成网站 |
| `src/assets/` | 设计本身：`style.css`、`site.js`、`charts.js` |
| `.github/workflows/deploy.yml` | 每次有修改就自动构建并发布 |

## 给编辑者：怎么改内容

打开 **https://app.pagescms.org** ，登录后选择 `beyondprices-site`。左侧是栏目：

| 栏目 | 能做什么 |
| --- | --- |
| **Monthly Memos** | 点 Add 新建一篇：填标题、主旨（Headline）、日期，写正文。保存后自动出现在 Memo 列表和首页，网址按日期生成（2026 年 12 月的在 `/monthly-memos/december-2026/`） |
| **Insights** | 新建一条并上传 PDF，自动出现在 Insights 页 |
| **About and Philosophy** | 改这两页的标题、副标题和正文 |
| **Home page** | 首页的大标题、斜体副句、肖像照片、图表标题、两个介绍板块 |
| **Performance** | 在 “New FX figures” / “New Equity figures” 里**加一行**：日期 + 累计收益率 |
| **Contact page** | 邮箱和其他链接 |
| **Site settings** | 作者名、页脚声明、站点描述、首页底部横条的文字 |

**写正文的几个约定**

- 小节标题用 Heading 2。
- Memo 第一段的首字会自动变成绿色大字，不用手动设置。
- 引文：用引用块（Quote）。出处写在引用块里的**第二段**，会显示成引文下方的小字来源。
- 每次保存都是一次正式发布，一两分钟后生效。没写完可以先不点保存，草稿留在浏览器里。

**更新业绩（加一行）**

填的是**从起始日到这一天的累计收益率，单位是百分比**。比如页面上要显示 “Cumulative return 840.10%”，就填 `840.10`。

保存后以下内容全部自动更新，不用另外改：

- Performance 页的两张图、年化收益率、累计收益率、“As of” 日期
- 首页的图表和旁边的大数字（如 7.2×）

填了一个已有的日期，会替换那一天的数字，所以填错了可以用同一日期重填。首页图表下方那句链接文字（“…over 7× its original value”）是普通文字，数字变化后需要在 Home page 里手动改。

**改错了怎么办**

每次保存在 GitHub 上都有记录（仓库的 Commits 页），可以恢复到任何一次之前的状态。这一步需要懂一点 GitHub 的人来做。

## 给维护者

本地预览：

```
pip3 install -r requirements.txt
python3 build.py --serve          # http://localhost:8000
```

`serve.command` 做同样的事，但对局域网和 VPN 开放（端口 8765）。

- `docs/` 是构建结果，不进仓库，由 GitHub Actions 生成并发布。
- 发布状态看仓库的 Actions 页；构建失败时线上保持上一个版本不变。
- 历史业绩数据在 `content/data/performance.json`（指数形式，起点为 100），后台追加的行在 `content/performance.yml`，构建时合并。
- 邮件订阅：在后台 Site settings 里填 Buttondown 用户名；或把 beehiiv 的嵌入代码存成 `content/subscribe-embed.html`。
- 绑定自己的域名：在仓库根目录建 `CNAME` 文件（一行域名），并按 GitHub 文档设置 DNS：
  https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site

### 邀请编辑者

在 Pages CMS 里打开这个项目，进入协作者（Collaborators）设置，用邮箱邀请。被邀请的人不需要 GitHub 账号，只能改 `.pages.yml` 里开放的内容。
