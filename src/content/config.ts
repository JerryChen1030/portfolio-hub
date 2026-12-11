import { defineCollection, z } from 'astro:content';

const reading = defineCollection({
  type: 'content',
  schema: z.object({
    title: z.string(),
    date: z.coerce.date(),
    author: z.string().optional(),
    sourceUrl: z.string().url().optional(),
    description: z.string().optional(),
    cover: z.string().optional(),
    private: z.boolean().default(false),
  }),
});

const digest = defineCollection({
  type: 'content',
  schema: z.object({
    title: z.string(),
    date: z.coerce.date(),
    person: z.string(),
    sourceUrl: z.string().url(),
    sourceType: z.enum(['article', 'video', 'podcast', 'thread', 'paper', 'book', 'newsletter']),
    description: z.string().optional(),
    readingMinutes: z.number().int().positive().optional(),
    cover: z.string().optional(),
    private: z.boolean().default(false),
  }),
});

const project = defineCollection({
  type: 'content',
  schema: z.object({
    title: z.string(),
    date: z.coerce.date(),
    description: z.string(),
    url: z.string().url().optional(),
    repoUrl: z.string().url().optional(),
    cover: z.string().optional(),
    featured: z.boolean().default(false),
    private: z.boolean().default(false),
  }),
});

// 公開譯文（W-0418）：只收授權明確可公開衍生譯本的文件；檔案放 public/translations/，這裡只放中繼資料。
const translation = defineCollection({
  type: 'content',
  schema: z.object({
    title: z.string(),
    originalTitle: z.string(),
    publisher: z.string(),
    published: z.coerce.date(),
    sourceUrl: z.string().url().regex(/^https:\/\//, 'sourceUrl 必須是 https'),
    license: z.enum(['CC BY 4.0']),
    attribution: z.string(),
    html: z.string().regex(/^\/translations\/[a-z0-9-]+\.bilingual\.html$/),
    pdf: z.string().regex(/^\/translations\/[a-z0-9-]+\.zh-TW\.dual\.pdf$/).optional(),
    order: z.number().int().positive(),
    private: z.boolean().default(false),
  }),
});

export const collections = { reading, digest, project, translation };
