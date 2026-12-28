// 給 test_apec_economy.py 用，印出三樣東西的 JSON：
// 1. 21 個經濟體專頁的內容（src/lib/apec-economy.js）；
// 2. 拿同一份資料實際跑 apec-charts.js 的 relation()（國與國關係圖），點開每一條線讀出的組合與文件；
// 3. 實際跑 apec-charts.js 的 economy()（圓環圖），讀出圖旁兩份清單。
// 用最小的假 DOM，不用任何套件，不需要先安裝或建置。
import { readFileSync } from 'node:fs';

const json = (f) => JSON.parse(readFileSync(new URL(`../../src/data/${f}`, import.meta.url), 'utf8'));
const cases = json('apec-cases.json'), feed = json('feed-events.json'), mou = json('apec-mou.json'), laws = json('apec-laws.json');

class El {
  constructor(tag) { this.tag = tag; this.children = []; this.attrs = {}; this.style = {}; this.own = ''; this.dataset = {}; this.clientWidth = 900; this.classList = { add() {}, toggle() {} }; }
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

const { relation, shape, economy: chart } = await import('../../src/scripts/apec-charts.js');
const { tieDocs } = await import('../../src/lib/apec-ties.js');
const { economy, CASE_LIMIT, EMPTY, NONE } = await import('../../src/lib/apec-economy.js');
const { signed } = await import('../../src/lib/apec-counts.js');
const { SLUGS } = await import('../../src/lib/apec-slugs.js');

relation('nations', {
  eco: cases.e.map((n, i) => [n, cases.en[i]]), names: { ...feed.names, ...mou.names }, themes: feed.themes,
  docs: tieDocs({ events: feed.events, pacts: mou.pacts }),
});
const lines = [...ids['nations-box'].walk()].filter((n) => n.attrs.class === 'gh');
const pairs = lines.map((line) => {
  line.onclick();
  const side = [...ids['nations-side'].walk()];
  return { head: side.find((n) => n.tag === 'h3').textContent, urls: side.filter((n) => n.tag === 'a').map((n) => n.href) };
});

const draw = chart({
  eco: cases.e.map((n, i) => [n, cases.en[i]]), names: {}, pick() {}, meet: async () => [],
  cosponsor: shape.cosponsor(signed(cases.c, 2006).map((r) => ({ y: r[0], p: r[5], c: r[6], s: r[7], self: r[13] }))),
});
const has = (n, cls) => String(n.className || '').split(' ').includes(cls);
const side = (box) => ({
  head: [...box.walk()].find((n) => has(n, 'ac-key')).textContent,
  rows: [...box.walk()].filter((n) => has(n, 'ac-item')).map((n) => [n.children[0].textContent, n.children[2].textContent]),
});
const rings = {};
for (const y of [2022, 2017, 2006]) rings[y] = cases.en.map((_, i) => { draw(i, y, -1); return ids['net-side'].children.slice(0, 2).map(side); });

process.stdout.write(JSON.stringify({
  limit: CASE_LIMIT, empty: EMPTY, none: NONE, slugs: SLUGS, pairs, rings,
  pages: cases.en.map((_, i) => {
    const E = economy(i, { cases, feed, mou, laws });
    return {
      total: E.total, cases: [...E.proposed, ...E.cosigned.slice(0, CASE_LIMIT)].map((c) => c.url), kinds: E.kindCounts, events: E.events.map((v) => v.u), pacts: E.pacts.length,
      gave: E.gave.map((x) => [x.k, x.n, x.of, x.hn, x.hof]), got: E.got.map((x) => [x.k, x.n, x.of, x.hn, x.hof]), own: [E.ownSigned, E.ownSignedH],
      partners: E.partners.map((x) => ({ name: x.name, zh: x.zh, urls: x.docs.map((d) => d.u) })),
    };
  }),
}));
