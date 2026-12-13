import { defineCollection, z } from 'astro:content';

// 站主的長篇筆記（/notes/[slug]）。列表上的摘要、主題線與標籤寫在 src/data/entries.json 的對應條目（note_slug）。
const note = defineCollection({
  type: 'content',
  schema: z.object({
    title: z.string(),
    date: z.coerce.date(),
    description: z.string(),
    sample: z.boolean().default(false),
  }),
});

// 作品，顯示在「關於」頁。
const project = defineCollection({
  type: 'content',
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

export const collections = { note, project };
