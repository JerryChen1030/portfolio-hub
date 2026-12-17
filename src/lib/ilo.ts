// ILO 國際勞動標準：清單頁與個別文書頁共用的對照表與網址規則。

export const STATUS: Record<string, [string, string]> = {
  'Up-to-date instrument': ['現行有效', 'up'],
  'Instrument with interim status': ['過渡狀態', 'interim'],
  'Instrument to be revised': ['待修訂', 'rev'],
  'Request for information': ['請求資訊', 'other'],
  'No conclusions': ['尚無結論', 'other'],
  'Outdated instrument': ['已過時', 'out'],
  'Replaced': ['已被取代', 'out'],
  'Withdrawn': ['已撤回', 'gone'],
  'Abrogated': ['已廢止', 'gone'],
};

export const TYPE: Record<string, string> = { Convention: '公約', Recommendation: '建議書', Protocol: '議定書' };

export const CAT: Record<string, string> = {
  Fundamental: '基本',
  'Governance (Priority)': '治理（優先）',
  Technical: '技術',
  Recommendation: '建議書',
  Protocol: '議定書',
};

/** 編號轉網址片段：C193 → c193；"MLC, 2006" → mlc-2006。與 tools/ilo_clean.py 的 slug_of 同規則。 */
export const slugOf = (code: string) => code.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');

export const standardHref = (code: string) => `/standards/${slugOf(code)}/`;
