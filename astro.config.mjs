import { defineConfig } from 'astro/config';
import { unified } from '@astrojs/markdown-remark';

export default defineConfig({
  site: 'https://portfolio-hub.boy851030.workers.dev',
  output: 'static',
  // astro 7 的預設 Sätteri 處理器把 ILO 原文的 `--` 渲成 en dash；
  // 改用 unified（remark）處理器，維持 astro 5 的 smartypants 輸出（擁有者 2026-12-18 裁決）。
  markdown: { processor: unified() },
});
