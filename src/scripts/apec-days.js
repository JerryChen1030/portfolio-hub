// /apec/ 日程：離下一場會議還有幾天，用台北時區的今天算；沒有日期的列不算，過去的會自動換下一場。
const today = Date.parse(new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Taipei' }));
const next = [...document.querySelectorAll('[data-day]')].map((li) => { const [y, m, d] = li.dataset.day.split('/').map(Number); return [Math.round((Date.UTC(y, m - 1, d) - today) / 864e5), li]; }).filter(([n]) => n >= 0).sort((a, b) => a[0] - b[0]);
next.slice(1).forEach(([n, li]) => li.querySelector('span').prepend(`還有 ${n} 天。`));
const box = document.getElementById('cd');
if (next.length) { box.querySelector('strong').textContent = next[0][0]; box.querySelector('span').textContent = `天後，2027 年${next[0][1].querySelector('a').textContent}`.replace('2027', next[0][1].dataset.day.slice(0, 4)); box.hidden = false; }
