import { TUCKED } from './apec-more.js';
// 經濟體專頁：頁首的「會談／協議／法規」數字，點了同時把下面的類型篩選切過去。沒有 JavaScript 時只捲到該區。
document.querySelectorAll('a[data-pick]').forEach((a) => a.addEventListener('click', () => {
  const r = document.getElementById(`kind-${a.dataset.pick}`);
  if (r) r.checked = true;
}));
// 備忘錄先列 10 份：沒有 JavaScript 時由樣式收起；有的話改成頁內搜尋找得到的收法，找到就等於勾了「顯示全部」
const box = document.getElementById('mou'), all = document.getElementById('mst-all'), full = document.getElementById('mou-rest');
if (full) {
  const rest = [...box.querySelectorAll('li.mou')].slice(10);
  const draw = () => rest.forEach((n) => { n.hidden = all.checked && !full.checked ? TUCKED : false; });
  box.dataset.js = '';
  box.addEventListener('change', draw);
  box.addEventListener('beforematch', () => { full.checked = true; draw(); });
  addEventListener('pageshow', draw); // 上一頁回來時，瀏覽器會還原勾選
  draw();
}
