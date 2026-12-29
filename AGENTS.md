# Portfolio Hub - Agent Documentation

本檔提供 AI coding agent 在這個 repo 上工作所需的最小上下文。

## Project Overview

**Jerry Chen｜Work & AI Notes**：勞動政策、國際組織動向與 AI 對工作的影響的策展網站。Astro 5 + TypeScript，`output: 'static'`，建置時全部產成靜態檔案。**永續硬規則：執行時零 AI API；無登入／CMS／資料庫。**

這是公開 repo：
- 示例資料的標題一律以「（示例）」開頭、`sample: true`、不得連到真實網址，來源寫「示例來源」，不冒用真實機構名稱；建置時會檢查。
- 不放完整譯文：報告只放摘要、為什麼重要與原文連結。例外：ILO 文書英文原文全文（`/standards/<slug>/`），擁有者 2026-12-17 裁示屬公開資訊、可上站；只放原文，不放譯文。清理規則、重跑步驟見 `tools/ILO_FULLTEXT_NOTES.md`。
- 不放個資、內部判讀或未公開資料。

## Directory Structure

```
src/
├── site.config.ts          # 站名、說明、導覽列（8 個分頁）
├── data/
│   ├── taxonomy.ts         # 5 條主題線、28 個議題標籤（含網址 slug）、地區、文件類型、條目種類
│   ├── entries.json        # 人工條目（動態、報告、論文、影片、工具、筆記）
│   ├── feed-*.json         # 匯入線：muse、vm、weekly、apec、research（工具產生，建置時與 entries.json 合併、同網址去重）
│   ├── ilo_instruments.json # ILO 文書清單
│   ├── apec-cases.json     # APEC 專案資料庫的案件（提案方、聯署方；HRDWG 2006 年起，其他論壇 2022 年起）；提案數、聯署數一律用 src/lib/apec-counts.js 算
│   ├── feed-events.json    # /apec/ 的會談、協議、法規事件；建置時由 src/lib/apec.ts 檢查，不進動態頁
│   ├── apec-insights.json  # /apec/insights/ 的分析結果與 36 項承諾（一次算好、沒有自動線）；建置時由 src/lib/apec-insights.ts 檢查，tools/tests/test_apec_insights.py 用 public/apec/insights/ 的 CSV 重算
│   ├── apec-mou.json       # /apec/ 的勞務備忘錄（人工核對後更新，沒有自動線）；建置時由 src/lib/apec.ts 檢查
│   └── edition.json        # 本週主編短評、本週重點（picks）、右欄本週推薦
├── lib/lists.ts            # 每份清單的條目與分批檔（首頁、各分頁、每個議題、每個月份）
├── lib/entries.ts          # 讀取與建置時檢查 entries.json；日期格式、連結規則
├── lib/ilo.ts              # ILO 清單頁與文書頁共用的狀態／類型對照與網址規則
├── lib/apec-flow.js        # /apec/bilateral/ 的勞工派遣協議圖：建置時算版面、印成 SVG（src/components/ApecFlow.astro）；新國家要在這裡補地區，缺了建置會失敗
├── lib/apec-ring.js        # /apec/ 的議題共同案件圖（環狀）：建置時算版面、印成 SVG（src/components/ApecRing.astro）；點選後的案件清單在 scripts/apec-ring.js，點了才下載資料
├── lib/daterange.js        # 時間段比對與排序的純函式（三種日期精度、網址參數 from、to、sort）
├── scripts/time-range.js   # 時間段與排序控制項的行為，各清單頁共用
├── content/
│   ├── note/*.md           # 站主長篇筆記，對應 entries.json 裡 note_slug 相同的條目
│   ├── project/*.md        # 作品，顯示在「關於」頁
│   └── ilo/*.md            # ILO 文書英文原文全文（407 份，由 tools/ilo_clean.py 產生，勿手改）
├── styles/global.css       # 定稿設計（大字版、午夜藍黑漸層、Cyberpunk 收斂版主題色）
├── layouts/
│   ├── BaseLayout.astro    # 報頭、導覽、亮暗切換、示例提示列、頁尾
│   └── ListPage.astro      # 分頁共用：頁首＋左欄篩選＋清單＋右欄探索
├── components/
│   ├── FilterRail.astro    # 左欄篩選（時間段與排序、主題線、議題、地區、文件類型）
│   ├── TimeRange.astro     # 時間段快選、自訂起訖日、排序（清單頁、APEC 四頁、ILO 清單共用）；資料只標年份的頁（APEC 案件與經濟體、ILO 清單）填 firstYear，改用年份快選與年份選單。主要清單頁把只知年或月、不確定是否在時間段內的條目排在最後，不算進總則數
│   ├── FeedList.astro      # 依日期分組清單，網頁裡只有前 50 則；其餘在 /data/<清單>.<雜湊>.json，由 src/scripts/feed.js 載入、篩選、排序、搜尋（網址參數 ?line=&tag=&region=&dt=&q=&from=&to=&sort=）；首頁選了時間段時改下載全部動態 /data/all.<雜湊>.json
│   ├── FeedItem.astro      # 單則條目：摘要、為什麼重要、評、出處、看原文、配圖
│   ├── Cover.astro         # 配圖；沒有圖片時畫主題色示意圖
│   ├── Kicker.astro        # 主題線＋議題標籤
│   └── RightRail.astro     # 右欄：本週推薦、熱門議題、影片、工具、報告新到、訂閱
└── pages/
    ├── index.astro         # 動態（首頁）：主編短評、本週重點、每日動態
    ├── reports/ papers/ videos/ tools/ notes/   # 各分頁
    ├── notes/[slug].astro  # 筆記全文
    ├── topics/index.astro  # 28 個議題總覽
    ├── topics/[slug].astro # 單一議題頁
    ├── standards/[code].astro # ILO 文書全文頁（408 頁；C001 為缺文頁）
    ├── apec/economies/[slug].astro # 21 個經濟體專頁（建置時寫死內容）；網址代碼在 src/lib/apec-slugs.js，內容在 src/lib/apec-economy.js，雙邊往來的配對規則在 src/lib/apec-ties.js（和經濟體往來圖共用），備忘錄卡片直接執行 apec-mou.js 的 mou()
    ├── apec/insights/index.astro # 案件與承諾分析：純 HTML 與 CSS，沒有用 JavaScript；雙邊文件（兩方的協議與備忘錄，不含會談）與互相聯署的組數每次建置由 src/lib/apec-pairs.js 重算
    ├── apec/index.astro    # APEC HRDWG 互動：聯署、會談、協議、法規；互動在 src/scripts/apec.js，樣式在 src/styles/apec.css
    ├── about.astro         # 網站說明、內容來源、配圖原則、作品
    └── rss.xml.js          # RSS（全部條目）
tools/
├── ilo_clean.py            # ILO 原始 Markdown → src/content/ilo/（驗 sha256、只清雜訊不改條文）
├── ilo_fidelity.py         # 清理前後英文字母與數字序列逐份比對
├── ilo_verify.py           # 驗收 dist/standards/（頁數、雜訊、標題層級、壞連結）
├── ILO_FULLTEXT_NOTES.md   # 清理規則、例外清單、驗收結果與重跑步驟
├── import_hub_export.py    # 手動匯入：Muse 匯出 + 分類檔 → feed-muse.json
├── import_vm_brief.py      # 匯入：VM 每日日報的公開事實 → feed-vm.json（--auto：用 vm_classify.py 的規則分類，分不出來或要人看的不收）
├── import_weekly_report.py # 匯入：週報 xlsx 的公開事實 → feed-weekly.json
├── import_apec_pubs.py     # 匯入：APEC HRDWG 公開出版品 → feed-apec.json
├── import_research.py      # 匯入：GitHub 星號專案與 arXiv 追蹤 → feed-research.json
├── import_events.py        # 匯入：主機每天找到的事件 → feed-events.json（只加不改；W-0460-03）
├── check_events.py         # 自動更新 feed-events.json 的檢查：只准新增、欄位與日期、連結、簡體字、個資樣式、擁有者撤下過的不准回來
├── events_skip.json        # 擁有者不要的事件網址（手動維護，[{"u": 網址, "reason": 文字}]）；import_events.py 與 check_events.py 都讀
├── auto_muse_feed.py       # feed-auto 排程用：以原文網址對應，重建 feed-muse.json
├── check_feed.py           # 自動 feed PR 的內容檢查（例外清單 feed_exceptions.json）
├── dates_daily.sh          # feed-auto 最後一步：查 muse、vm 新連結的原文刊登日並套用更正，另開 auto/dates-<日期>
├── feed_gate.sh            # 自動 feed 分支的合併閘門（FEED_AUTOMERGE=on 才自動合併，否則等站主）
├── content_path_guard.mjs  # 路徑守門：claude/duet-*、claude/muse-* 只能改文章檔；auto/* 只能改自己的 feed 檔
└── tests/                  # feed 檢查、Muse 自動匯入、時間段與排序的測試（python3 -m unittest discover -s tools/tests；其中一支會呼叫 node --test）
.github/workflows/
├── content-check.yml       # PR 檢查：路徑守門、tools/tests、npm run build
├── article-auto.yml        # 文章 PR：只改四類文章檔、content-check 通過、沒有金鑰與個資樣式就自動合併（tools/article_gate.sh）
└── feed-auto.yml           # 每天兩次排程：拉 Muse 匯出推 auto/muse-<日期>，並對 auto/vm-<日期>、auto/events-<日期> 跑閘門，最後跑 dates_daily.sh
content/inbox/drafts/       # 尚未上線的草稿（見 content/inbox/README.md）
```

`feed-*.json` 由上面的工具與排程重建，不要手改；`feed-muse.json`、`feed-vm.json` 會被 `auto/muse-*`、`auto/vm-*` 分支的自動流程覆蓋。文章維護 agent 的可改範圍見 `CONTRIBUTING-CONTENT.md`。

## Data Model

`src/data/entries.json` 每則條目欄位：

| 欄位 | 必填 | 說明 |
|---|---|---|
| `id` | 是 | 唯一 |
| `kind` | 是 | `news`、`report`、`paper`、`video`、`tool`、`note`，決定出現在哪個分頁；動態頁收前四種 |
| `line` | 是 | `tw`、`gov`、`intl`、`aiwork`、`aitech` |
| `tags` | 是 | 議題標籤（可多個），必須是 taxonomy.ts 裡的名稱 |
| `region` | 否 | 只有 `line: gov` 能填 |
| `doc_type` | 是 | 法規、政策計畫、統計數據、研究報告、新聞、論文、筆記、影片、工具 |
| `date` | 是 | `YYYY-MM-DD`、`YYYY-MM` 或 `YYYY` |
| `dateKind` | 否 | `published`（預設）或 `captured`；`captured` 表示 `date` 是收錄日（常設頁），顯示時標「收錄日」 |
| `title`、`source` | 是 | |
| `summary`、`why`、`judge` | 否 | 摘要、為什麼重要、站主判斷（「評」印記） |
| `url` | 否 | 原文，必須 https |
| `original_title`、`note`、`note_slug`、`image`、`sample` | 否 | |

分類值打錯、示例沒標示、示例連到真實網址、region 用在非 gov 條目，`astro build` 都會失敗（見 `src/lib/entries.ts`）。

## Common Tasks

- 新增條目：在 `entries.json` 加一筆（不要改 `feed-*.json`，那些是匯入線的產物）；要寫長篇筆記，另在 `src/content/note/` 加 `.md` 並在條目填 `note_slug`。
- 換本週短評與重點：改 `edition.json`。
- 改分類：只改 `taxonomy.ts`。
- 重產 ILO 文書全文：`tools/ilo_clean.py <來源資料夾>` 產生 `src/content/ilo/`，再依 `tools/ILO_FULLTEXT_NOTES.md` 的步驟跑 `tools/ilo_fidelity.py`、`npm run build`、`tools/ilo_verify.py dist`。

## Verification

```bash
npm install
npm run build   # 產出 dist/，這是唯一的驗收標準
```

網站本身沒有測試框架、沒有 lint 設定：`astro build` 的型別檢查與 `entries.ts` 的建置時檢查就是主要的正確性防線。`tools/tests` 另測 feed 檢查與 Muse 自動匯入（`python3 -m unittest discover -s tools/tests`），CI（`.github/workflows/content-check.yml`）會跑路徑守門、它和 `npm run build`。CI 不跑 gitleaks；`.gitleaks.toml` 只在 repo 根目錄執行 gitleaks 時被讀取。
