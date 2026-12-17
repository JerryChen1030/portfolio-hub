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

## 部署（Cloudflare Workers 靜態資產）

網站以 Cloudflare Workers Builds 部署：`wrangler.jsonc` 把 `dist/` 設為 Workers 靜態資產。合併到 `main` 後由 Workers Builds 自動執行 `npm run build` 並部署；PR 上的「Workers Builds: portfolio-hub」檢查就是這條線的建置結果。不使用 Cloudflare Pages 或 GitHub Pages。

## 授權

個人網站，內容版權屬於作者本人。
