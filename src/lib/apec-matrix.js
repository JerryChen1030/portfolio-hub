// 經濟體往來圖（/apec/bilateral/ 的對照矩陣）的計算：建置時畫靜態畫面、瀏覽器端套篩選，都用這一支，數字才會一致。
// 左下是雙邊往來筆數（配對規則在 apec-ties.js），右上是 APEC 提案由對方聯署的比例（母體同 apec-counts.js 的 signed）。
import { DEFAULT_FROM, inPeriod, signed } from './apec-counts.js';
import { counted } from './apec-ties.js';

/** 兩方合計不到這麼多案就不算比例，只寫案數 */
export const FLOOR = 10;
export const BINS = [['2000前', 0, 1999], ['00–04', 2000, 2004], ['05–09', 2005, 2009], ['10–14', 2010, 2014], ['15–19', 2015, 2019], ['20–24', 2020, 2024], ['25起', 2025, 9999]];
export const SHORT = { 會談: '會', 協議: '協', 備忘錄: '備' };
export const ym = (d) => d.slice(0, 7).replace('-', '/');
export const pct = (n, m) => `${Math.round((n * 100) / m)}%`;
const NOTE = { s: '', o: '，現況未載明', t: '，洽商中不計數', x: '，已失效不計數', n: '，只有公告不計數' };
/** 方塊的無障礙名稱 */
export const glyphName = (d) => d.kind + (d.tri ? '（三方）' : '') + NOTE[d.g];

/** 從案件總表抽出這張圖要用的部分，寫進網頁，不用為此下載整份案件資料 */
export function cosign(cases) {
  const rows = signed(cases.c), N = cases.e.length, all = new Map();
  for (const r of inPeriod(cases.c)) for (const p of r[5]) for (const c of r[6]) if (p !== c) all.set(p * N + c, (all.get(p * N + c) || 0) + 1);
  const ids = cases.e.map((_, i) => i);
  return {
    from: DEFAULT_FROM,
    of: ids.map((i) => rows.filter((r) => r[5].includes(i)).length), // 各經濟體提出的案
    usual: ids.map((i) => { const q = rows.filter((r) => !r[5].includes(i)); return [q.filter((r) => r[6].includes(i)).length, q.length]; }), // 聯署他方提案：幾案、共幾案
    all: [...all], // 所有論壇，只供對照：[提案方 * N + 聯署方, 案數]
    c: rows.map((r) => [r[0], r[4], r[14], r[5], r[6], r[7]]),
  };
}

/** @param docs tieDocs() 的結果 @param date 資料日期；「近五年」從這一年往回算，不看讀者的時鐘 */
export function matrix({ zh, en, docs, cosign: K, date }) {
  const N = zh.length, year = +date.slice(0, 4), at = new Map(en.map((n, i) => [n, i])), key = (i, j) => (i < j ? i * N + j : j * N + i);
  const list = docs.map((d) => ({ ...d, a: d.a.filter((n) => at.has(n)).map((n) => at.get(n)) })).filter((d) => d.a.length > 1);
  const low = new Map(), pairs = [];
  for (let i = 0; i < N; i++) for (let j = i + 1; j < N; j++) { pairs.push([i, j]); low.set(key(i, j), []); }
  for (const d of list) for (let x = 0; x < d.a.length; x++) for (let y = x + 1; y < d.a.length; y++) low.get(key(d.a[x], d.a[y])).push(d);
  const co = new Map(), all = new Map(K.all), rate = (p) => K.usual[p][0] / K.usual[p][1];
  for (const r of K.c) for (const p of r[3]) for (const c of r[4]) if (p !== c) co.set(p * N + c, (co.get(p * N + c) || 0) + 1);

  const hit = (d, S = {}) => (!S.kind || d.kind === S.kind) && (!S.from || d.y.some((y) => y >= S.from));
  const docsOf = (i, j) => low.get(key(i, j));
  const name = (i, j) => (i < j ? `${zh[i]}－${zh[j]}` : `${zh[j]}－${zh[i]}`);
  /** 雙邊往來：q 符合篩選的全部文件、c 其中計數的、idle 只剩不計數的時候標什麼 */
  const tie = (i, j, S) => {
    const q = docsOf(i, j).filter((d) => hit(d, S)), c = q.filter(counted), some = (g) => q.some((d) => d.g === g);
    return { q, c, n: c.length, themes: [...new Set(c.flatMap((d) => d.th))], fresh: c.some((d) => d.y.some((y) => y >= year - 4)), last: c.reduce((m, d) => (d.d > m ? d.d : m), ''),
      idle: c.length || !q.length ? '' : some('t') ? '只有洽商中' : some('n') ? '只有公告' : '只有已失效' };
  };
  /** 提案聯署。t：3 一半以上（含剛好一半）、2 四分之一以上不到一半、1 不到四分之一、9 合計不到 FLOOR 案、0 有提案但對方都沒聯署、8 兩方都沒有提案可算 */
  const share = (i, j) => {
    const [x, y] = i < j ? [i, j] : [j, i], ab = co.get(x * N + y) || 0, ba = co.get(y * N + x) || 0, n = ab + ba, m = K.of[x] + K.of[y];
    return { x, y, ab, ba, n, m, one: n > 0 && !(ab && ba), usual: m ? (K.of[x] * rate(y) + K.of[y] * rate(x)) / m : 0, all: (all.get(x * N + y) || 0) + (all.get(y * N + x) || 0),
      t: !m ? 8 : !n ? 0 : m < FLOOR ? 9 : n * 2 >= m ? 3 : n * 4 >= m ? 2 : 1 };
  };
  const shareText = (b) => (b.t === 8 ? '兩方都沒有提案可算' : !b.n ? `兩方合計提 ${b.m} 案，對方都沒有聯署` : b.t === 9 ? `兩方合計提 ${b.m} 案，對方聯署 ${b.n} 案` : `${pct(b.n, b.m)}，平常約 ${pct(b.usual, 1)}`);
  /** 有沒有收錄雙邊文件，不受篩選影響 */
  const has = (i, j) => docsOf(i, j).filter(counted).length;
  const missing = (i, j) => (docsOf(i, j).length ? '不在目前的篩選內' : '雙邊文件未收錄');
  /** 左下、右上一格的樣式、文字與說明 */
  const cellLow = (i, j, S) => {
    const a = tie(i, j, S);
    return a.n ? { cls: `a${Math.min(a.n, 4)}${a.fresh ? ' new' : ''}`, text: String(a.n), say: `雙邊往來 ${a.n} 筆，最近一次 ${ym(a.last)}` }
      : a.idle ? { cls: 'at', text: { 只有洽商中: '洽', 只有公告: '告', 只有已失效: '失' }[a.idle], say: `${a.idle}，不計數` } : { cls: '', text: '', say: missing(i, j) };
  };
  const cellUp = (i, j) => {
    const b = share(i, j), text = { 8: '–', 0: '0', 9: `${b.n}案` }[b.t] ?? pct(b.n, b.m);
    return { cls: { 8: 'zz', 0: 'z0', 9: 'bh' }[b.t] || `b${b.t}`, text, say: (b.t && b.t < 4 ? '提案聯署 ' : '') + shareText(b) + (b.t === 9 ? `，不到 ${FLOOR} 案不算比例` : '') + (b.one ? '，單向' : '') };
  };
  /** 最近一次：只簽過一次、超過五年但仍有效的備忘錄，寫哪一年簽、現況如何 */
  const recent = (c) => {
    const d = c[0];
    if (!d) return '';
    return d.kind === '備忘錄' && d.ev.length === 1 && d.g === 's' && +d.d.slice(0, 4) < year - 5 ? `${d.d.slice(0, 4)} 年${d.dl}，${d.st}` : `最近一次 ${ym(d.d)}`;
  };
  const totals = (S) => {
    const q = pairs.map(([i, j]) => tie(i, j, S)), c = list.filter((d) => hit(d, S) && counted(d));
    return { pairs: q.filter((a) => a.n).length, talk: q.filter((a) => a.idle === '只有洽商中').length, docs: c.length, unknown: c.filter((d) => d.g === 'o').length };
  };
  const totalText = (S) => {
    const t = totals(S);
    return `目前 ${t.pairs} 組、${t.docs} 筆往來（不含已失效、洽商中與個案公告）${t.unknown ? `，其中 ${t.unknown} 筆備忘錄現況未載明` : ''}${t.talk ? `；另有 ${t.talk} 組洽商中` : ''}。資料到 ${date.replaceAll('-', '/')}。`;
  };
  // 「只有洽商中或公告」那一段也包含只剩已失效的
  const tieTiers = (S) => {
    const q = pairs.map((p) => [p, tie(...p, S)]), pick = (f) => q.filter(([, a]) => f(a)).map(([p]) => p);
    return [['4 筆以上', pick((a) => a.n > 3)], ['3 筆', pick((a) => a.n === 3)], ['2 筆', pick((a) => a.n === 2)], ['1 筆', pick((a) => a.n === 1)], ['只有洽商中、公告或已失效，不計數', pick((a) => a.idle)]].filter(([, p]) => p.length);
  };
  const shareTiers = (gap) => [['一半以上', 3], ['四分之一以上，不到一半', 2], ['不到四分之一', 1], [`兩方合計不到 ${FLOOR} 案，只寫案數`, 9]]
    .map(([t, k]) => [t, pairs.filter((p) => share(...p).t === k && !(gap && has(...p)))]).filter(([, p]) => p.length);

  return { N, zh, year, date, pairs, K, hit, docsOf, name, tie, share, shareText, has, missing, cellLow, cellUp, recent, totals, totalText, tieTiers, shareTiers };
}
