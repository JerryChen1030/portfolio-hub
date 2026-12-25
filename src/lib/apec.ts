// 建置時檢查 feed-events.json：欄位、日期、連結、經濟體名稱。格式錯就讓建置失敗。
interface Ev { d: string; k: number; t: string; s: string; a: string[]; lv: string; st: string; src: string; u: string; auto?: number }
interface Feed { checked: string; names: Record<string, string>; gaps: Record<string, string>; events: Ev[] }

export function checkEvents(feed: Feed, economies: string[]): void {
  const known = new Set([...economies, ...Object.keys(feed.names)]);
  const seen = new Set<string>();
  for (const v of feed.events) {
    const bad = (m: string) => { throw new Error(`feed-events.json ${v.d} ${v.t}: ${m}`); };
    if (!/^20(1[6-9]|2\d)-(0[1-9]|1[0-2])(-(0[1-9]|[12]\d|3[01]))?$/.test(v.d)) bad('日期格式錯誤');
    if (![0, 1, 2].includes(v.k)) bad('類別錯誤');
    if (!v.t || !v.s || !v.src) bad('缺少標題、摘要或來源');
    if (!/^https:\/\//.test(v.u)) bad('連結必須是 https');
    if (!v.a.length || !v.a.some((a) => economies.includes(a))) bad('沒有 APEC 經濟體');
    for (const a of v.a) if (!known.has(a)) bad(`名稱不在清單：${a}`);
    const key = `${v.d}|${v.t}`;
    if (seen.has(key)) bad('重複');
    seen.add(key);
  }
}
