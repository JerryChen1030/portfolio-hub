// 策展分類（擁有者 2026-12-13 定案）：5 條主題線、27 個議題標籤、地區、文件類型。
// 改分類只改這個檔；頁面與篩選都從這裡讀。

export type LineId = 'tw' | 'gov' | 'intl' | 'aiwork' | 'aitech';

export const LINES: { id: LineId; name: string; short: string; desc: string }[] = [
  { id: 'tw', name: '台灣勞動政策', short: '台灣', desc: '國內勞動政策、法規、統計' },
  { id: 'gov', name: '各國政府政策與法規', short: '各國', desc: '外國政府的勞動政策、法案、行政指引' },
  { id: 'intl', name: '國際組織動向', short: '國際', desc: 'ILO、OECD、APEC、世界銀行、歐盟等國際與區域組織' },
  { id: 'aiwork', name: 'AI 對工作的影響', short: 'AI×工作', desc: 'AI 如何改變職務、技能需求、工作品質的研究與實證' },
  { id: 'aitech', name: 'AI 技術進展', short: 'AI 技術', desc: '模型、AI 代理、工程實務等技術進展' },
];

export const LINE_NAME: Record<string, string> = Object.fromEntries(LINES.map((l) => [l.id, l.name]));
export const LINE_SHORT: Record<string, string> = Object.fromEntries(LINES.map((l) => [l.id, l.short]));

export interface Tag { name: string; slug: string }

export const TAG_GROUPS: { name: string; tags: Tag[] }[] = [
  {
    name: '勞動議題',
    tags: [
      { name: '職業訓練與技能', slug: 'vocational-training' },
      { name: '技能檢定與職能', slug: 'skills-certification' },
      { name: '就業服務', slug: 'employment-services' },
      { name: '身心障礙就業', slug: 'disability-employment' },
      { name: '中高齡就業', slug: 'older-workers' },
      { name: '青年就業', slug: 'youth-employment' },
      { name: '婦女就業', slug: 'women-employment' },
      { name: '跨國勞動力與移工', slug: 'migrant-workers' },
      { name: '創業', slug: 'entrepreneurship' },
      { name: '勞動市場統計', slug: 'labour-statistics' },
      { name: '社會保障', slug: 'social-protection' },
      { name: '勞動條件與工時', slug: 'working-conditions' },
      { name: '勞資關係', slug: 'industrial-relations' },
      { name: '職業安全衛生', slug: 'occupational-safety' },
      { name: 'AI 與就業法規', slug: 'ai-employment-law' },
    ],
  },
  {
    name: 'AI 對工作的影響',
    tags: [
      { name: '職務與技能需求', slug: 'job-skill-demand' },
      { name: '工作品質', slug: 'job-quality' },
      { name: '職場監控與演算法管理', slug: 'algorithmic-management' },
      { name: '再訓練與轉職', slug: 'reskilling' },
      { name: '平台與零工經濟', slug: 'platform-work' },
    ],
  },
  {
    name: 'AI 技術進展',
    tags: [
      { name: '模型與評測', slug: 'models-evals' },
      { name: 'AI 代理', slug: 'ai-agents' },
      { name: '檢索與知識管理', slug: 'retrieval-knowledge' },
      { name: 'AI 工程實務', slug: 'ai-engineering' },
      { name: 'AI 基礎設施', slug: 'ai-infrastructure' },
      { name: '開源模型', slug: 'open-models' },
      { name: 'AI 安全', slug: 'ai-safety' },
      { name: '金融應用', slug: 'finance' },
    ],
  },
];

export const ALL_TAGS: Tag[] = TAG_GROUPS.flatMap((g) => g.tags);
export const TAG_SLUG: Record<string, string> = Object.fromEntries(ALL_TAGS.map((t) => [t.name, t.slug]));

// 地區只用於「各國政府政策與法規」。
export const REGIONS = ['日本', '韓國', '新加坡', '歐盟成員國', '美國', '英國', '澳紐', '東南亞', '其他'] as const;

// 文件類型：動態頁篩選用前七種；影片、工具各有分頁。
export const DOC_TYPES = ['法規', '政策計畫', '統計數據', '研究報告', '新聞', '論文', '筆記'] as const;
export const ALL_DOC_TYPES = [...DOC_TYPES, '影片', '工具'] as const;

// 條目種類決定它出現在哪個分頁。
export const KINDS = ['news', 'report', 'paper', 'video', 'tool', 'note'] as const;
export type Kind = (typeof KINDS)[number];
