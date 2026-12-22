// 月份分頁的網址鍵與顯示名稱。日期只有年份的條目歸在該年的「未標月份」頁。
export const monthKey = (date: string) => date.slice(0, 7);
export const monthLabel = (k: string) => (k.length === 7 ? `${k.slice(0, 4)} 年 ${Number(k.slice(5))} 月` : `${k} 年（未標月份）`);
