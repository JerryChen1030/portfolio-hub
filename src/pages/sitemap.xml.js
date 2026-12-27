// 網站地圖：主選單各頁、APEC 分頁與 21 個經濟體專頁。
// 刻意只列這些：公約全文與議題頁由上列各頁連得到，不另外列。
import { siteConfig } from '../site.config';
import { SLUGS, pageOf } from '../lib/apec-slugs.js';

export function GET({ site }) {
  const paths = [...siteConfig.nav.map((n) => n.href), '/apec/projects/', '/apec/economies/', '/apec/bilateral/', '/apec/insights/', ...Object.keys(SLUGS).map(pageOf)];
  const body = paths.map((p) => `<url><loc>${new URL(p, site).href}</loc></url>`).join('');
  return new Response(`<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">${body}</urlset>`, { headers: { 'Content-Type': 'application/xml' } });
}
