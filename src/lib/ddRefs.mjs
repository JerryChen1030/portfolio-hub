// 把盡職調查頁比較欄裡引到的文件變成連結。建置時執行；測試也用 node 載入同一支。
// ILO 公約、議定書、建議書靠編號查 ilo_instruments.json；其他文件靠 due-diligence-refs.json。

const NUMS = String.raw`\d{1,3}(?:\s*、\s*\d{1,3})*`;
// 「字第 n 號」「第 n 號令／函／公告」是公文文號，不是 ILO 文書。
const GROUP = new RegExp(String.raw`(?<!字\s?)第\s*(${NUMS})\s*號(?!\s*(?:令|函|公告))`, 'g');
// 編號後面要接得到公約／建議書／議定書（中間可以隔其他編號與公約名稱），才算 ILO 文書。
const KIND = new RegExp(
  String.raw`^((?:\s*(?:與|及|和|、)\s*第\s*${NUMS}\s*號)*)(\s*(?:《[^》]*?(公約|建議書|議定書)》|[一-鿿]{0,12}?(公約|建議書|議定書)))`,
);
const LETTER = { 公約: 'C', 建議書: 'R', 議定書: 'P' };

function numberSpans(text, urlOf) {
  const spans = [];
  for (const m of text.matchAll(GROUP)) {
    const end = m.index + m[0].length;
    const kind = KIND.exec(text.slice(end));
    if (!kind) continue;
    const letter = LETTER[kind[3] ?? kind[4]];
    // 這組後面沒有別組時，連結文字連公約名稱一起包進去。
    const tail = kind[1] ? 0 : kind[2].length;
    const nums = [...m[1].matchAll(/\d+/g)];
    const base = m.index + m[0].indexOf(m[1]);
    nums.forEach((n, k) => {
      const code = letter + n[0].padStart(3, '0');
      spans.push({
        start: k === 0 ? m.index : base + n.index,
        end: k === nums.length - 1 ? end + tail : base + n.index + n[0].length,
        code,
        href: urlOf.get(code),
      });
      // 「第 29 號公約及其議定書」的議定書沒有自己的編號。
      const protocol = /^及其(議定書)/.exec(text.slice(end + tail));
      if (protocol && letter === 'C' && k === nums.length - 1) {
        const p = 'P' + code.slice(1);
        const start = end + tail + 2;
        spans.push({ start, end: start + protocol[1].length, code: p, href: urlOf.get(p) });
      }
    });
  }
  // 直接寫代號的，例如 P029。
  for (const m of text.matchAll(/(?<![A-Za-z0-9])[CPR]\d{3}(?![0-9])/g)) {
    spans.push({ start: m.index, end: m.index + m[0].length, code: m[0], href: urlOf.get(m[0]) });
  }
  return spans;
}

/**
 * @param {string} text 比較欄原文
 * @param {{instruments: {code: string, url: string}[], refs: object[], items: {n: string, u: string}[], self: number}} ctx
 * @returns {{segments: {t: string, href?: string}[], missing: string[]}}
 */
export function linkify(text, { instruments, refs, items, self }) {
  const urlOf = new Map(instruments.map((x) => [x.code, x.url]));
  const spans = numberSpans(text, urlOf);
  for (const ref of refs) {
    let href = ref.url ?? (ref.code && urlOf.get(ref.code));
    if (ref.row) {
      const at = items.findIndex((x) => x.n === ref.row);
      // 指到自己那一列沒有用，改給該列的官方原文。
      if (at >= 0) href = at === self ? items[at].u : `#dd-${at}`;
    }
    for (const name of ref.match) {
      for (let at = text.indexOf(name); at >= 0; at = text.indexOf(name, at + name.length)) {
        spans.push({ start: at, end: at + name.length, code: name, href });
      }
    }
  }
  spans.sort((a, b) => a.start - b.start || b.end - a.end);
  const segments = [];
  const missing = [];
  let done = 0;
  for (const s of spans) {
    if (s.start < done) continue;
    if (!s.href) {
      missing.push(s.code);
      continue;
    }
    if (s.start > done) segments.push({ t: text.slice(done, s.start) });
    segments.push({ t: text.slice(s.start, s.end), href: s.href });
    done = s.end;
  }
  if (done < text.length) segments.push({ t: text.slice(done) });
  return { segments, missing };
}
