# Inbox：SEED → Draft → Publish 工作流

本目錄是 portfolio-hub 的**內容進貨區**。網站執行時不呼叫任何 AI API；所有文章都是 git 裡的 Markdown，經 Astro Content Collections 建置成靜態頁。

## 目錄角色

| 路徑 | 用途 |
|------|------|
| `SEED_AUTHORITIES.md` | 人讀版權威庫：誰值得跟、為什麼、先讀哪篇 |
| `seed-authorities.yaml` | 機器友善版（Grok Bot / 腳本選題用） |
| `drafts/*.md` | 已起稿、尚未審核的草稿（不會被建置成頁面） |
| （本 README） | 選題 → 草稿 → 進 `src/content/note/` 的流程說明 |

`SEED_AUTHORITIES.md` 與 `seed-authorities.yaml` 是網站改版前（reading／digest 結構時期）留下的選題清單，仍可當來源參考，但流程以本檔與 `CONTRIBUTING-CONTENT.md` 為準。

現行內容 collection（定義見 `src/content.config.ts`）只有：

- `src/content/note/*.md` → 路由 `/notes/<slug>`，檔名須與 `src/data/entries.json` 對應條目的 `note_slug` 相同；列表上的摘要、主題線與標籤寫在該條目
- `src/content/project/*.md` → 顯示在 `/about/` 的作品區
- `src/content/ilo/*.md` → `/standards/<slug>/`，由 `tools/ilo_clean.py` 產生，勿手改

原本的 `reading`、`digest` collection 與 `/reading`、`/work` 路由已不存在。

---

## 工作流（Jerry / Grok Bot）

### 1. 從 SEED 選一則來源

1. 開啟 `SEED_AUTHORITIES.md` 或 `seed-authorities.yaml`。
2. 優先挑 `priority: P0`。清單裡的 `suggested_content`（reading／digest）是舊分類，現在一律寫成 `note`。
3. 用瀏覽器或 `curl` 再確認 `url` 仍可開（權威庫已驗證過一輪，但網頁會搬家）。

### 2. 在 `drafts/` 起稿（先不要進 src）

建立 `drafts/<slug>.md`（檔名用 kebab-case）。草稿目錄不會被建置，但 frontmatter 要照 note 的 schema 寫，審核後才能直接移過去。

#### note frontmatter

欄位：`title`、`date`、`description`、`sample`（選填，預設 false）。

注意：目前 `drafts/` 裡的 3 篇是改版前起稿的，frontmatter 仍是舊的 reading／digest 欄位（例如 `author`、`sourceUrl`、`private`），移進 `src/content/note/` 前要先轉成上述欄位。不轉不會建置失敗：多出的欄位會被靜默丟棄，而且 note collection 沒有 `private` 欄位，草稿裡的 `private: true` 不再生效，移進去的頁面會直接公開在 `/notes/<slug>/`。

### 3. 審核後進貨到 src/content/note

1. 把 frontmatter 轉成 note 的欄位。
2. 移動檔案到 `src/content/note/<slug>.md`（不要複製留兩份），並在 `src/data/entries.json` 加對應條目、填 `note_slug`。
3. 檔名用 kebab-case slug；避免與現有 slug 衝突。
4. 本機跑 `npm ci && npm run build`；schema 失敗就修 frontmatter。

### 4. 從 SEED 標記進度（建議）

在 SEED_AUTHORITIES.md 該則來源旁自行加狀態：未讀、草稿在 drafts、已進 src/content。

yaml 是選題索引，不是 CMS。

---

## 選題原則（對齊站點）

- 主題：站點範圍見 `AGENTS.md`（勞動政策、國際組織動向與 AI 對工作的影響）。本 SEED 偏 AI coding workflows、agent orchestration、prompt/template、AGENTS.md / skills。
- 永續：只存 Markdown；讀者瀏覽時零 AI。
- 語言：標題、description、why-keep、正文用繁體中文（台灣）；人名、產品名、URL 保留英文。
- 品質：一篇有清楚 Takeaway 勝過十篇連結清單。

## 注意：公開 repo

這是公開 repo，`src/content/` 下的檔案建置後都會成為公開頁面。不要把敏感內容放進 content collections 或草稿。

## 不要做的事

- 不要在 browse-time 呼叫模型 API 產文。
- 不要把未審核草稿直接丟進 `src/content/`。
- 不要發明來源 URL；以 SEED 已驗證連結或官方 docs 為準。
