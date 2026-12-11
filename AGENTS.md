# Portfolio Hub - Agent Documentation

本檔提供 AI coding agent 在這個 repo 上工作所需的最小上下文。

## Project Overview

個人網站：閱讀筆記 × 作品集 × 公開譯文。Astro 5 + TypeScript，`output: 'static'`，建置時全部產成靜態檔案。**永續硬規則：執行時零 AI API；無登入／CMS／資料庫。** 內容一律是 repo 內的 Markdown 檔，透過 Astro Content Collections 做 schema 驗證。

## Directory Structure

```
portfolio-hub/
├── astro.config.mjs        # site 網址（現為 Workers 正式網址）、output: 'static'
├── wrangler.jsonc          # Cloudflare Workers 靜態資產，部署目錄是 ./dist
├── tsconfig.json           # extends astro/tsconfigs/strict
├── eslint.config.js        # ESLint flat config（recommended 規則，從寬）
├── .github/workflows/ci.yml  # push／PR：npm ci → lint → typecheck → build → check:repo
├── scripts/
│   └── check-repo.mjs      # 跨檔規範檢查（schema 管不到的規則，見下方 Verification）
├── public/
│   └── translations/       # 譯文成品：*.bilingual.html、*.zh-TW.dual.pdf、共用的 bilingual.css
├── src/
│   ├── site.config.ts      # 站名／tagline／topics／導覽列，唯一改站名的地方
│   ├── content/
│   │   ├── config.ts       # 四個 collection 的 zod schema：reading / digest / project / translation
│   │   ├── reading/*.md
│   │   ├── digest/*.md
│   │   ├── project/*.md
│   │   └── translation/*.md   # 只有 frontmatter（中繼資料），沒有內文
│   ├── layouts/
│   │   └── BaseLayout.astro   # 共用 <head>／導覽／footer／RSS meta link；色彩變數與 .meta 樣式
│   ├── components/
│   │   ├── Hero.astro         # 首頁 Hero，雙 CTA 寫死指向 /work、/reading
│   │   ├── PostCard.astro     # 列表卡片：reading／digest／translation 共用（可選 subtitle、meta、links、slot）
│   │   └── ProjectCard.astro  # project 列表用的卡片
│   └── pages/
│       ├── index.astro        # 首頁：Hero＋精選作品(≤3)＋最近更新(6–9)＋關於摘要
│       ├── about.astro
│       ├── reading/{index,[slug]}.astro
│       ├── notes/{index,[slug]}.astro   # 路由是 /notes，但讀的是 digest collection
│       ├── work/{index,[slug]}.astro    # 路由是 /work，讀的是 project collection
│       ├── translations/index.astro     # /translations 目錄頁，沒有 [slug] 頁
│       └── rss.xml.js         # RSS：reading + digest + translation，依日期排序，排除 private
└── README.md                # 含 Cloudflare Pages / GitHub Pages 部署步驟
```

## Data Model

四個 collection 定義在 `src/content/config.ts`：

| Collection | 對應路由 | 關鍵欄位 |
|---|---|---|
| `reading` | `/reading` | `title`, `date`, `author?`, `sourceUrl?`, `description?`, `cover?`, `private` |
| `digest` | `/notes` | `title`, `date`, `person`, `sourceUrl`, `sourceType`(enum), `description?`, `readingMinutes?`, `cover?`, `private` |
| `project` | `/work` | `title`, `date`, `description`, `url?`, `repoUrl?`, `cover?`, `featured`, `private` |
| `translation` | `/translations`（目錄頁；每篇連到 `public/translations/` 的靜態檔） | `title`, `originalTitle`, `publisher`, `published`, `sourceUrl`(只收 https), `license`(目前只有 `CC BY 4.0`), `attribution`, `html`, `pdf?`, `order`, `private` |

日期欄位一律用 `z.coerce.date()`（`date`、`published`），新增 collection 也照做，不用字串加 regex。`translation.published` 只知道年月時寫 `YYYY-MM`（解析成該月 1 日 UTC，目錄頁只顯示到月）；來源頁查不到出版月份時，統一寫該年 1 月 1 日（`YYYY-01-01`）。

`private` 全部預設 `false`；四個 collection 的 index 頁、首頁「最近更新」、首頁「精選作品」、`rss.xml.js` 都用 `getCollection(name, ({ data }) => !data.private)` 過濾。**注意：`private: true` 只是不進列表／RSS，個別頁面（`[slug].astro`）仍會建置成靜態頁、網址仍可直接存取** —— 這是純靜態站在沒有登入機制下能做到的極限，不要拿來放真正敏感的內容。

`digest` 正文（Markdown body，不是 frontmatter）固定順序：**原文連結 → Takeaway → 我的 3 句摘要**，見 `src/content/digest/roger-on-taste.md` 範例。

## 譯文（translation）

### 存放位置與部署來源

- 譯文成品（雙語 HTML、雙語 PDF）是**原始檔，直接放在 `public/translations/` 並提交進版控**；不是 build 的產物。Astro 建置時把 `public/` 原樣複製到 `dist/translations/`，部署（`wrangler.jsonc` 指向 `./dist`）就是上線的來源。所以這個目錄的檔案要刪、要換，都是改版控內的檔案。
- 成品由站外的產生器（Muse VM 上的腳本）產出後手動放進來；本 repo 不含產生器。**不要手改 HTML 內的譯文內容與 PDF**。
- `dist/` 與 `.astro/` 在 `.gitignore`，不進版控。
- 中繼資料放 `src/content/translation/<slug>.md`，只有 frontmatter；檔名 slug 要和 `public/translations/<slug>.bilingual.html` 對得上。

### 授權門檻

只收原文以 **CC BY 4.0** 授權、允許公開衍生譯本的文件（`license` 欄位目前只接受 `CC BY 4.0`）。授權不是 CC BY 4.0、或授權文字不明確的來源，不收。每篇都要在 `attribution` 寫明著作權與授權，目錄頁會顯示。

### 新增一篇譯文

1. 確認授權門檻，並記下來源網址（`sourceUrl` 必須是 `https://`；DOI 要實際點開確認可連）與出版月份。
2. 把 `<slug>.bilingual.html`（以及有的話 `<slug>.zh-TW.dual.pdf`）放進 `public/translations/`。HTML 不得內嵌 `<style>`，在 `<head>` 用 `<link rel="stylesheet" href="/translations/bilingual.css">` 引用共用樣式（規範檢查會擋）。
3. 新增 `src/content/translation/<slug>.md`，frontmatter 依 schema 填。
4. **`order` 取現有最大值加 1**（手動維護，不得重複；`scripts/check-repo.mjs` 會擋重複）。
5. 跑下方 Verification 的全部指令。RSS 與目錄頁會自動收錄，不用改程式碼。

### 共用樣式

`public/translations/bilingual.css` 是 10 份雙語 HTML 的共用樣式：寬度、字型與全站 `main` 一致，色彩變數（`--fg`／`--bg`／`--muted`／`--accent`／`--border`）的淺色與深色值必須與 `src/layouts/BaseLayout.astro` 相同（雙語 HTML 不經過 BaseLayout，所以 CSS 裡複製了一份；`check-repo.mjs` 會比對兩邊）。改 `BaseLayout` 的色彩時，兩邊一起改。

## Common Tasks

### 新增一篇閱讀筆記 / 筆記 / 作品
直接在對應的 `src/content/{reading,digest,project}/` 底下新增一個 `.md` 檔，frontmatter 依 `src/content/config.ts` 的 schema 填。不用改任何程式碼，Astro 會自動產生列表項目與 `[slug]` 頁。譯文的步驟不同，見上方「譯文」。

### 改站名／tagline／topics／導覽列
只改 `src/site.config.ts`，其他檔案都是讀這個檔案的值。

### 新增一個 collection
1. 在 `src/content/config.ts` 用 `defineCollection` 加 schema，並加進 `export const collections`。日期欄位用 `z.coerce.date()`；有網址欄位的話收緊到只接受 https。
2. 在 `src/content/<name>/` 放至少一篇範例 `.md`。
3. 依需要在 `src/pages/` 底下加對應的 `index.astro` / `[slug].astro`（可以照抄 `reading` 的兩個檔案改欄位）。列表頁的卡片用 `PostCard`（需要額外欄位就擴充它的可選 props），不要在頁面裡自寫卡片樣式。
4. **在 `src/pages/rss.xml.js` 加上這個 collection**（`getCollection` 加進 `items`，link 指向該篇實際的網址）。沒有自己內文頁的 collection（例如 `translation`）link 指向它的靜態檔。同時更新 `scripts/check-repo.mjs` 的 RSS 檢查（若這個 collection 該被檢查）。
5. 若有手動排序欄位（像 `translation.order`），寫明取號規則（現有最大值加 1），並讓 `scripts/check-repo.mjs` 檢查唯一性。
6. 更新本檔的 Directory Structure 與 Data Model。

### 改正式網域時
`astro.config.mjs` 的 `site` 現在是 Workers 正式網址（`https://portfolio-hub.boy851030.workers.dev`）。換網域時要同步改這裡，否則 RSS 裡的絕對連結會指到舊網址。

## Verification

```bash
npm ci
npm run lint         # ESLint（astro 官方 plugin＋recommended，從寬）
npm run typecheck    # astro check
npm run build        # 產出 dist/；zod schema 驗證在這一步
npm run check:repo   # scripts/check-repo.mjs；要在 build 之後跑（會核對 dist/rss.xml）
```

`.github/workflows/ci.yml` 在每次 push 與 pull request 依序跑上面五步；任何一步不過就不得合併。

`scripts/check-repo.mjs` 檢查 schema 管不到的跨檔規則：

- `public/translations/*.html` 沒有內嵌 `<style>`，且都引用 `/translations/bilingual.css`
- 所有 `translation.sourceUrl` 是 `https://`
- `translation.order` 是正整數且不重複
- `translation` 的 `html`／`pdf` 指向的檔案存在，`published` 可解析
- `src/pages/rss.xml.js` 收錄 `translation`；`dist/rss.xml` 的譯文則數對得上，每則 link 的目標檔案都在 `dist/`
- `bilingual.css` 的色彩變數與 `BaseLayout.astro` 一致

沒有單元測試框架，也不計畫加：站點內容是 Markdown＋少量 Astro 元件，型別檢查、zod schema 與上面的規範檢查已涵蓋主要風險。

### 工具版本備註

`package.json` 的 `overrides` 把 `@astrojs/language-server` 釘在 `2.16.13`：較新的 language-server（2.17.x）在 Windows＋Node 24 上跑 `astro check` 時，`@astrojs/astro2tsx` 的 wasm 轉換載入失敗（`convertToTsx is not a function`）。之後要升級，先確認 `npm run typecheck` 能跑再拿掉釘選。
