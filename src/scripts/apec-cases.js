// /apec/projects/：查 APEC 案件。資料另外下載，條件寫進網址，可以轉傳。
import{flow,shape}from"./apec-charts.js";
import{counts,proposalText,cosignText,coverage}from"../lib/apec-counts.js";
import{sortItems}from"../lib/daterange.js";
import{timeRange}from"./time-range.js";
import{TUCKED}from"./apec-more.js";
const $=i=>document.getElementById(i),el=(t,c,x)=>{const n=document.createElement(t);if(c)n.className=c;if(x!=null)n.textContent=x;return n};
const ST=["未獲原則核定","已獲原則核定","執行中","已完成","已撤案","核定後撤銷","狀態未載明"],NET=["","CBN","LSPN","EDNET","跨分組"],K=["q","i","fo","e","r","s"],STEP=30;
const D=(await import("../data/apec-cases.json")).default,IS=[...$("i").options].slice(1).map(o=>o.textContent);
const col=r=>r[1]===0?`n${r[9]}`:r[1]<10?`f${r[1]}`:"fx",text=D.c.map(r=>`${r[2]} ${r[3]} ${r[4]}`.toLowerCase());
let shown=STEP,rows=[],total=()=>"";
const tr=timeRange(()=>{shown=STEP;draw()});
// 舊連結的 y=2017、y=all（以前的「年份」選單）改用起日表示。
{const p=new URLSearchParams(location.search),from={2017:"2017-01-01",all:"2006-01-01"}[p.get("y")];if(from&&!p.has("from")&&!p.has("to")){tr.set({from});tr.note()}}
function hits(){const v=Object.fromEntries(K.map(k=>[k,$(k).value])),w=v.q.trim().toLowerCase().split(/\s+/).filter(Boolean),e=v.e===""?-1:+v.e;
 return sortItems(D.c.filter((r,n)=>w.every(x=>text[n].includes(x))&&(!v.i||r[8].includes(+v.i))&&(!v.fo||(v.fo==="h"?r[1]===0:col(r)===v.fo))&&(e<0||(v.r!=="c"&&r[5].includes(e))||(v.r!=="p"&&r[6].includes(e)))&&(v.s===""||r[7]===+v.s)&&tr.match(String(r[0]))),tr.sort(),r=>String(r[0]))}
function row(r){const li=el("li"),b=el("div"),a=el("a","tap",r[4]),names=x=>x.map(i=>D.e[i]).join("、");
 a.href=`https://pdb.apec.org/Lists/${r[14][0]==="p"?"Proposals":"Concept%20Notes"}/DispForm.aspx?ID=${r[14].slice(1)}`;
 const en=el("p","",r[3]);en.lang="en";
 const usd=n=>`${n.toLocaleString("en-US")} 美元`,money=r[13]?"自籌"+(r[15]?`，計畫經費 ${usd(r[15])}`:""):r[12]?`APEC 經費 ${usd(r[12])}`+(r[15]?`，加計共同出資共 ${usd(r[15])}`:""):"",when=r[10]||r[11]?`預計 ${r[10]||"未載明"}～${r[11]||"未載明"}${r[10]&&r[11]&&r[10]>r[11]?"（官方頁原文如此，前後顛倒）":""}`:"";
 b.append(a,en,el("p","",[D.f[r[1]][0]+(r[9]?`（${NET[r[9]]}）`:""),r[2],r[8].map(i=>IS[i-1]).join("、")||(r[0]>=2022?"不屬於十類議題":""),when,money].filter(Boolean).join("・")),el("p","",`提案：${names(r[5])||"未載明"}${r[6].length?`・聯署：${names(r[6])}`:""}`));
 li.append(el("b","",r[0]),b,el("span","st"+(r[7]===2||r[7]===1?" on":""),ST[r[7]]));return li}
// 選了經濟體就列它的提案數、聯署數；只跟時間段走，和經濟體頁同一個算法。
const since=()=>+tr.range().from.slice(0,4)||2006;
function ecoLine(){const e=$("e").value,B=$("eco-n");B.hidden=e==="";if(e==="")return;const n=counts(D.c.filter(r=>tr.match(String(r[0]))),+e,2006),cov=coverage(since());B.textContent=`${D.e[+e]}，${tr.label()||"全部"}：${proposalText(n)}；${cosignText(n)}。${cov?cov+"。":""}這兩個數字只跟時間段走。`}
function draw(push=true){const h=hits(),fo=$("fo").value,cov=fo==="h"||fo[0]==="n"?"":coverage(since());ecoLine();rows=h.map(row);$("list").replaceChildren(...rows);
 total=()=>h.length?`共 ${h.length} 件${h.length>shown?`，先列 ${shown} 件`:""}${cov?`（${cov}）`:""}`:"沒有符合的案件，請放寬條件。";show();
 tr.note(h.map(r=>String(r[0])));
 // 對照表的數字是 2022 年起；時間段一樣時才標出目前選的那一格。
 const R=tr.range(),same=R.from==="2022-01-01"&&(!R.to||R.to>=`${tr.anchor.slice(0,4)}-12-31`);
 document.querySelectorAll("#mx button").forEach(b=>b.setAttribute("aria-pressed",b.dataset.i===$("i").value&&b.dataset.f===$("fo").value&&same));
 if(push){const p=new URLSearchParams();K.forEach(k=>{const v=$(k).value;if(v)p.set(k,v)});tr.params(p);history.replaceState(null,"",p.size?`?${p}`:location.pathname)}}
new URLSearchParams(location.search).forEach((v,k)=>{if(K.includes(k)){$(k).value=v==="all"?"":v;if($(k).value==="undefined"||$(k).selectedIndex===-1)$(k).value=""}});
$("f").addEventListener("submit",e=>e.preventDefault());$("f").addEventListener("input",()=>{shown=STEP;draw()});
$("f").addEventListener("reset",()=>{tr.reset();setTimeout(()=>{shown=STEP;draw()})});
// 符合條件的全部畫進頁面，先列 30 件；其餘收著，頁內搜尋找得到，找到就一路展開到那一件。
function show(){rows.forEach((n,i)=>{n.hidden=i<shown?false:TUCKED});$("more").hidden=rows.length<=shown;$("n").textContent=total()}
$("list").addEventListener("beforematch",e=>{shown=Math.ceil((rows.indexOf(e.target)+1)/STEP)*STEP;show()});
$("more").onclick=()=>{const first=rows[shown];shown+=STEP;show();first?.querySelector("a").focus({preventScroll:true})};
document.querySelectorAll("#mx button").forEach(b=>b.onclick=()=>{$("f").reset();$("i").value=b.dataset.i;$("fo").value=b.dataset.f;shown=STEP;setTimeout(()=>{draw();$("cases").scrollIntoView({behavior:matchMedia("(prefers-reduced-motion:reduce)").matches?"auto":"smooth"})})});
draw(false);
flow({eco:D.e,forums:D.f,issues:IS,cases:shape.cases(D.c)});
