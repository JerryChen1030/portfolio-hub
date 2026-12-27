// 經濟體專頁的備忘錄卡片：建置時直接執行 /apec/bilateral/ 用的 mou()，把它產生的節點轉成 HTML，
// 現況名稱、判定、效期文字和那一頁是同一套程式。「今天」是建置當天（台北時區）。
import { mou } from '../scripts/apec-mou.js';

class Node {
  constructor(tag = 'div', cls = '', text) { this.tag = tag; this.cls = cls; this.kids = text == null ? [] : [String(text)]; this.attrs = {}; this.style = {}; this.dataset = {}; this.classList = { toggle() {} }; }
  append(...k) { this.kids.push(...k); }
  replaceChildren(...k) { this.kids = k; }
  setAttribute(k, v) { this.attrs[k] = v; }
  set textContent(v) { this.kids = [String(v)]; }
}
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
function html(n) {
  if (!(n instanceof Node)) return esc(n);
  if (n.tag === 'button') return ''; // 「再看幾份」：專頁全部列出，不需要
  const attrs = Object.entries({ class: n.cls, href: n.href, ...n.attrs }).filter(([, v]) => v).map(([k, v]) => ` ${k}="${esc(v)}"`).join('');
  return `<${n.tag}${attrs}>${n.kids.map(html).join('')}</${n.tag}>`;
}

/** @param en 經濟體英文名 @param zh 名稱轉中文。回傳卡片清單與共用註記的 HTML */
export function mouCards(en, zh) {
  const ids = {};
  const $ = (i) => (ids[i] ||= new Node());
  const before = globalThis.document;
  globalThis.document = { querySelectorAll: () => [] };
  try {
    const draw = mou({
      $, el: (t, c, x) => new Node(t, c, x), add: (p, ...k) => (p.append(...k), p),
      go: (a, u) => { if (u.startsWith('https://')) a.href = u; }, zn: zh, sel: () => en,
    });
    draw(false);
  } finally {
    globalThis.document = before;
  }
  return $('mou-list').kids.map(html).join('');
}
