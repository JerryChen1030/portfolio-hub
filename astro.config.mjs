import { createHash } from 'node:crypto';
import { readdir, readFile, writeFile } from 'node:fs/promises';
import { defineConfig } from 'astro/config';
import { unified } from '@astrojs/markdown-remark';

// 建置後寫出 Cloudflare 讀的 dist/_headers：安全標頭與快取（W-0464）。
// 網頁內嵌的兩小段佈景主題程式用內容雜湊放行，其他內嵌程式一律不能執行。
// application/ld+json 與 application/json 是資料、不會執行，不列雜湊（列了每頁多一筆，標頭會超過長度上限）。
const headers = {
  name: 'headers',
  hooks: {
    'astro:build:done': async ({ dir }) => {
      const inline = new Set();
      for (const f of await readdir(dir, { recursive: true })) {
        if (!f.endsWith('.html')) continue;
        for (const [, code] of (await readFile(new URL(f.replaceAll('\\', '/'), dir), 'utf8')).matchAll(/<script(?![^>]*(?:\ssrc=|application\/(?:ld\+)?json))[^>]*>([\s\S]*?)<\/script>/g)) inline.add(`'sha256-${createHash('sha256').update(code).digest('base64')}'`);
      }
      const csp = `default-src 'self'; script-src 'self' ${[...inline].sort().join(' ')}; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'`;
      const year = 'Cache-Control: public, max-age=31536000, immutable';
      await writeFile(new URL('_headers', dir), `/*
  Content-Security-Policy: ${csp}
  Strict-Transport-Security: max-age=31536000
  X-Content-Type-Options: nosniff
  Referrer-Policy: strict-origin-when-cross-origin

/_astro/*
  ${year}

/data/*
  ${year}
`);
    },
  },
};

export default defineConfig({
  site: 'https://portfolio-hub.boy851030.workers.dev',
  output: 'static',
  integrations: [headers],
  // 程式一律輸出成帶雜湊檔名的檔案，不內嵌，內容安全政策才不用逐段放行。
  vite: { build: { assetsInlineLimit: 0 } },
  // astro 7 的預設 Sätteri 處理器把 ILO 原文的 `--` 渲成 en dash；
  // 改用 unified（remark）處理器，維持 astro 5 的 smartypants 輸出（擁有者 2026-12-18 裁決）。
  markdown: { processor: unified() },
});
