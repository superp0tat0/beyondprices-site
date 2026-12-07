# Beyond Prices 网站（新版）

纯静态网站：HTML + CSS + 少量 JS，没有框架，不需要安装任何东西，适合 GitHub Pages。

## 目录

| 路径 | 作用 |
| --- | --- |
| `import_content.py` | 只运行一次：把**原站** beyondprices.ca 的正文、PDF、图表数据原样存到 `content/` |
| `build.py` | 把 `content/` 套上新设计，生成 `docs/`（GitHub Pages 发布的就是这个文件夹） |
| `src/assets/` | 设计本身：`style.css`、`site.js`（滚动淡入）、`charts.js`（动态图表）、`portrait.jpg` |
| `content/` | 网站的全部文字和数据，导入后以这里为准，以后直接改这里 |
| `docs/` | 构建结果，不要手改 |

## 第一次使用

```
cd ~/Desktop/beyondprices-site
python3 import_content.py      # 从原站导入内容（只在原站还没被替换时运行）
python3 build.py --serve       # 构建并在 http://localhost:8000 预览
```

预览时请逐页看一遍（首页、About、Philosophy、Performance、Insights、Memos、Contact），
确认文字和 PDF 链接都在。图表必须通过 `--serve` 预览，直接双击 html 文件打不开数据。

## 发布到 GitHub Pages

1. 在 GitHub 新建一个仓库，把这个文件夹推上去（`content/` 和 `docs/` 都要提交）。
2. 仓库 Settings → Pages → Source 选 “Deploy from a branch”，分支 `main`，文件夹 `/docs`。
3. 几分钟后可在 `https://<用户名>.github.io/<仓库名>/` 看到网站。
4. 确认无误后再切域名：在这个文件夹根目录新建一个名为 `CNAME` 的文件，内容只有一行 `beyondprices.ca`，
   重新 `python3 build.py` 并推送；然后按 GitHub 文档改 DNS：
   https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site
   **切域名之前原站一直在线，随时可以不切。**

## 邮件订阅

GitHub Pages 自己收不了表单，订阅交给外部服务。二选一，都不配置时首页底部显示两个普通按钮：

- **beehiiv**（免费额度大）：在 beehiiv 后台建一个订阅表单，点 “Get embed code”，把整段代码粘进新文件
  `content/subscribe-embed.html`，然后 `python3 build.py`。表单的颜色、字体、按钮文字在 beehiiv 里调。
- **Buttondown**（表单是我们自己的样式）：把 `build.py` 顶部的 `BUTTONDOWN_USERNAME` 填上账号名，然后 `python3 build.py`。

发 Memo 时：照下面的步骤更新网站，再到订阅服务后台把同一篇发成邮件。

## 以后更新

- 改文字：编辑 `content/pages/*.html`，然后 `python3 build.py`，提交并推送。
- 发新 Memo：在 `content/pages/` 里照着现有的 `monthly-memos__*.html` 新建一个文件，
  在 `content/site.json` 里加一条对应记录，再在 `content/pages/monthly-memos.html` 的列表最上面加一个条目。
- 更新业绩：替换 `content/data/performance.json`（格式不变），并改 `content/pages/performance.html` 里的数字。
- 换照片：替换 `src/assets/portrait.jpg`（4:5 竖版）。

## 新设计里新增、原站没有的文字

都集中在 `build.py` 顶部的几个常量里，可以改也可以清空：

- `DISCLAIMER`：页脚的“非投资建议”声明
- `CHART_NOTE`：首页图表下的“过往业绩不代表未来”
- `CLOSING_HEADLINE` / `SUBSCRIBE_HEADLINE`：首页底部绿色横条的标题，以及按钮和链接的文字
- 首页的 “Track record since 2015”（年份取自数据的第一天）和 “Monthly Memos / All memos →”

首页图表旁的大数字（如 7.2×）是用数据里最后一条序列（扣费后）算出来的，不是手写的。
