// 清單的篩選、時間段、排序、關鍵字搜尋與分批載入。網頁裡有前 50 則；其餘在捲到底、篩選、搜尋或連到特定條目時才下載一次。
// 首頁清單只有最近 30 天：選了時間段就改用全部動態（另一個檔），不在 30 天裡默默找。
import { sortItems } from '../lib/daterange.js';
import { timeRange } from './time-range.js';

const PAGE = 50, KEYS = ['line', 'tag', 'region', 'dt'];
const $ = (id) => document.getElementById(id);
const rail = $('lrail'), feed = $('feed'), active = $('active'), more = $('more'), find = $('find'), empty = $('emptyMsg');

if (rail && feed && active) {
  const tpl = document.createElement('template');
  const node = (i) => { if (!i.el) { tpl.innerHTML = i.html; i.el = tpl.content.firstElementChild; } return i.el; };
  const words = (i) => (i.text ??= (node(i).textContent ?? '').toLowerCase());
  const inline = [...feed.querySelectorAll('.item')].map((el) => ({ line: el.dataset.line, tag: el.dataset.tags.split('|'), region: el.dataset.region, dt: el.dataset.dt, day: el.dataset.day, label: el.closest('.day-group').querySelector('.day').firstChild.textContent, stars: Number(el.dataset.stars ?? 0), cap: !!el.dataset.cap, el }));
  // recent：這一頁原本的清單；full：首頁的全部動態；base：目前篩選用的那一份。
  const recent = [...inline];
  let full = null, base = recent;
  const names = Object.fromEntries([...rail.querySelectorAll('.opt[data-k="line"]')].map((b) => [b.dataset.v, b.childNodes[1]?.textContent?.trim()]));
  const heading = feed.querySelector('.day')?.tagName ?? 'h2';
  let S = {}, limit = PAGE, hits = recent, turn = 0, loading = null, loadingFull = null, whole = !feed.dataset.more;
  const tr = timeRange(() => go(S));
  const order = () => tr?.sort() ?? 'new';
  const needFull = () => !!tr?.own() && !!feed.dataset.all;

  const fetchRows = (url) => fetch(url).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then((rows) => rows.map(([line, tags, region, dt, day, label, html, stars, cap]) => ({ line, tag: tags.split('|'), region, dt, day, label, html, stars, cap: !!cap })));
  const load = () => (loading ??= fetchRows(feed.dataset.more).then((rows) => { recent.push(...rows); whole = true; }).catch((e) => { loading = null; throw e; }));
  const loadFull = () => (loadingFull ??= fetchRows(feed.dataset.all).then((rows) => { full = [...inline, ...rows]; }).catch((e) => { loadingFull = null; throw e; }));

  const ok = (i, s) => (!tr || tr.match(i.day)) && (!s.line || i.line === s.line) && (!s.tag || i.tag.includes(s.tag)) && (!s.region || i.region === s.region) && (!s.dt || i.dt === s.dt) && (!s.q || s.q.toLowerCase().split(/\s+/).every((w) => words(i).includes(w)));
  const filtered = () => KEYS.some((k) => S[k]) || !!S.q || !!tr?.own() || order() !== 'new';
  // 只知道年或月、不能確定在不在所選時間段裡的條目：另外排在最後，不算進總則數和各選項的數字。
  const unsure = (i) => !!tr?.own() && tr.unsure(i.day);

  const draw = () => {
    const n = new Map(), groups = [], byStars = order() === 'stars';
    // 依星數排時不分日期，只有一組；不能確定的條目自成一段。
    const day = (i) => (unsure(i) ? '?' : '') + (byStars ? 'stars' : i.day);
    const split = hits.findIndex(unsure);
    hits.forEach((i) => n.set(day(i), (n.get(day(i)) ?? 0) + 1));
    hits.slice(0, limit).forEach((i, at) => {
      if (at === split) groups.push(Object.assign(document.createElement('p'), { className: 'feed-unsure', textContent: `以下 ${hits.length - split} 則只知道年份或月份，不確定是否在所選的時間段。` }));
      let g = groups.at(-1);
      if (g?.dataset.day !== day(i)) {
        g = Object.assign(document.createElement('section'), { className: 'day-group' });
        g.dataset.day = day(i);
        const h = Object.assign(document.createElement(heading), { className: 'day', textContent: byStars ? '依星數排列' : i.label });
        h.append(Object.assign(document.createElement('small'), { textContent: `${n.get(day(i))} 則` }));
        g.append(h, document.createElement('ol'));
        groups.push(g);
      }
      g.lastChild.append(node(i));
    });
    feed.replaceChildren(...groups);
    feed.classList.toggle('bystars', byStars);
    if (more) { more.hidden = (filtered() || whole) && hits.length <= limit; more.textContent = `載入更多（還有 ${(hits.length - limit).toLocaleString('en-US')} 則）`; }
    fold();
  };

  const paint = () => {
    rail.querySelectorAll('button[data-k]').forEach((b) => {
      const k = b.dataset.k, v = b.dataset.v === 'all' ? undefined : b.dataset.v, on = S[k] === v;
      const c = base.filter((i) => ok(i, { ...S, [k]: v }));
      b.setAttribute('aria-pressed', String(on));
      const n = b.querySelector('.n'); if (n) n.textContent = String(c.filter((i) => !unsure(i)).length);
      b.disabled = !on && (c.length === 0 || (k === 'region' && !!S.line && S.line !== 'gov'));
      if (on && k === 'tag') { const d = b.closest('details'); if (d) d.open = true; }
    });
    const sure = hits.filter((i) => !unsure(i)), rest = hits.length - sure.length;
    active.replaceChildren(...[`共 ${sure.length.toLocaleString('en-US')} 則`, rest && `另有 ${rest.toLocaleString('en-US')} 則日期不完整`, S.line && (names[S.line] ?? S.line), S.tag && `# ${S.tag}`, S.region, S.dt, S.q && `「${S.q}」`, tr?.own() && tr.label(), tr?.sortLabel()].filter(Boolean).map((t, n) => Object.assign(document.createElement('span'), { textContent: t, className: n ? 'af' : '' })));
    if (filtered()) {
      const c = Object.assign(document.createElement('button'), { type: 'button', textContent: '清除篩選' });
      c.addEventListener('click', () => { if (find) find.value = ''; tr?.reset(); go({}); });
      active.append(c);
    }
    empty.hidden = hits.length > 0;
    tr?.note(hits.map((i) => i.day), sure.filter((i) => i.cap).length, '', true);
  };

  /** 換成新的篩選組合。需要完整清單時先下載；下載途中又換了組合，只做最後一次。 */
  const go = async (next) => {
    S = next; limit = PAGE;
    if (S.line && S.line !== 'gov') delete S.region;
    const p = new URLSearchParams([...KEYS, 'q'].filter((k) => S[k]).map((k) => [k, S[k]])), mine = ++turn;
    tr?.params(p);
    const q = p.toString();
    history.replaceState(null, '', location.pathname + (q ? '?' + q : '') + location.hash);
    const wide = needFull();
    if (wide ? !full : !whole) {
      active.replaceChildren(Object.assign(document.createElement('span'), { textContent: '載入全部條目…' }));
      // 載入失敗時清掉舊清單，不讓它看起來像是篩選結果。
      try { await (wide ? loadFull() : load()); } catch {
        if (mine !== turn) return;
        feed.replaceChildren(); if (more) more.hidden = true;
        rail.querySelectorAll('button[data-k] .n').forEach((n) => { n.textContent = ''; });
        const retry = Object.assign(document.createElement('button'), { type: 'button', textContent: '再試一次' });
        retry.addEventListener('click', () => go(S));
        active.replaceChildren(Object.assign(document.createElement('span'), { textContent: '載入失敗，請檢查網路後再試一次。' }), retry);
        return false;
      }
      if (mine !== turn) return;
    }
    base = wide ? full : recent;
    const found = sortItems(base.filter((i) => ok(i, S)), order(), (i) => i.day);
    hits = [...found.filter((i) => !unsure(i)), ...found.filter(unsure)];
    draw(); paint();
    feed.classList.remove('fading'); void feed.offsetWidth; feed.classList.add('fading');
  };

  const grow = async () => {
    if (!filtered() && !whole) { more.textContent = '載入中…'; try { await load(); } catch { more.textContent = '載入失敗，按這裡再試一次'; return; } if (!filtered()) hits = base = recent; }
    limit += PAGE;
    draw();
  };

  // 摘要在清單裡只顯示兩行；真的被截斷的摘要加一個「展開摘要」按鈕（2026-12-22 站主同意）。
  const fold = () => {
    const cut = [...feed.querySelectorAll('.item .sum:not([data-checked])')].map((p) => { p.dataset.checked = ''; return [p, p.scrollHeight > p.clientHeight + 1]; });
    cut.filter(([, long]) => long).forEach(([p]) => {
      const b = Object.assign(document.createElement('button'), { type: 'button', className: 'sum-more', textContent: '展開摘要' });
      b.setAttribute('aria-expanded', 'false');
      b.addEventListener('click', () => { const open = p.classList.toggle('open'); b.textContent = open ? '收合摘要' : '展開摘要'; b.setAttribute('aria-expanded', String(open)); });
      p.after(b);
    });
  };

  // 連到某一則（/#條目編號）。redrawn：清單剛依網址條件重畫過，已經畫出來的也要再捲一次。
  const idOf = (i) => i.el?.id ?? /\sid="([^"]*)"/.exec(i.html)?.[1];
  const jump = async (redrawn = false) => {
    const id = decodeURIComponent(location.hash.slice(1));
    if (!id) return;
    if ($(id)) { if (redrawn) $(id).scrollIntoView(); return; }
    // 沒有任何條件時，先把這一頁的清單補齊；有條件時在篩選結果裡找。
    if (!filtered()) {
      try { if (!whole) await load(); } catch { return; }
      hits = base = recent;
    }
    let n = hits.findIndex((i) => idOf(i) === id);
    // 首頁清單只有最近 30 天：更早的條目改看全部時間。
    if (n < 0 && !filtered() && tr && feed.dataset.all) {
      try { await loadFull(); } catch { return; }
      if (!full.some((i) => idOf(i) === id)) return;
      tr.set({ from: tr.allFrom });
      await go(S);
      n = hits.findIndex((i) => idOf(i) === id);
    }
    if (n < 0) return;
    limit = Math.max(limit, Math.ceil((n + 1) / PAGE) * PAGE);
    draw(); $(id)?.scrollIntoView();
  };

  rail.addEventListener('click', (ev) => {
    const b = ev.target.closest('button[data-k]');
    if (!b || b.disabled) return;
    const { k, v } = b.dataset;
    go({ ...S, [k]: v === 'all' || S[k] === v ? undefined : v });
  });
  let wait;
  find?.addEventListener('input', () => { clearTimeout(wait); wait = setTimeout(() => go({ ...S, q: find.value.trim() || undefined }), 200); });
  $('filterToggle')?.addEventListener('click', (ev) => ev.currentTarget.setAttribute('aria-expanded', String(rail.classList.toggle('open'))));
  if (more) {
    more.addEventListener('click', grow);
    let busy = false;
    new IntersectionObserver(async ([e]) => { if (e.isIntersecting && !busy && !more.hidden) { busy = true; await grow(); busy = false; } }, { rootMargin: '600px' }).observe(more);
  }
  addEventListener('hashchange', () => jump());

  const first = Object.fromEntries([...new URLSearchParams(location.search)].filter(([k, v]) => [...KEYS, 'q'].includes(k) && v && v !== 'all'));
  if (find && first.q) find.value = first.q;
  if (Object.keys(first).length || tr?.own() || order() !== 'new') go(first).then((done) => { if (done !== false) jump(true); }); else { fold(); jump(); }
}
