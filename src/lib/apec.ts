// 建置時檢查 feed-events.json：欄位、日期、連結、經濟體名稱。格式錯就讓建置失敗。
interface Ev { d: string; k: number; t: string; s: string; a: string[]; lv: string; st: string; src: string; u: string; auto?: number; tp?: string[]; fm?: string[] }
const FORMS = ['雙邊', '多邊', '第三地', '視訊'];
// 來源類型。自動匯入只能用前四種（tools/check_events.py 的 SOURCES）；專業機構是律師事務所與顧問公司，研究機構含官方研究機構。
const SOURCES = ['官方', '國際組織', '官媒', '媒體', '法規資料庫', '專業機構', '研究機構'];
interface Feed { checked: string; themes: string[]; names: Record<string, string>; gaps: Record<string, string>; events: Ev[] }

export function checkEvents(feed: Feed, economies: string[]): void {
  const known = new Set([...economies, ...Object.keys(feed.names)]);
  const seen = new Set<string>();
  for (const v of feed.events) {
    const bad = (m: string) => { throw new Error(`feed-events.json ${v.d} ${v.t}: ${m}`); };
    if (!/^20(1[6-9]|2\d)-(0[1-9]|1[0-2])(-(0[1-9]|[12]\d|3[01]))?$/.test(v.d)) bad('日期格式錯誤');
    if (![0, 1, 2].includes(v.k)) bad('類別錯誤');
    if (!v.t || !v.s || !v.src) bad('缺少標題、摘要或來源');
    if (!SOURCES.includes(v.src)) bad(`來源類型不在清單：${v.src}`);
    if (!/^https:\/\//.test(v.u)) bad('連結必須是 https');
    if (!v.a.length || !v.a.some((a) => economies.includes(a))) bad('沒有 APEC 經濟體');
    for (const a of v.a) if (!known.has(a)) bad(`名稱不在清單：${a}`);
    if (v.tp && (v.tp.length > 3 || new Set(v.tp).size !== v.tp.length || v.tp.some((x) => !feed.themes.includes(x)))) bad('主題不在清單、重複或超過 3 個');
    if (v.fm && (v.k !== 0 || new Set(v.fm).size !== v.fm.length || v.fm.some((x) => !FORMS.includes(x)))) bad('會談形式不在清單，或不是會談');
    const key = `${v.d}|${v.t}`;
    if (seen.has(key)) bad('重複');
    seen.add(key);
  }
}

// 建置時檢查 apec-mou.json（勞務備忘錄，人工核對後更新）：名稱、日期、連結、重複。
interface Pacts { checked: string; names: Record<string, string>; gaps: [string, string, string[][]?][]; notes: { r: string; p: string; t: string; q: string[][] }[]; pacts: { r: string; s: string; p: string; st: string; b?: string; w?: string; t: string; n?: string; e: string[][]; ef?: string; tm?: string; rn?: string; ar?: number; x?: string; xc?: number; xb?: string; q?: string[][] }[] }
const PACT_STATES = ['現行', '運作中', '現況未載明', '已簽、尚未生效', '洽商中', '已屆滿、洽簽新約', '已失效'];

export function checkPacts(data: Pacts, names: string[]): void {
  const known = new Set([...names, ...Object.keys(data.names)]);
  const day = /^(19|20)\d\d(-(0[1-9]|1[0-2])(-(0[1-9]|[12]\d|3[01]))?)?$/;
  const seen = new Set<string>();
  for (const n of data.notes) if (!n.t || !data.pacts.some((p) => p.r === n.r && p.p === n.p) || n.q.some((x) => !/^https:\/\//.test(x[1]))) throw new Error(`apec-mou.json 共用註記 ${n.r}|${n.p}: 格式錯誤`);
  for (const p of data.pacts) {
    const key = `${p.r}|${p.s}|${p.p}`;
    const bad = (m: string) => { throw new Error(`apec-mou.json ${key}: ${m}`); };
    if (seen.has(key)) bad('重複');
    seen.add(key);
    if (!known.has(p.r) || !known.has(p.s) || p.r === p.s) bad('名稱不在清單');
    if (!p.t || !PACT_STATES.includes(p.st)) bad('缺少說明或現況不在清單');
    if ((p.x && !day.test(p.x)) || (p.ef && !day.test(p.ef))) bad('生效日或到期日格式錯誤');
    if (p.ef && p.x && p.ef >= p.x) bad('到期日早於生效日');
    if ((p.xc && (!p.x || !p.tm)) || (p.xb && !p.xc)) bad('推算的到期日要有期限');
    // 依據，每份都用同一套規則。現行：甲＝在載明的期限內；乙＝條文寫明由一方通知才終止或自動延長。運作中：丙＝官方頁仍列為運作中，不代表文件有效
    if ((p.st === '現行') !== ['甲', '乙'].includes(p.b ?? '') || (p.st === '運作中') !== (p.b === '丙')) bad('現行要寫依據甲或乙，運作中要寫依據丙，其他現況不寫');
    if (p.b === '甲' && !(p.ef && p.x && p.x >= data.checked)) bad('依據甲要有生效日和還沒過的到期日');
    if (p.b === '乙' && !(p.ef && p.rn)) bad('依據乙要有生效日和終止或延長規定');
    if (p.b === '丙' && !(p.w && [...(p.q ?? []).map((x) => x[2]), ...p.e.map((x) => x[3])].includes('官方'))) bad('依據丙要寫明官方頁並附連結');
    if (p.ar && !p.rn) bad('自動延長要寫明延長規定');
    for (const [t, u, k] of p.q ?? []) if (!t || !k || !/^https:\/\//.test(u)) bad('佐證連結格式錯誤');
    if (!p.e.length) bad('沒有任何時間點');
    for (const [d, t, u, k] of p.e) {
      if (!day.test(d) || !t || !k) bad(`時間點格式錯誤：${d}`);
      if (!/^https:\/\//.test(u)) bad('連結必須是 https');
    }
  }
}
