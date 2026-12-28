// /apec/ 的三條長期規則：收起來的清單頁內搜尋找得到、字級不寫死像素、通用的隱藏規則不能蓋掉前者。
// 執行：node --test tools/tests/apec_reading.test.mjs。不用任何套件。
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import test from 'node:test';

const src = new URL('../../src/', import.meta.url), read = (f) => readFileSync(new URL(f, src), 'utf8');
const list = (dir) => readdirSync(new URL(dir, src), { recursive: true }).map((f) => dir + String(f).replaceAll('\\', '/'));

/** 照瀏覽器給的能力重新載入，回傳收起 5 筆中後 3 筆的結果 */
async function tucked(supported) {
  globalThis.HTMLElement = class {};
  if (supported) HTMLElement.prototype.onbeforematch = null;
  const { tuck } = await import(`../../src/scripts/apec-more.js?${supported}`);
  const items = Array.from({ length: 5 }, () => ({ hidden: false, on: {}, addEventListener(t, f) { this.on[t] = f; } })), button = { remove() { this.gone = true; } };
  tuck(items, 2, button);
  return { items, button, state: () => items.map((n) => n.hidden) };
}

test('收起來的項目：支援的瀏覽器用找得到的隱藏，找到一筆就整份展開、按鈕收掉；不支援的退回一般隱藏，按鈕照常', async () => {
  const a = await tucked(true);
  assert.deepEqual(a.state(), [false, false, 'until-found', 'until-found', 'until-found']);
  a.items[4].on.beforematch();
  assert.deepEqual([a.state().some(Boolean), a.button.gone], [false, true]);
  const b = await tucked(false);
  assert.deepEqual(b.state(), [false, false, true, true, true]);
  b.button.onclick();
  assert.deepEqual([b.state().some(Boolean), b.button.gone], [false, true]);
});

test('通用的隱藏規則不含「找得到的隱藏」，否則頁內搜尋找不到', () => {
  const rules = read('styles/global.css').match(/\[hidden\][^{]*\{[^}]*display:\s*none[^}]*\}/g);
  assert.ok(rules?.length);
  rules.forEach((r) => assert.match(r, /^\[hidden\]:not\(\[hidden="until-found"\]\)/));
});

test('/apec/ 的字級跟著瀏覽器的預設字級走，不寫死像素（圖裡的上下限除外）', () => {
  const files = [...list('pages/apec/'), ...list('styles/').filter((f) => /\/apec/.test(f)), ...list('components/').filter((f) => /\/(Apec|KeyFindings)/.test(f))].filter((f) => /\.(astro|css)$/.test(f));
  assert.ok(files.length > 10);
  const bad = files.flatMap((f) => [...read(f).matchAll(/font-size:\s*([^;}]+)/g)].filter(([, v]) => /\dpx/.test(v.replace(/(clamp|min|max)\(.*\)/, ''))).map(([m]) => `${f} ${m}`));
  assert.deepEqual(bad, []);
});
