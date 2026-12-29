# Portfolio Hub

**Jerry Chen｜Work & AI Notes**：勞動政策、國際組織動向與 AI 對工作的影響的策展網站。Astro＋TypeScript 靜態網站，建置時產生純 HTML／CSS，執行期不呼叫任何 AI API，沒有登入、CMS 或資料庫。

## 網站結構

| 路由 | 內容 |
|---|---|
| `/` | 動態：本週主編短評、本週重點、每日動態（可依主題線、議題、地區、文件類型篩選） |
| `/reports/` | 報告精讀：摘要卡與原文連結，不放完整譯文 |
| `/papers/`、`/videos/`、`/tools/` | 論文、影片、工具 |
| `/notes/` | 站主筆記 |
| `/topics/` | 28 個議題，每個議題一頁 |
| `/standards/due-diligence/` | 企業人權與盡職調查：國際準則、各國法律、臺灣進度的現況，資料在 `src/data/due-diligence.json`（人工查證後更新，沒有自動線） |
| `/standards/due-diligence-tools/` | 企業人權的調查方法、指標、稽核、評比與揭露標準，資料在 `src/data/due-diligence-tools.json`（人工查證後更新） |
| `/standards/` | ILO 文書清單；每份文書一頁（`/standards/<slug>/`），只放英文原文全文 |
| `/apec/` | APEC 人力資源發展工作小組：三個分組、政策指引、合作論壇。資料在 `src/data/apec-hrdwg.json`，人工查證，每列必附公開網址，缺了建置會失敗 |
| `/apec/projects/` | 議題 × 論壇對照表、可搜尋的案件總表，議題與論壇圖在頁面下方（預設收合），資料在 `src/data/apec-cases.json`（APEC 專案資料庫） |
| `/apec/economies/` | 21 個經濟體的提案與聯署，含直條圖；圓環圖在頁面下方（預設收合） |
| `/apec/bilateral/` | 會談、協議、法規與勞務備忘錄，含經濟體往來圖（對照矩陣加清單：`src/components/ApecMatrix.astro`、`src/lib/apec-matrix.js`）；勞工派遣協議圖在頁面下方（`src/components/ApecFlow.astro`、`src/lib/apec-flow.js`）。雙邊往來的配對規則只寫在 `src/lib/apec-ties.js`，其他圖共用 `src/scripts/apec-charts.js` |
| `/about/` | 網站說明、內容來源、作品 |
| `/rss.xml` | RSS 訂閱 |

## 內容管理

條目資料在 `src/data/entries.json`，分類在 `src/data/taxonomy.ts`，本週短評與重點在 `src/data/edition.json`。欄位與規則見 `AGENTS.md`。標示「（示例）」的條目是版面示意，不是真實消息。

`src/data/feed-muse.json`、`feed-vm.json`、`feed-weekly.json`、`feed-apec.json`、`feed-research.json` 是匯入線，由 `tools/` 的腳本產生，建置時與 `entries.json` 合併、同網址去重；不要手改。其中 muse 由 `.github/workflows/feed-auto.yml` 排程建分支 `auto/muse-<日期>` 更新；vm 由 VM 推 `auto/vm-<日期>`，該 workflow 只對它跑閘門。手改會被覆蓋。更正寫進 `tools/feed_fixes.json`（文字）與 `tools/feed_dates.json`（日期），每次匯入最後由 `tools/feed_fix.py` 套用。

**查原文刊登日**：`feed-auto.yml` 每天兩次，在三道閘門之後跑 `tools/dates_daily.sh`：讀 muse、vm 還沒查過的原文頁、套用更正，檢查全過才推 `auto/dates-<日期>` 開 PR（同一天第二次用 `-2`；只准動 `tools/feed_dates.json` 與五個匯入檔；`FEED_AUTOMERGE=on` 才自動合併）。每檔最多抓 4 分鐘，沒抓完的下次再抓；沒回應的頁一週內每天再試；拒絕或已不在的頁記 `refused`，不自動再試，手動加 `--refused` 可重查。自動合併開著時，上次沒合併成的 dates PR 會被關掉（標 `superseded`），從最新 main 重做；當天 muse、vm 分支還沒合併就等下一輪；有人工 PR 改同一檔時只開 PR。要手動跑時，在 repo 根目錄執行：

```bash
python -I tools/source_dates.py <repo 以外的暫存資料夾> --feed src/data/feed-muse.json   # 讀還沒查過的原文頁，寫入 tools/feed_dates.json；vm 改成 feed-vm.json
python -I tools/feed_fix.py            # 套用到各匯入檔；加 --check 只檢查不寫
python -m unittest discover -s tools/tests
```

跑完看 `git diff tools/feed_dates.json` 再提交。摘要開頭的「M月D日，」比刊登日晚 31 天以上、整段又沒有未來語意的，`feed_fix.py` 會拿掉那個日期，不猜正確日期；晚 2～30 天的不改字。兩種都列進警告（`--report` 可看是哪幾則）。`feed_fix.py` 列出的 `stale` 是同一連結換了標題，舊更正沒有套用，要重讀原文再更新。

`src/data/feed-events.json` 的 ILO 公約：批准登記未滿 12 個月標「已批准」，滿了改「已生效」；來源沒有直接寫生效日的，摘要寫明是推算。

文章維護的範圍見 `CONTRIBUTING-CONTENT.md`。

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
