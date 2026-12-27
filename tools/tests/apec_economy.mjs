// 給 test_apec_economy.py 用，印出兩樣東西的 JSON：
// 1. 21 個經濟體專頁的內容（src/lib/apec-economy.js）；
// 2. 拿同一份資料實際跑 apec-charts.js 的 relation()（國與國關係圖），點開每一條線讀出的組合與文件。
// 用最小的假 DOM，不用任何套件，不需要先安裝或建置。
import { readFileSync } from 'node:fs';

const json = (f) => JSON.parse(readFileSync(new URL(`../../src/data/${f}`, import.meta.url), 'utf8'));
const cases = json('apec-cases.json'), feed = json('feed-events.json'), mou = json('apec-mou.json');

class El {
  constructor(tag) { this.tag = tag; this.children = []; this.attrs = {}; this.style = {}; this.own = ''; this.clientWidth = 900; this.classList = { add() {}, toggle() {} }; }
  append(...k) { this.children.push(...k); }
  prepend(...k) { this.children.unshift(...k); }
  replaceChildren(...k) { this.children = k; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  set textContent(v) { this.own = String(v); this.children = []; }
  get textContent() { return this.own + this.children.map((c) => (typeof c === 'string' ? c : c.textContent)).join(''); }
  *walk() { yield this; for (const c of this.children) if (c instanceof El) yield* c.walk(); }
}
const ids = {};
globalThis.document = { getElementById: (i) => (ids[i] ||= new El('div')), createElement: (t) => new El(t), createElementNS: (_, t) => new El(t), body: new El('body') };
globalThis.matchMedia = () => ({ matches: true });
globalThis.addEventListener = () => {};
globalThis.ResizeObserver = class { observe() {} };
globalThis.requestAnimationFrame = () => 0;
globalThis.cancelAnimationFrame = () => {};
globalThis.innerWidth = 1280;

const { relation, shape } = await import('../../src/scripts/apec-charts.js');
const { economy, CASE_LIMIT, EMPTY } = await import('../../src/lib/apec-economy.js');
const { SLUGS } = await import('../../src/lib/apec-slugs.js');

relation('nations', false, {
  eco: cases.e.map((n, i) => [n, cases.en[i]]), names: { ...feed.names, ...mou.names }, themes: feed.themes,
  events: shape.events(feed.events), pacts: shape.pacts(mou.pacts),
});
const lines = [...ids['nations-box'].walk()].filter((n) => n.attrs.class === 'gh');
const pairs = lines.map((line) => {
  line.onclick();
  const side = [...ids['nations-side'].walk()];
  return { head: side.find((n) => n.tag === 'h3').textContent, urls: side.filter((n) => n.tag === 'a').map((n) => n.href) };
});

process.stdout.write(JSON.stringify({
  limit: CASE_LIMIT, empty: EMPTY, slugs: SLUGS, pairs,
  pages: cases.en.map((_, i) => {
    const E = economy(i, { cases, feed, mou });
    return {
      total: E.total, cases: E.cases.map((c) => c.url), kinds: E.kindCounts, events: E.events.map((v) => v.u), pacts: E.pacts.length,
      gave: E.gave.map((x) => [x.k, x.n, x.of]), got: E.got.map((x) => [x.k, x.n, x.of]), own: E.ownSigned,
      partners: E.partners.map((x) => ({ name: x.name, zh: x.zh, urls: x.docs.map((d) => d.u) })),
    };
  }),
}));
