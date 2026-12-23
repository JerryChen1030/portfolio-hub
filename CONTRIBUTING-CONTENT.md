# 文章更新指南（給內容維護 agent）

本檔寫給負責更新網站文章的 agent（以及人）。網站的架構、版面、樣式與程式不在本檔範圍，另由程式維護流程處理。

## 可以改的檔

| 檔案 | 用途 |
|---|---|
| `src/data/entries.json` | 新增或修改條目（動態、報告、論文、影片、工具、筆記） |
| `src/data/edition.json` | 本週主編短評、本週重點、右欄推薦 |
| `src/content/note/*.md` | 長篇筆記（檔名須與 entries.json 條目的 `note_slug` 相同） |
| `content/inbox/drafts/*.md` | 尚未上線的草稿 |

其他檔一律不改。分支名以 `claude/duet-` 或 `claude/muse-` 開頭的 PR，如果改到這四類以外的檔，CI 的路徑守門會讓它失敗。需要新的議題標籤、新欄位、新頁面或版面調整時，在 PR 說明或回報裡提出，不要自己改。

## 欄位與格式

- 欄位定義見 `AGENTS.md` 的〈Data Model〉；`tags` 只能用 `src/data/taxonomy.ts` 裡已有的名稱。
- `date` 寫 `YYYY-MM-DD`、`YYYY-MM` 或 `YYYY`。
- 每則條目都要有原文連結。
- `dateKind`（選填）：`published`（預設，`date` 是發布日）或 `captured`（`date` 是收錄日）。常設頁，也就是非新聞性、長期存在、沒有單一發布日的頁面（例如機構或制度介紹），`date` 其實是站上收錄或最後核對的日子，這時加 `"dateKind": "captured"`，網站會把日期標成「收錄日」，條目照常留在列表，但不計入首頁「今日新增」「本週則數」。有明確發布日的新聞、報告、論文、筆記不要加。筆記要兩處都寫：`src/content/note/*.md` 的 frontmatter 寫 `dateKind: captured`（筆記全文頁），`entries.json` 裡對應的條目也寫 `"dateKind": "captured"`（首頁與列表的卡片）；只寫一處，兩邊顯示會不一致。

## 內容規則

- 只用公開資料：公開網頁、已公開的報告與新聞。
- 不放完整譯文。報告只放摘要、為什麼重要，以及原文連結。
- 不放個資、聯絡方式、內部判讀或未公開資料。
- 示例資料的標題以「（示例）」開頭、`sample: true`、不連到真實網址。

## 流程

1. 從 `main` 開新分支，命名為 `claude/duet-<主題>-<YYYYMMDD>` 或 `claude/muse-<主題>-<YYYYMMDD>`。
2. 一個 PR 只做一件事。
3. 送出前在本機跑 `npm ci && npm run build`，建置成功才開 PR。
4. PR 說明寫清楚三件事：改了哪些條目（id）、為什麼改、依據哪些公開來源（網址）。
5. 開 PR 前先看有沒有尚未合併的 PR 已經在改同一個條目 id；有的話，不重複開。
6. 不推 `main`、不 force push、不自己合併。只改上面四類檔、檢查全過、不是草稿的 PR，會由 `article-auto` 自動合併；還沒寫完就開草稿 PR。
