import { defineCollection } from 'astro:content';
import { glob } from 'astro/loaders';
import { z } from 'astro/zod';

// 站主的長篇筆記（/notes/[slug]）。列表上的摘要、主題線與標籤寫在 src/data/entries.json 的對應條目（note_slug）。
const note = defineCollection({
  loader: glob({ pattern: '**/*.md', base: './src/content/note' }),
  schema: z.object({
    title: z.string(),
    date: z.coerce.date(),
    dateKind: z.enum(['published', 'captured']).default('published'),
    description: z.string(),
    sample: z.boolean().default(false),
  }),
});

// 作品，顯示在「關於」頁。
const project = defineCollection({
  loader: glob({ pattern: '**/*.md', base: './src/content/project' }),
  schema: z.object({
    title: z.string(),
    date: z.coerce.date(),
    description: z.string(),
    url: z.string().url().optional(),
    repoUrl: z.string().url().optional(),
    featured: z.boolean().default(false),
    private: z.boolean().default(false),
  }),
});

// ILO 文書全文（/standards/[code]）。由 tools/ilo_clean.py 從 NORMLEX 抓回的 Markdown 清理後產生，
// 條文逐字保留（英文原文），不放譯文。
const ilo = defineCollection({
  loader: glob({ pattern: '**/*.md', base: './src/content/ilo' }),
  schema: z.object({
    code: z.string(),
    type: z.string(),
    category: z.string(),
    year: z.string(),
    title: z.string(),
    subject: z.string(),
    subcategory: z.string().default(''),
    status: z.string(),
    adoption: z.string().optional(),
    entry_into_force: z.string().optional(),
    key_notes: z.array(z.string()).optional(),
    source: z.string(),
    source_url: z.string().url(),
    fetched_at: z.string(),
  }),
});

export const collections = { note, project, ilo };
