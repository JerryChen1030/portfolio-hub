// 經濟體專頁：頁首的「會談／協議／法規」數字，點了同時把下面的類型篩選切過去。沒有 JavaScript 時只捲到該區。
document.querySelectorAll('a[data-pick]').forEach((a) => a.addEventListener('click', () => {
  const r = document.getElementById(`kind-${a.dataset.pick}`);
  if (r) r.checked = true;
}));
