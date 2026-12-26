import rss from '@astrojs/rss';
import { ENTRIES, entryHref } from '../lib/entries';
import { siteConfig } from '../site.config';
import { LINE_NAME } from '../data/taxonomy';

export async function GET(context) {
  const items = ENTRIES.slice(0, 200).map((e) => {
    const href = entryHref(e);
    const parts = [e.summary, e.why ? `為什麼重要：${e.why}` : '', e.judge ? `評：${e.judge}` : ''].filter(Boolean);
    const d = e.date.length === 10 ? e.date : e.date.length === 7 ? `${e.date}-01` : `${e.date}-01-01`;
    return {
      title: e.title,
      description: parts.join('\n') || e.source,
      pubDate: new Date(`${d}T00:00:00+08:00`),
      link: href.startsWith('https:') ? href : new URL(href, context.site).href,
      categories: [LINE_NAME[e.line], ...e.tags],
    };
  });

  return rss({
    title: siteConfig.title,
    description: siteConfig.description,
    site: context.site,
    items,
    customData: '<language>zh-TW</language>',
  });
}
