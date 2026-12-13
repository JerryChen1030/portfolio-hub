# Portfolio Hub

**Jerry Chen｜Work & AI Notes**：勞動政策、國際組織動向與 AI 對工作的影響的策展網站。Astro＋TypeScript 靜態網站，建置時產生純 HTML／CSS，執行期不呼叫任何 AI API，沒有登入、CMS 或資料庫。

## 網站結構

| 路由 | 內容 |
|---|---|
| `/` | 動態：本週主編短評、本週重點、每日動態（可依主題線、議題、地區、文件類型篩選） |
| `/reports/` | 報告精讀：摘要卡與原文連結，不放完整譯文 |
| `/papers/`、`/videos/`、`/tools/` | 論文、影片、工具 |
| `/notes/` | 站主筆記 |
| `/topics/` | 27 個議題，每個議題一頁 |
| `/about/` | 網站說明、內容來源、作品 |
| `/rss.xml` | RSS 訂閱 |

## 內容管理

條目資料在 `src/data/entries.json`，分類在 `src/data/taxonomy.ts`，本週短評與重點在 `src/data/edition.json`。欄位與規則見 `AGENTS.md`。標示「（示例）」的條目是版面示意，不是真實消息。

## 本機開發

```bash
npm install
npm run dev
```

## 建置

```bash
npm run build
```

輸出在 `dist/`，純靜態檔案，可直接部署到任何靜態主機。

## 部署到 Cloudflare Pages

1. 到 Cloudflare Dashboard → Workers & Pages → 建立專案 → 連接這個 GitHub repo。
2. Build command 填 `npm run build`，Build output directory 填 `dist`。
3. 之後每次 push 到預設分支會自動重新建置部署。

也可以用 CLI（`npx wrangler pages deploy dist`）手動部署已建置好的 `dist/` 目錄。

## 部署到 GitHub Pages

1. 本機或 CI 執行 `npm run build`，產生 `dist/`。
2. 在 `astro.config.mjs` 把 `site` 換成正式網址（例如 `https://<user>.github.io/portfolio-hub`）；若不是部署在網域根目錄，另外加上 `base: '/portfolio-hub'`。
3. 用 GitHub Actions（`withastro/action`）或手動把 `dist/` 內容推到 `gh-pages` 分支，並在 repo Settings → Pages 指定該分支為發布來源。

## 授權

個人網站，內容版權屬於作者本人。
