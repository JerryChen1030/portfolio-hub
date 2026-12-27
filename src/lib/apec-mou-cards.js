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
  if (n.tag === 'button') return ''; // 「再看幾份」：專頁用自己的勾選框
  const attrs = Object.entries({ class: n.cls, href: n.href, ...n.attrs }).filter(([, v]) => v).map(([k, v]) => ` ${k}="${esc(v)}"`).join('');
  return `<${n.tag}${attrs}>${n.kids.map(html).join('')}</${n.tag}>`;
}

// 現況的排列順序；不在清單裡的排在後面。已失效、已屆滿的一律最後。
const ORDER = ['現行', '運作中', '洽商中', '現況未載明'];
const ended = (s) => /^(已失效|已屆滿)/.test(s);
const rank = (s) => (ended(s) ? ORDER.length + 1 : (ORDER.findIndex((x) => s.startsWith(x)) + ORDER.length + 1) % (ORDER.length + 1));
/** 卡片上的現況文字 */
const stateOf = (li) => li.kids[0].kids.find((k) => k.cls?.split(' ')[0] === 'st').kids.join('');

/**
 * @param en 經濟體英文名 @param zh 名稱轉中文。
 * 回傳 states（[現況, 份數]）、卡片清單 list（已失效的排最後，每張帶 data-s＝states 的序號）與共用註記 notes。
 */
export function mouCards(en, zh) {
  const ids = {};
  const $ = (i) => (ids[i] ||= new Node());
  const before = globalThis.document;
  globalThis.document = { querySelectorAll: () => [] };
  try {
    const draw = mou({
      $, el: (t, c, x) => new Node(t, c, x), add: (p, ...k) => (p.append(...k), p),
      go: (a, u) => { if (u.startsWith('https://')) a.href = u; }, zn: zh, sel: () => en,
      tr: { match: () => true, sort: () => 'new', own: () => false }, // 專頁列全部期間，沒有時間段控制項
    });
    draw(false);
  } finally {
    globalThis.document = before;
  }
  const [list, ...notes] = $('mou-list').kids;
  const cards = list?.tag === 'ul' ? list.kids : [];
  const count = new Map();
  for (const c of cards) count.set(stateOf(c), (count.get(stateOf(c)) || 0) + 1);
  const states = [...count].sort((a, b) => rank(a[0]) - rank(b[0]));
  const at = new Map(states.map(([s], k) => [s, k]));
  for (const c of cards) c.setAttribute('data-s', String(at.get(stateOf(c))));
  // 原本依最近一次的日期排；這裡只把已失效的挪到最後，其餘順序不動
  const sorted = [...cards].sort((a, b) => ended(stateOf(a)) - ended(stateOf(b)));
  return { states, list: cards.length ? `<ul class="mous">${sorted.map(html).join('')}</ul>` : '', notes: notes.map(html).join('') };
}
