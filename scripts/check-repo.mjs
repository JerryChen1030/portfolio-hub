// repo 規範檢查：schema 管不到的跨檔規則。CI 在 npm run build 之後執行（npm run check:repo）。
// 沒有外部依賴，只用 Node 內建模組。任何一項不過就以結束碼 1 結束。
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const rel = (p) => path.relative(root, p).split(path.sep).join('/');
const read = (p) => fs.readFileSync(p, 'utf8');

const failures = [];
const fail = (msg) => failures.push(msg);
const notes = [];

// ---------- 讀 translation frontmatter ----------
const translationDir = path.join(root, 'src', 'content', 'translation');
const publicDir = path.join(root, 'public');
const transPublicDir = path.join(publicDir, 'translations');

function parseFrontmatter(text) {
  const m = text.match(/^---\r?\n([\s\S]*?)\r?\n---/);
  if (!m) return null;
  const data = {};
  for (const line of m[1].split(/\r?\n/)) {
    const kv = line.match(/^([A-Za-z][\w-]*):\s*(.*)$/);
    if (!kv) continue;
    let v = kv[2].trim();
    if ((v.startsWith('"') && v.endsWith('"')) || (v.startsWith("'") && v.endsWith("'"))) v = v.slice(1, -1);
    data[kv[1]] = v;
  }
  return data;
}

const entries = fs
  .readdirSync(translationDir)
  .filter((f) => f.endsWith('.md'))
  .sort()
  .map((f) => {
    const file = path.join(translationDir, f);
    return { file, slug: f.replace(/\.md$/, ''), data: parseFrontmatter(read(file)) };
  });

// ---------- 1. public/translations 內不得有內嵌 <style>；必須引用共用 CSS ----------
for (const f of fs.readdirSync(transPublicDir).filter((x) => x.endsWith('.html'))) {
  const text = read(path.join(transPublicDir, f));
  if (/<style[\s>]/i.test(text)) fail(`public/translations/${f}: 不得內嵌 <style>，請引用 /translations/bilingual.css`);
  if (!/<link[^>]+href=['"]\/translations\/bilingual\.css['"]/i.test(text)) {
    fail(`public/translations/${f}: 缺少 /translations/bilingual.css 的 <link>`);
  }
}

// ---------- 2. translation 的 sourceUrl、order、檔案對應 ----------
const orders = new Map();
for (const e of entries) {
  const name = rel(e.file);
  if (!e.data) {
    fail(`${name}: 找不到 frontmatter`);
    continue;
  }
  if (!/^https:\/\//.test(e.data.sourceUrl ?? '')) fail(`${name}: sourceUrl 必須是 https（目前：${e.data.sourceUrl ?? '(缺)'}）`);

  const order = Number(e.data.order);
  if (!Number.isInteger(order) || order <= 0) {
    fail(`${name}: order 必須是正整數（目前：${e.data.order ?? '(缺)'}）`);
  } else {
    if (!orders.has(order)) orders.set(order, []);
    orders.get(order).push(e.slug);
  }

  for (const key of ['html', 'pdf']) {
    const v = e.data[key];
    if (v && !fs.existsSync(path.join(publicDir, v))) fail(`${name}: ${key} 指向的檔案不存在：public${v}`);
  }
  if (Number.isNaN(Date.parse(e.data.published ?? ''))) fail(`${name}: published 不是可解析的日期（目前：${e.data.published ?? '(缺)'}）`);
}
for (const [order, slugs] of orders) {
  if (slugs.length > 1) fail(`translation order 重複：${order} 被 ${slugs.join('、')} 同時使用`);
}

// ---------- 3. RSS 必須收錄 translation ----------
const rssSource = read(path.join(root, 'src', 'pages', 'rss.xml.js'));
if (!/getCollection\(\s*['"]translation['"]/.test(rssSource)) fail("src/pages/rss.xml.js 沒有收錄 getCollection('translation')");

// 有建置結果時，再核對 dist/rss.xml：譯文則數與每則 link 的目標檔案
const distDir = path.join(root, 'dist');
const rssXmlPath = path.join(distDir, 'rss.xml');
if (fs.existsSync(rssXmlPath)) {
  const xml = read(rssXmlPath);
  const links = [...xml.matchAll(/<item>[\s\S]*?<link>([^<]+)<\/link>/g)].map((m) => m[1]);
  const expectedHtml = entries.filter((e) => e.data && e.data.private !== 'true').map((e) => e.data.html);
  let translationItems = 0;
  for (const link of links) {
    const pathname = new URL(link).pathname;
    const target = path.join(distDir, decodeURIComponent(pathname));
    const isDir = pathname.endsWith('/');
    const ok = fs.existsSync(isDir ? path.join(target, 'index.html') : target);
    if (!ok) fail(`dist/rss.xml: link 的目標不存在於 dist：${link}`);
    if (expectedHtml.includes(pathname)) translationItems++;
  }
  if (translationItems !== expectedHtml.length) {
    fail(`dist/rss.xml: 譯文應有 ${expectedHtml.length} 則，實際 ${translationItems} 則`);
  }
} else if (process.env.CI) {
  fail('dist/rss.xml 不存在：CI 內必須先 npm run build 再跑本腳本，不得略過 RSS 核對');
} else {
  notes.push('dist/rss.xml 不存在，略過建置結果核對（本機單跑；請先 npm run build 才算核對過 RSS）');
}

// ---------- 4. 雙語 CSS 的色彩變數與 BaseLayout 一致 ----------
function tokens(block) {
  const out = {};
  for (const m of block.matchAll(/(--[\w-]+)\s*:\s*([^;]+);/g)) out[m[1]] = m[2].trim();
  return out;
}
function themeTokens(text) {
  const light = text.match(/:root\s*\{([^}]*)\}/);
  const dark = text.match(/prefers-color-scheme:\s*dark\s*\)\s*\{\s*:root\s*\{([^}]*)\}/);
  return { light: light ? tokens(light[1]) : {}, dark: dark ? tokens(dark[1]) : {} };
}
const layoutTheme = themeTokens(read(path.join(root, 'src', 'layouts', 'BaseLayout.astro')));
const cssTheme = themeTokens(read(path.join(transPublicDir, 'bilingual.css')));
for (const mode of ['light', 'dark']) {
  for (const [name, value] of Object.entries(layoutTheme[mode])) {
    if (name === '--accent' && mode === 'dark') continue; // BaseLayout 的深色模式沿用淺色 accent
    if (cssTheme[mode][name] !== value) {
      fail(`bilingual.css 的 ${mode} ${name} 與 BaseLayout 不一致（BaseLayout：${value}，bilingual.css：${cssTheme[mode][name] ?? '(缺)'}）`);
    }
  }
}
if (!('--accent' in cssTheme.light)) fail('bilingual.css 缺少 --accent');

// ---------- 結果 ----------
for (const n of notes) console.log(`note: ${n}`);
if (failures.length > 0) {
  console.error(`check-repo: ${failures.length} 項不通過`);
  for (const f of failures) console.error(`  - ${f}`);
  process.exit(1);
}
console.log(`check-repo: 通過（translation ${entries.length} 篇，order ${[...orders.keys()].sort((a, b) => a - b).join(',')}）`);
