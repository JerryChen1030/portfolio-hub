// 從寬起步：只用 ESLint 官方 recommended、typescript-eslint recommended 與 eslint-plugin-astro recommended。
import js from '@eslint/js';
import tseslint from 'typescript-eslint';
import astro from 'eslint-plugin-astro';

export default [
  { ignores: ['dist/', '.astro/', 'node_modules/', 'public/'] },
  js.configs.recommended,
  ...tseslint.configs.recommended,
  ...astro.configs.recommended,
  {
    // Node 腳本（scripts/*.mjs）與 Astro 設定檔
    files: ['scripts/**/*.mjs', 'eslint.config.js'],
    languageOptions: {
      globals: { console: 'readonly', process: 'readonly', URL: 'readonly' },
    },
  },
];
