# ILO 文書全文頁：清理規則、例外與驗收

擁有者 2026-12-17 裁示：ILO 文書全文是公開資訊，直接放網站，不另向 ILO 申請。本頁內容為英文原文（逐字保留），不是譯文，也沒有站主評論。

## 檔案

| 檔案 | 用途 |
|---|---|
| `tools/ilo_clean.py` | 讀來源資料夾（`manifest.csv` + 各 `.md`），驗 sha256，清理後輸出 `src/content/ilo/<slug>.md`（407 份） |
| `tools/ilo_verify.py` | 驗收 `dist/standards/`：頁數、雜訊字樣、殘留 `**`、標題層級、雙重編號、站內壞連結、dist 大小 |
| `tools/ilo_fidelity.py` | 條文逐字檢查：清理前後的英文字母序列、數字序列必須一致（數字檢查重用 `ilo_clean.fix_double_numbering` 先去掉來源的外層序號；僅 MLC-2006 列已知例外） |
| `src/content.config.ts` | 新增 `ilo` content collection（astro 7 起由 `src/content/config.ts` 移來） |
| `src/lib/ilo.ts` | 清單頁與文書頁共用的狀態／類型對照表與網址規則 |
| `src/pages/standards/[code].astro` | 408 個文書頁（C001 為缺文頁） |
| `src/pages/standards/index.astro` | 名稱改連站內頁，另附小字「NORMLEX」原文連結 |

網址：`/standards/<slug>/`，slug 為編號小寫並把非英數字轉成 `-`（C193 → `c193`、`MLC, 2006` → `mlc-2006`）。

重跑：

```bash
python -I tools/ilo_clean.py <來源資料夾>     # 來源資料夾需有 manifest.csv
python -I tools/ilo_fidelity.py <來源資料夾>
npm run build
python -I tools/ilo_verify.py dist
```

## 清理規則（只動雜訊，不刪條文）

1. **驗 sha256**：每份來源與 manifest 的 sha256 比對，不符就不處理（本次 0 份不符）。
2. **frontmatter**：保留 code、type、category、year、title、subject、subcategory、status、source、source_url、fetched_at；title 的 `\[ \]` 還原為 `[ ]`。另從頁尾「Key Information」抽出 `adoption`（通過）、`entry_into_force`（生效）、`key_notes`（其餘短註記，例如「Convention currently open for denunciation」；頁面顯示為「NORMLEX 註記」）。頁面不用 `key_status`，不寫入 frontmatter。273 份有 Key Information；其餘（多為 R 系列舊建議書）本來就沒有。
3. **移除**：緊接 frontmatter 的 `# 編號 - 名稱` H1（頁面自己顯示標題）、「Display in:」行、「Go to article」與其後的錨點導覽行、`[Hide text](…)` 行、「See related」（含 `**####` 前綴、不分大小寫）或「Key Information」起到檔尾（含 See also 的 Ratifications 表）。
4. **17 份整段被 `**` 包住的建議書**（R053、R055、R057、R060、R071、R077、R087、R088、R101、R109、R112、R117、R119、R123、R127、R150、R196）：這幾份整份拿掉 `**`（包括內文裡的）。因為整份都是粗體，粗體在這裡是雜訊，拿掉後 `## 標題` 才會生效。`****`（兩段粗體相接）先轉成一個空格再拆。
5. **雙重編號**：來源是「markdown 序號 + 原文條號」疊加（例如 `1. 1\. text`、`6. 41\. text`、`08. 8\. text`、`3. 3.`）。處理成只留原文條號當作清單序號（`41. text`），清單從第一項的原文條號起算，子項縮排隨標記寬度同步調整。共 9,949 項；約 150 份文書的序號與原文條號不同（例如 R045 的第 36 條起、C075 零填補的 `08.`），改成原文條號後顯示的就是原文條號。條號不連續處（C046：2→1、R198：15→17）在頂層插入 `<!-- -->` 切開清單，讓每段的起始號碼生效。空內容的項目（如 C170 第 3 條後接 (1)(2)）把標記後的空行拿掉，子項才會巢狀在該條之下。
6. **normlex.ilo.org 連結**：指向本站已有的文書（`INSTRUMENT_ID` 在清單內，且不是 `#A…` 頁內錨點）改成站內 `/standards/<slug>/`（17 處）；含 `#A…` 頁內錨點的連結改成純文字（離開 NORMLEX 後無作用）；其餘不含 `#A` 的 normlex 外部頁連結（例如 MLC 修正案表的條文頁與「List Countries」）保留為外連，避免變成看起來壞掉的純文字。指向 ilo.org 其他網址的連結同樣保留。（舊版把這類連結一律轉純文字，件數以重跑後 `ilo_clean.py` 輸出的 `links_plain`、`links_external` 為準。）
7. **標題層級**：頁面的 H1 是文書名稱，內文不留 H1。內文標題依原層級的包含關係重排為 H2 起、不跳級（例如 Preamble `##` + Article `#####` 變成 `##` + `###`）。來源裡的內文 H1（MLC、R067、R074、R086、R167）一併納入重排。
8. **MLC-2006**：
   - 附錄 B5-I 的 Part I 與 Part II 都已替換（程式從 `### Appendix B5-I` 標題起到檔尾整段換成這一行說明）。附錄 B5-I（PDF 抽字錯亂的範例宣告，例如「Ma lowing referenced ship: time Labour Convention」）整段換成一行「此附錄為表格範本，版面無法以文字重現，請見 NORMLEX 原文」並附 NORMLEX 連結（該附錄的來源網址）。
   - 標題行「(Entry into force…)Adoption… Status…」抽進 frontmatter，不留在內文。
   - 「MLC, 2006 Contents」目錄（NORMLEX 頁內導覽，連結已無作用）整段移除；「Amendments」修正案表與 Regulations/Code 正文全留。
9. **C001**：來源抓取失敗（NORMLEX 重新導向超過 5 次），不產生內容檔；文書頁只顯示基本資料（取自 `ilo_instruments.json`）與「全文暫缺，請見 NORMLEX 原文」。

## 例外與已知問題

- **R167**：來源有 3 個項目是「bullet + `N\.`」（`- 2\. Benefits awarded…`），顯示成「• 2. …」。這和雙重編號是不同型態、只見於這一份，保留原樣（`ilo_verify.py` 會把它列為疑似雙重編號 x3，屬已知）。另外 `(q)`、`(b)`、`(c)` 三處獨立成行的項目標籤，原本讓子項被當成程式碼區塊，已把標籤併入清單項（沒有改文字）。
- **R020**：第 17 條下有獨立一行的「(1)」標籤，來源如此，未動。
- **R067 附件（Annex）**：核對來源，R067 不是整份被 `**` 包住的型態（17 份 WRAPPED 是整份逐行加粗）。它只有附件的「Guiding principles」條文逐行加 `**`，且附件自己註明「粗體段落是一般指導原則、子段落是應用建議」，粗體是原文有意義的區分，不是雜訊。因此不拆 `**`、不加進 WRAPPED，文字不動。
- **R053 等舊建議書**：頁首的「Replaced / Superseded by …」狀態行保留（有資訊價值），指向 R175 這類站內文書時連到站內頁。
- **其餘 PDF 轉文字痕跡**（MLC 附錄 A5-II 證書範本等版面）：除 B5-I 外未改，仍是來源的樣子；若要處理，需另行逐附錄判斷。
- **版型**：文書頁沒放右欄，只有單欄 `.prose`。表格改成可橫向捲動。

## 驗收結果（2026-12-17）

第 2 輪（opus 審查後）主線重跑，2026-12-17 11:41：`ilo_clean.py` 重產 407 份（`dbl_bold` 22 處，即 R067 附件「1. **9\. …」型雙重編號，條號移到粗體外、保留粗體；`links_external` 39 處 normlex 外部頁連結保留為外連）→ `ilo_fidelity.py` → `npm run build` → `ilo_verify.py dist`。

- `npm run build`：通過，445 頁，13.29 秒。
- `dist/standards/` 下 408 個文書頁（407 份全文 + C001 缺文頁）。
- `ilo_fidelity.py`：檢查 407 份（MLC-2006 為已知例外略過），英文字母序列不一致 0 份、數字序列不一致 0 份（數字檢查先以 `ilo_clean.fix_double_numbering` 去掉外層序號再比對）。
- `ilo_verify.py`：全部 408 頁無「Display in」「Hide text」「See related」「Go to article」「Key Information」字樣、無殘留 `**`、無 `#A` 錨點、每頁恰一個 H1、標題不跳級；站內 `/standards/` 連結無壞連結。唯一旗標是 R167 的 3 個 bullet+編號（見上）。
- 抽查 C193、R208、P029、MLC-2006、R053、C001：頁面存在且符合上述。
- 大小：`dist/` 約 33.0 MB，其中 `dist/standards/` 約 9.2 MB（MLC-2006 單頁約 0.4 MB）。
