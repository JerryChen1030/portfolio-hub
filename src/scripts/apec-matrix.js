// 經濟體往來圖（/apec/bilateral/ 的 #web）：對照矩陣加清單。建置時已印出完整的矩陣與分級清單，這裡加上篩選、點選與鍵盤操作。
// 數字與分級一律由 src/lib/apec-matrix.js 算，和靜態畫面同一支。文字一律用 textContent，連結只接受 https。
import { BINS, FLOOR, SHORT, glyphName, matrix, pct, ym } from '../lib/apec-matrix.js';
import { counted } from '../lib/apec-ties.js';
import { tieTitle } from '../lib/apec-findings.js';

const STATE = ['未獲原則核定', '已獲原則核定', '執行中', '已完成', '已撤案', '核定後撤銷', '狀態未載明'];
const $ = (i) => document.getElementById(i);
const el = (t, c, x) => { const n = document.createElement(t); if (c) n.className = c; if (x != null) n.textContent = x; return n; };
const add = (p, ...k) => (p.append(...k.filter((x) => x != null && x !== '')), p);
const link = (t, u) => { const a = el('a', '', t); if (u.startsWith('https://')) a.href = u; return a; };
const button = (c, fn, ...k) => { const b = add(el('button', c), ...k); b.type = 'button'; b.onclick = fn; return b; };
const day = (d) => d.replaceAll('-', '/');
const joined = (q) => q.filter(Boolean).join('・');

export function tieMatrix({ zh, en, docs }) {
  const { date, cosign: K } = JSON.parse($('web-data').textContent), M = matrix({ zh, en, docs, cosign: K, date }), { N } = M;
  const S = { kind: '', from: 0, eco: -1, pair: null, metric: 'a' }; // metric：a 雙邊往來、b 提案聯署、c 有聯署但沒有雙邊文件
  const tie = (i, j) => M.tie(i, j, S);

  /* 方塊：一塊是一筆 */
  const glyph = (d) => { const g = el('span', `g ${d.g}`, SHORT[d.kind]); g.setAttribute('role', 'img'); g.setAttribute('aria-label', glyphName(d)); if (d.tri) g.append(el('small', '', '三方')); return g; };
  const inBin = (q, [, a, z]) => q.filter((d) => +d.d.slice(0, 4) >= a && +d.d.slice(0, 4) <= z).reverse();
  const bins = (q) => add(el('span', 'tl'), ...BINS.map((b) => add(el('span'), ...inBin(q, b).map(glyph))));
  const binHead = () => { const h = add(el('span', 'tl hd'), ...BINS.map(([t]) => el('span', '', t))); h.setAttribute('aria-hidden', 'true'); return h; };

  /* 提案聯署的寫法：比例、平常、兩個方向 */
  const ways = (b) => `${[[b.x, b.y, b.ab], [b.y, b.x, b.ba]].map(([p, s, n]) => (K.of[p] ? `${zh[p]}提 ${K.of[p]} 案，${zh[s]}${n ? `聯署 ${n} 案` : '沒有聯署'}` : `${zh[p]}沒有提案可算`)).join('；')}。`;
  const bar = (b) => {
    if (b.t === 9) return el('span', 'ln', M.shareText(b));
    const i = el('i'), u = el('u'), e = el('em');
    u.style.width = `${(b.n / b.m) * 100}%`; e.style.left = `${b.usual * 100}%`; i.append(u, e);
    return add(el('span', 'pb'), i, el('span', '', M.shareText(b)));
  };
  const status = (i, j) => { const n = M.has(i, j), a = M.tie(i, j); return n ? `雙邊文件 ${n} 筆` : a.idle ? `雙邊文件${a.idle}` : '雙邊文件未收錄'; };
  const shareRow = (i, j, name) => { const b = M.share(i, j); return button('row', () => open(i, j), add(el('span', 't'), el('b', '', name), el('span', '', status(i, j))), bar(b), add(el('span', 'ln'), b.one ? el('span', 'one', '單向') : '', ways(b))); };
  const tickNote = () => add(el('p', 'sub'), '橘色是這一組的比例，', el('span', 'mark'), ' 直線是兩方平常約幾成。有些經濟體本來就常聯署，比例高不等於特別親近。');

  /* 一組的內容：四行事實，再逐筆列文件 */
  function pairView(a, b) {
    const [i, j] = a < b ? [a, b] : [b, a], every = M.docsOf(i, j), { q, c, themes } = tie(i, j), s = M.share(i, j), out = [el('h3', '', `${zh[i]}與${zh[j]}`)], f = el('dl', 'facts');
    const fact = (t, x, ...more) => f.append(add(el('div'), el('dt', '', t), add(el('dd', '', x), ...more.filter(Boolean).map((m) => el('small', '', m)))));
    const num = (k) => c.filter((d) => d.kind === k).length, idle = [['x', '已失效'], ['t', '洽商中'], ['n', '只有公告']].map(([g, t]) => [t, q.filter((d) => d.g === g).length]).filter((x) => x[1]);
    fact('雙邊往來', c.length ? `${c.length} 筆（會談 ${num('會談')}、協議 ${num('協議')}、備忘錄 ${num('備忘錄')}）` : every.length ? '目前沒有可計數的往來。' : '本站未收錄，不代表沒有往來。',
      idle.length && `${idle.map(([t, n]) => `${t} ${n} 筆`).join('、')}，不計數。`, every.length > q.length && `另有 ${every.length - q.length} 筆不在目前的篩選內。`);
    if (c.length) {
      fact('涵蓋主題', themes.length ? `${themes.length} 個：${themes.join('、')}` : '沒有標主題');
      const memo = {}; c.forEach((d) => { if (d.kind === '備忘錄') memo[d.st] = (memo[d.st] || 0) + 1; });
      const text = M.recent(c), n = c[0];
      fact('最近一次與現況', text.startsWith('最近一次 ') ? `${ym(n.d)} ${n.kind === '備忘錄' ? n.dl : n.kind}` : text, Object.keys(memo).length && `備忘錄${Object.entries(memo).map(([t, k]) => `${t} ${k} 筆`).join('，')}`);
    }
    const habit = (p) => `${zh[p]}平常聯署他方 ${pct(...K.usual[p])}（${K.usual[p][0]}／${K.usual[p][1]} 案）`;
    fact('APEC 提案聯署', ways(s), s.t === 8 ? `${K.from} 年起，兩方在 HRDWG 都沒有提案可算。` : !s.n ? `${K.from} 年起，HRDWG 提案對方都沒有聯署。` : s.t === 9 ? `兩方合計 ${s.m} 案，不到 ${FLOOR} 案，不算比例。` : `合計 ${s.m} 案，對方聯署 ${s.n} 案，占 ${pct(s.n, s.m)}；照兩方平常的習慣，約 ${pct(s.usual, 1)}。`,
      s.t !== 8 && `對照：${habit(i)}；${habit(j)}。`, s.all > s.n && `${K.from} 年起，APEC 其他論壇與人力有關的案件，另有 ${s.all - s.n} 案由對方聯署。`);
    out.push(f);
    if (q.length) out.push(el('p', 'sub', '年代：一塊是一筆，放在最近一次的年代。'), add(el('div'), binHead(), bins(q)), add(el('ul', 'docs'), ...q.map((d) => {
      const memo = d.kind === '備忘錄', w = el('div'), last = d.ev.at(-1);
      add(w, add(el('p'), link(d.t, last[2])), el('p', 'sub', joined([day(d.d), d.kind + (d.tri ? '（三方）' : ''), d.st, memo && (d.mu ? '雙向' : `${zh[d.a[0]]}派遣，${zh[d.a[1]]}接收`), `來源：${last[3]}`])));
      const line = (t, k) => { const p = el('p', 'sub', t); k.forEach(([x, u], n) => add(p, n ? '、' : '', link(x, u))); w.append(p); };
      if (d.ev.length > 1) line(`同一項備忘錄，收錄 ${d.ev.length} 次紀錄：`, d.ev.map((e) => [`${ym(e[0])} ${e[1]}`, e[2]]));
      if (d.lk.length) line('另附：', d.lk);
      d.ex.forEach((x) => line('同一件事的另一則公告：', [[`${x[1]}（${day(x[0])}，${x[3]}）`, x[2]]]));
      return add(el('li'), glyph(d), w);
    })));
    const cs = K.c.filter((r) => (r[3].includes(i) && r[4].includes(j)) || (r[3].includes(j) && r[4].includes(i)));
    if (cs.length) out.push(add(el('details'), el('summary', '', `看對方聯署的 ${cs.length} 案`), add(el('ul', 'docs'), ...cs.map((r) => {
      const [p, k] = r[3].includes(i) && r[4].includes(j) ? [i, j] : [j, i];
      return add(el('li'), el('span', 'sub', r[0]), add(el('div'), add(el('p'), link(r[1], `https://pdb.apec.org/Lists/${r[2][0] === 'p' ? 'Proposals' : 'Concept%20Notes'}/DispForm.aspx?ID=${Number(r[2].slice(1))}`)), el('p', 'sub', `${zh[p]}提案，${zh[k]}聯署・${STATE[r[5]]}`)));
    }))));
    out.push(button('ac-btn', () => { S.pair = null; draw(true); }, S.eco >= 0 ? `回到${zh[S.eco]}` : '回到全部'));
    return out;
  }

  /* 一個經濟體：其他 20 個一列一個 */
  function ecoView(i) {
    const G = S.metric, rate = (b) => (b.t && b.t < 4 ? b.n / b.m : b.n / 1000), all = zh.map((_, j) => j).filter((j) => j !== i).map((j) => ({ j, a: tie(i, j), b: M.share(i, j) }));
    const show = all.filter((x) => (G === 'c' ? x.b.n && !M.has(i, x.j) : x.a.q.length || x.b.n)).sort((x, y) => (G === 'a' ? y.a.n - x.a.n : rate(y.b) - rate(x.b)) || x.j - y.j), rest = G === 'c' ? [] : all.filter((x) => !show.includes(x));
    const out = [el('h3', '', `${zh[i]}和其他 ${N - 1} 個經濟體`), el('p', 'sub', G === 'c' ? `對方有聯署、但本站沒有收錄雙邊文件的，共 ${show.length} 個。依聯署比例排。` : `${all.some((x) => x.a.n) ? '' : '目前沒有雙邊往來可列，可以看提案聯署。'}依${G === 'a' ? '雙邊往來筆數' : '提案聯署比例'}排；相同時照固定順序。`)];
    if (G !== 'a') out.push(tickNote(), ...show.map((x) => shareRow(i, x.j, zh[x.j])));
    else {
      if (show.some((x) => x.a.q.length)) out.push(binHead());
      out.push(...show.map(({ j, a, b }) => button('row', () => open(i, j),
        add(el('span', 't'), el('b', '', zh[j]), el('span', '', a.n ? `${a.n} 筆${a.themes.length ? `・${a.themes.length} 個主題` : ''}` : a.idle ? `${a.idle}，不計數` : M.missing(i, j))),
        a.q.length ? bins(a.q) : '', el('span', 'ln', joined([M.recent(a.c), `提案聯署：${M.shareText(b)}`])))));
    }
    if (rest.length) {
      const other = rest.filter((x) => x.b.all).length, gone = rest.some((x) => M.docsOf(i, x.j).length);
      out.push(add(el('details'), el('summary', '', `另有 ${rest.length} 個，HRDWG 提案沒有聯署，${gone ? '目前的篩選內也' : '也'}沒有雙邊文件`),
        other ? el('p', 'sub', `其中 ${other} 個，${K.from} 年起在 APEC 其他論壇與人力有關的案件有聯署，件數寫在右邊。`) : '',
        ...rest.map(({ j, b }) => button('row flat', () => open(i, j), el('b', '', zh[j]), el('span', 'ln', joined([M.docsOf(i, j).length && `雙邊文件 ${M.docsOf(i, j).length} 筆不在篩選內`, b.all && `其他論壇聯署 ${b.all} 案`]) || '都沒有')))));
    }
    out.push(button('ac-btn', () => { S.eco = -1; draw(true); }, '看全部'));
    return out;
  }

  /* 全部：依級距分段，同一級照固定順序 */
  function allView() {
    const part = ([t, q], row, fold) => (fold ? add(el('details'), el('summary', '', `${t}：${q.length} 組`), ...q.map(row)) : add(el('div'), el('h4', '', `${t}：${q.length} 組`), ...q.map(row)));
    if (S.metric === 'a') {
      const row = ([i, j]) => { const a = tie(i, j); return button('row', () => open(i, j), add(el('span', 't'), el('b', '', M.name(i, j)), add(el('span', 'gs'), ...a.q.map(glyph))), a.n ? el('span', 'ln', joined([`${a.n} 筆`, a.themes.length ? `涵蓋 ${a.themes.length} 個主題` : '沒有標主題', M.recent(a.c)])) : ''); };
      const q = M.tieTiers(S);
      return [el('h3', '', '依筆數分段'), ...(q.length ? q.map((x) => part(x, row, x[0] === '1 筆')) : [el('p', 'sub', '這個條件下沒有收錄，不代表沒有往來。')])];
    }
    const gap = S.metric === 'c';
    return [el('h3', '', gap ? '有聯署、沒有收錄雙邊文件' : '依聯署比例分段'), tickNote(), ...M.shareTiers(gap).map((x, k) => part(x, ([i, j]) => shareRow(i, j, M.name(i, j)), k > 0))];
  }

  const side = $('web-side'), mx = $('web-mx'), CELL = new Map([...mx.querySelectorAll('[data-r]')].map((n) => [`${n.dataset.r},${n.dataset.c}`, n]));
  const seg = (box, items, now, fn) => box.replaceChildren(...items.map(([t, v, more]) => {
    const b = button('', () => { fn(v); box.querySelector('[aria-pressed="true"]')?.focus({ preventScroll: true }); }, t, more ? el('span', 'wide', more) : '');
    b.setAttribute('aria-pressed', v === now); return b;
  }));
  const open = (i, j) => { S.pair = [i, j]; draw(true); };

  function panel(move) {
    const m = el('div', 'ac-seg'); m.setAttribute('role', 'group'); m.setAttribute('aria-label', '看哪一種往來');
    seg(m, [['雙邊往來', 'a'], ['提案聯署', 'b'], ['有聯署沒文件', 'c']], S.metric, (v) => { S.metric = v; cells(); panel(); side.querySelector('[aria-pressed="true"]').focus({ preventScroll: true }); });
    // 「回到對照表」只在單欄版面顯示（手機沒有矩陣，不顯示），清單頭尾各一顆
    const up = () => button('ac-btn to-mx', () => { mx.parentElement.scrollIntoView({ block: 'start' }); tab.focus({ preventScroll: true }); }, '回到對照表');
    side.replaceChildren(up(), ...(S.pair ? pairView(...S.pair) : [m, ...(S.eco >= 0 ? ecoView(S.eco) : allView())]), up());
    side.scrollTop = 0;
    if (!move) return;
    const h = side.querySelector('h3'), r = side.getBoundingClientRect();
    $('web-live').textContent = h.textContent;
    if (move === true) { h.tabIndex = -1; h.focus({ preventScroll: true }); }
    // 點格子、名稱或下拉選單（'stay'）：清單完全不在視窗裡才捲，免得把對照表捲走。點清單裡的列：標題看不到就捲
    const off = move === 'stay' ? r.bottom <= 0 || r.top >= innerHeight : r.top < 0 || r.top > innerHeight - 160;
    if (off) side.scrollIntoView({ block: 'start' });
  }

  function cells() {
    const gap = S.metric === 'c';
    for (const [i, j] of M.pairs) {
      const lo = CELL.get(`${j},${i}`), up = CELL.get(`${i},${j}`), x = M.cellLow(i, j, S);
      const on = (S.eco < 0 || i === S.eco || j === S.eco) && (!gap || (M.share(i, j).n > 0 && !M.has(i, j))), sel = !!S.pair && S.pair.includes(i) && S.pair.includes(j);
      lo.className = x.cls; lo.textContent = x.text; lo.setAttribute('aria-label', `${zh[i]}與${zh[j]}：${x.say}`);
      for (const n of [lo, up]) { n.classList.toggle('in', on); n.classList.toggle('sel', sel); }
    }
    mx.classList.toggle('dim', S.eco >= 0 || (gap && !S.pair));
    mx.querySelectorAll('th').forEach((h) => h.classList.toggle('on', +h.dataset.h === S.eco || !!S.pair?.includes(+h.dataset.h)));
  }

  function draw(move) {
    seg($('web-year'), [['全部年份', 0], ['近十年', M.year - 9, '有新往來'], ['近五年', M.year - 4, '有新往來']], S.from, (v) => { S.from = v; draw(); });
    seg($('web-kind'), [['全部類型', ''], ...Object.keys(SHORT).map((k) => [k, k])], S.kind, (v) => { S.kind = v; draw(); });
    $('web-eco').value = S.eco;
    $('web-n').textContent = M.totalText(S);
    $('web-h').textContent = tieTitle(M, S); // 篩選之後結論不一定成立，退回中性標題
    $('web-fnote').hidden = !S.from && !S.kind;
    $('web-fnote').textContent = `${S.from ? '只算這段期間有簽署、續簽或會談的；更早簽、仍有效的暫時不顯示。' : ''}篩選只影響雙邊往來；提案聯署固定看 ${K.from} 年起。`;
    cells(); panel(move);
  }

  /* 矩陣：滑過框出對角的同一組，點選，方向鍵移動 */
  const tip = el('div', 'ac-tip lines'); tip.hidden = true; document.body.append(tip);
  let hot = [];
  const say = (i, j) => { const a = tie(i, j), b = M.share(i, j); return `${M.name(i, j)}\n雙邊往來：${a.n ? `${a.n} 筆，最近一次 ${ym(a.last)}` : a.idle || M.missing(i, j).replace('雙邊文件', '')}\n提案聯署：${M.shareText(b)}${b.one ? '（單向）' : ''}`; };
  function hover(n, x, y) {
    hot.forEach((c) => c.classList.remove('hot')); hot = []; tip.hidden = true;
    if (!n) return;
    const r = +n.dataset.r, c = +n.dataset.c;
    if (r >= 0 && c >= 0) { hot = [n, CELL.get(`${c},${r}`), CELL.get(`${r},-1`), CELL.get(`-1,${c}`)]; hot.forEach((k) => k.classList.add('hot')); tip.textContent = say(r, c); } else tip.textContent = `看${zh[n.dataset.h]}和其他 ${N - 1} 個`;
    tip.hidden = false;
    tip.style.left = `${Math.max(8, Math.min(x + 16, innerWidth - tip.offsetWidth - 8))}px`;
    tip.style.top = `${y - tip.offsetHeight - 14 > 8 ? y - tip.offsetHeight - 14 : y + 24}px`;
  }
  const cell = (e) => e.target.closest?.('[data-r]');
  let tab = CELL.get('1,0');
  const rove = (n) => { tab.tabIndex = -1; tab = n; n.tabIndex = 0; };
  const act = (n) => {
    if (n.dataset.h != null) { S.eco = S.eco === +n.dataset.h ? -1 : +n.dataset.h; S.pair = null; } else { S.pair = [+n.dataset.r, +n.dataset.c]; if (S.eco >= 0 && !S.pair.includes(S.eco)) S.eco = -1; }
    rove(n); draw('stay');
  };
  mx.addEventListener('pointermove', (e) => { if (e.pointerType === 'mouse') hover(cell(e), e.clientX, e.clientY); });
  mx.addEventListener('pointerleave', () => hover(null));
  mx.addEventListener('focusin', (e) => { const n = cell(e); if (n?.matches(':focus-visible')) { const b = n.getBoundingClientRect(); hover(n, b.right, b.top); } });
  mx.addEventListener('focusout', () => hover(null));
  mx.addEventListener('click', (e) => { const n = cell(e); if (n) act(n); });
  mx.addEventListener('keydown', (e) => {
    const n = cell(e), v = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] }[e.key];
    if (!n) return;
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); act(n); return; }
    if (e.key === 'Escape') hover(null);
    if (!v) return;
    e.preventDefault();
    let r = +n.dataset.r, c = +n.dataset.c;
    do { r += v[0]; c += v[1]; } while (r === c && r >= 0 && r < N);
    const to = CELL.get(`${r},${c}`);
    if (to) { rove(to); to.focus(); }
  });
  addEventListener('scroll', () => hover(null), { passive: true });

  $('web-eco').append(...[['全部', -1], ...zh.map((t, i) => [t, i])].map(([t, v]) => { const o = el('option', '', t); o.value = v; return o; }));
  $('web-eco').onchange = (e) => { S.eco = +e.target.value; S.pair = null; draw('stay'); };
  tab.tabIndex = 0;
  $('web-ctl').hidden = false;
  mx.setAttribute('role', 'grid');
  draw();
}
