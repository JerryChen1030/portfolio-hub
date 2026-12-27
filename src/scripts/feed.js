// 清單的篩選、關鍵字搜尋與分批載入。網頁裡有前 50 則；其餘在捲到底、篩選、搜尋或連到特定條目時才下載一次。
// year 目前只有 OECD 目錄的左欄有按鈕。
const PAGE = 50, KEYS = ['line', 'tag', 'region', 'dt', 'year'];
const $ = (id) => document.getElementById(id);
const rail = $('lrail'), feed = $('feed'), active = $('active'), more = $('more'), find = $('find'), empty = $('emptyMsg');

if (rail && feed && active) {
  const tpl = document.createElement('template');
  const node = (i) => { if (!i.el) { tpl.innerHTML = i.html; i.el = tpl.content.firstElementChild; } return i.el; };
  const words = (i) => (i.text ??= (node(i).textContent ?? '').toLowerCase());
  const all = [...feed.querySelectorAll('.item')].map((el) => ({ line: el.dataset.line, tag: el.dataset.tags.split('|'), region: el.dataset.region, dt: el.dataset.dt, day: el.dataset.day, label: el.closest('.day-group').querySelector('.day').firstChild.textContent, el }));
  const names = Object.fromEntries([...rail.querySelectorAll('.opt[data-k="line"]')].map((b) => [b.dataset.v, b.childNodes[1]?.textContent?.trim()]));
  const heading = feed.querySelector('.day')?.tagName ?? 'h2';
  let S = {}, limit = PAGE, hits = all, turn = 0, loading = null, whole = !feed.dataset.more;

  const load = () => (loading ??= fetch(feed.dataset.more).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); }).then((rows) => {
    all.push(...rows.map(([line, tags, region, dt, day, label, html]) => ({ line, tag: tags.split('|'), region, dt, day, label, html })));
    whole = true;
  }).catch((e) => { loading = null; throw e; }));

  const ok = (i, s) => (!s.line || i.line === s.line) && (!s.tag || i.tag.includes(s.tag)) && (!s.region || i.region === s.region) && (!s.dt || i.dt === s.dt) && (!s.year || i.day.startsWith(s.year)) && (!s.q || s.q.toLowerCase().split(/\s+/).every((w) => words(i).includes(w)));
  const filtered = () => KEYS.some((k) => S[k]) || !!S.q;

  const draw = () => {
    const n = new Map(), groups = [];
    hits.forEach((i) => n.set(i.day, (n.get(i.day) ?? 0) + 1));
    hits.slice(0, limit).forEach((i) => {
      let g = groups.at(-1);
      if (g?.dataset.day !== i.day) {
        g = Object.assign(document.createElement('section'), { className: 'day-group' });
        g.dataset.day = i.day;
        const h = Object.assign(document.createElement(heading), { className: 'day', textContent: i.label });
        h.append(Object.assign(document.createElement('small'), { textContent: `${n.get(i.day)} 則` }));
        g.append(h, document.createElement('ol'));
        groups.push(g);
      }
      g.lastChild.append(node(i));
    });
    feed.replaceChildren(...groups);
    if (more) { more.hidden = whole && hits.length <= limit; more.textContent = `載入更多（還有 ${(hits.length - limit).toLocaleString('en-US')} 則）`; }
    fold();
  };

  const paint = () => {
    rail.querySelectorAll('button[data-k]').forEach((b) => {
      const k = b.dataset.k, v = b.dataset.v === 'all' ? undefined : b.dataset.v, on = S[k] === v;
      const c = all.filter((i) => ok(i, { ...S, [k]: v })).length;
      b.setAttribute('aria-pressed', String(on));
      const n = b.querySelector('.n'); if (n) n.textContent = String(c);
      b.disabled = !on && (c === 0 || (k === 'region' && !!S.line && S.line !== 'gov'));
      if (on && k === 'tag') { const d = b.closest('details'); if (d) d.open = true; }
    });
    active.replaceChildren(...[`共 ${hits.length.toLocaleString('en-US')} 則`, S.line && (names[S.line] ?? S.line), S.tag && `# ${S.tag}`, S.region, S.dt, S.year && `${S.year} 年`, S.q && `「${S.q}」`].filter(Boolean).map((t, n) => Object.assign(document.createElement('span'), { textContent: t, className: n ? 'af' : '' })));
    if (filtered()) {
      const c = Object.assign(document.createElement('button'), { type: 'button', textContent: '清除篩選' });
      c.addEventListener('click', () => { if (find) find.value = ''; go({}); });
      active.append(c);
    }
    empty.hidden = hits.length > 0;
  };

  /** 換成新的篩選組合。需要完整清單時先下載；下載途中又換了組合，只做最後一次。 */
  const go = async (next) => {
    S = next; limit = PAGE;
    if (S.line && S.line !== 'gov') delete S.region;
    const q = new URLSearchParams([...KEYS, 'q'].filter((k) => S[k]).map((k) => [k, S[k]])).toString(), mine = ++turn;
    history.replaceState(null, '', location.pathname + (q ? '?' + q : '') + location.hash);
    if (!whole) {
      active.replaceChildren(Object.assign(document.createElement('span'), { textContent: '載入全部條目…' }));
      try { await load(); } catch { active.textContent = '載入失敗，請檢查網路後再試一次。'; return; }
      if (mine !== turn) return;
    }
    hits = all.filter((i) => ok(i, S));
    draw(); paint();
    feed.classList.remove('fading'); void feed.offsetWidth; feed.classList.add('fading');
  };

  const grow = async () => {
    if (!whole) { more.textContent = '載入中…'; try { await load(); } catch { more.textContent = '載入失敗，按這裡再試一次'; return; } if (!filtered()) hits = all; }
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

  // 連到某一則（/#條目編號），而它不在前 50 則裡。
  const jump = async () => {
    const id = decodeURIComponent(location.hash.slice(1));
    if (!id || $(id) || filtered()) return;
    try { if (!whole) await load(); } catch { return; }
    hits = all;
    const n = all.findIndex((i) => node(i).id === id);
    if (n < 0) return;
    limit = Math.max(limit, Math.ceil((n + 1) / PAGE) * PAGE);
    draw(); $(id).scrollIntoView();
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
  addEventListener('hashchange', jump);

  const first = Object.fromEntries([...new URLSearchParams(location.search)].filter(([k, v]) => [...KEYS, 'q'].includes(k) && v && v !== 'all'));
  if (find && first.q) find.value = first.q;
  if (Object.keys(first).length) go(first); else { fold(); jump(); }
}
