// 網站地圖：主選單各頁、APEC 分頁、10 個 APEC 議題專頁與 21 個經濟體專頁。
// 刻意只列這些：公約全文與全站的議題頁（/topics/）由上列各頁連得到，不另外列。
import { siteConfig } from '../site.config';
import { SLUGS, pageOf } from '../lib/apec-slugs.js';
import { TOPIC_SLUGS, topicPage } from '../lib/apec-topics.js';

export function GET({ site }) {
  const paths = [...siteConfig.nav.map((n) => n.href), '/apec/projects/', '/apec/economies/', '/apec/bilateral/', '/apec/insights/', '/apec/methodology/', ...TOPIC_SLUGS.map((_, i) => topicPage(i)), ...Object.keys(SLUGS).map(pageOf)];
  const body = paths.map((p) => `<url><loc>${new URL(p, site).href}</loc></url>`).join('');
  return new Response(`<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">${body}</urlset>`, { headers: { 'Content-Type': 'application/xml' } });
}
