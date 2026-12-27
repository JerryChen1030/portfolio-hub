// 經濟體專頁的網址代碼：APEC 官方英文名 → 固定代碼。順序就是 APEC 順序（同 apec-cases.json 的 en）。
export const SLUGS = {
  'Australia': 'australia',
  'Brunei Darussalam': 'brunei-darussalam',
  'Canada': 'canada',
  'Chile': 'chile',
  'China': 'china',
  'Hong Kong, China': 'hong-kong-china',
  'Indonesia': 'indonesia',
  'Japan': 'japan',
  'Korea': 'korea',
  'Malaysia': 'malaysia',
  'Mexico': 'mexico',
  'New Zealand': 'new-zealand',
  'Papua New Guinea': 'papua-new-guinea',
  'Peru': 'peru',
  'Philippines': 'philippines',
  'Russia': 'russia',
  'Singapore': 'singapore',
  'Chinese Taipei': 'chinese-taipei',
  'Thailand': 'thailand',
  'United States': 'united-states',
  'Viet Nam': 'viet-nam',
};

export const pageOf = (en) => `/apec/economies/${SLUGS[en]}/`;
