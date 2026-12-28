// 方法頁的收錄程度對照表：21 個經濟體同一套算法，筆數由資料檔算出。建置時檢查每一類都有查證結果。
const AREAS = ['會談', '協議', '修法', '備忘錄'];
const RESULTS = ['有補到', '查過，沒有新的', '沿用既有清單'];

export function coverageRows({ cases, feed, mou, laws, coverage }) {
  return cases.en.map((en, i) => {
    const events = feed.events.filter((v) => v.a.includes(en));
    const seen = coverage.searched[en] ?? {};
    const searched = AREAS.map((a) => [a, ...(seen[a] ?? [])]);
    for (const [a, result, where] of searched) if (!RESULTS.includes(result) || !where) throw new Error(`apec-coverage.json ${en} ${a}：缺少查證結果或來源`);
    if (!feed.gaps[en]) throw new Error(`feed-events.json gaps：${en} 沒有寫缺口`);
    // 案件和專頁同一口徑：2022 年起
    const own = cases.c.filter((r) => r[0] >= 2022);
    return {
      en, zh: cases.e[i], searched, gap: feed.gaps[en].replace(/另見下方(「[^」]*」)?/g, '見專頁'),
      n: [own.filter((r) => r[5].includes(i)).length, own.filter((r) => r[6].includes(i)).length, laws.laws.filter((v) => v.e === en && v.u).length,
        ...[0, 1, 2].map((k) => events.filter((v) => v.k === k).length), mou.pacts.filter((p) => p.r === en || p.s === en).length],
    };
  });
}
