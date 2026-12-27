// /apec/economies/ 的互動：每個經濟體的提案與聯署。資料隨程式打包，不連外；連結只接受 https。
import cosponsor from "../data/apec-cosponsor.json";
import{economy,shape}from"./apec-charts.js";
import{overlaps,sortItems}from"../lib/daterange.js";
import{timeRange}from"./time-range.js";
const D={...cosponsor},YC=Math.max(2026,...cosponsor.c.map(c=>c.y));
const go=(a,u)=>{if(u.startsWith("https://"))a.href=u};
const $=i=>document.getElementById(i),el=(t,c,x)=>{const n=document.createElement(t);if(c)n.className=c;if(x!=null)n.textContent=x;return n},add=(p,...k)=>(p.append(...k),p);
const ST=["未獲原則核定","已獲原則核定","執行中","已完成","已撤案"],ALL=D.c;let P0=2022,Y=[];const PL={2022:"近五年",2017:"近十年",2006:"2006 年起"};
const co=i=>D.c.filter(c=>c.c.includes(i)),pr=i=>D.c.filter(c=>c.p.includes(i));let max,M,NP;
const link=(c,t)=>{const a=el("a","",t);go(a,c.u);return a};
// APEC 主辦經濟體，只標今年與明年；過了年會自動換。
const HOST={2026:"China",2027:"Viet Nam",2028:"Mexico"},NOW=+new Date().toLocaleDateString("en-CA",{timeZone:"Asia/Taipei"}).slice(0,4);
let sel=-1,vs=-1,by="az";
// 時間段與排序只管面板裡的案件清單；方格、圖與對照表跟年份按鈕（P0）。
const tr=timeRange(()=>{panel();keep()});
function grid(){const o=D.e.map((_,i)=>i);if(by==="n")o.sort((a,b)=>co(b).length-co(a).length||a-b);
 $("grid").replaceChildren(...o.map(i=>{const n=co(i).length,b=el("button","tile");b.setAttribute("aria-pressed",i===sel);b.title=`${D.e[i][1]}：聯署 ${n} 案、提案 ${pr(i).length} 案`;
  const r=add(el("span","row"),el("span","n",n));const h=[NOW,NOW+1].filter(y=>HOST[y]===D.e[i][1]);if(h.length)r.append(el("small","",`${h[0]} 主辦`));const g=el("span","bar"),f=el("i");f.style.width=n/max*100+"%";g.append(f);
  b.dataset.i=i;b.onclick=()=>pick(i===sel?-1:i);return add(b,el("b","",D.e[i][0]),r,g)}))}
const TOP=(f,k)=>D.e.map((_,i)=>[i,f(i).length]).filter(x=>x[1]).sort((a,b)=>b[1]-a[1]||a[0]-b[0]).filter((x,_,q)=>x[1]>=q[Math.min(k,q.length)-1][1]).map(([i,n])=>`${nm(i)} ${n}`).join("、");
const pair=(a,b)=>{const q=pr(a);return q.length?`${nm(a)}提的 ${q.length} 案中，${nm(b)}聯署過 ${q.filter(x=>x.c.includes(b)).length} 案`:`${nm(a)}沒有提案`};
function panel(){const i=sel,all=i<0?D.c:D.c.filter(x=>x.p.includes(i)||x.c.includes(i)),L=el("div","left"),hd=el("div");
 add(hd,el("h2","",i<0?"21 個經濟體":nm(i)),el("p","sub",i<0?"點上面的方格看單一經濟體，再點一次取消。":D.e[i][1]));add(L,hd);
 if(i<0)add(L,el("p","",`${PL[P0]}有 ${all.length} 案列出聯署方。`),el("p","",`提案最多：${TOP(pr,5)}。`),el("p","",`聯署最多：${TOP(co,5)}。`));
 else{const c=co(i),p=pr(i),lab=el("label","vs","對照另一個經濟體"),S=el("select");S.id="vs";
  [[-1,"不對照"],...D.e.map((e,k)=>[k,e[0]]).filter(x=>x[0]!==i)].forEach(([v,n])=>{const o=el("option","",n);o.value=v;S.append(o)});S.value=vs;S.onchange=()=>{vs=+S.value;panel();charts(sel,P0,vs);keep();$("vs").focus()};
  add(L,el("p","",`${PL[P0]}聯署 ${c.length} 案、提案 ${p.length} 案。`),add(lab,S));if(vs>=0)L.append(el("p","",`${pair(vs,i)}；${pair(i,vs)}。`));
  const T={};[...c,...p].forEach(x=>x.tp.forEach(t=>T[t]=(T[t]||0)+1));const tp=el("div"),tg=el("div","tags"),top=Object.entries(T).sort((a,b)=>b[1]-a[1]).slice(0,5);
  top.forEach(([t,n])=>tg.append(el("span","",`${t} ${n}`)));add(tp,el("h3","","官方頁標示的主題"),top.length?tg:el("p","sub","除人力資源發展外，沒有標示其他主題"),el("p","sub","多數案件沒有標示，只能參考"));L.append(tp)}
 const R=el("div"),u=el("ul","cases");
 // 選了時間段就從全部年份找，不被上面的年份按鈕默默切掉。
 const own=tr.own(),mine=x=>i<0||x.p.includes(i)||x.c.includes(i),shown=sortItems(own?ALL.filter(x=>mine(x)&&overlaps(String(x.y),tr.range())):all,tr.sort(),x=>String(x.y)),first=tr.sort()==="old"?"最早":"最近";
 tr.note(shown.map(x=>String(x.y)));
 shown.slice(0,6).forEach(x=>{const w=el("p"),by=x.p.map(k=>nm(k)).join("、")+"提案";w.append(link(x,x.z||x.t));u.append(add(el("li"),w,el("p","sub",`${x.y}・${i<0?`${by}・${x.c.length} 個經濟體聯署・`:x.p.includes(i)?"提案・":`聯署・${by}・`}${ST[x.s]}`)))});
 add(R,el("h3","",shown.length>6?`${first} 6 案，共 ${shown.length} 案`:`${own?"這個時間段":"全部"} ${shown.length} 案`),el("p","sub",own?`清單依你選的時間段；左邊的數字與圖表是${PL[P0]}。`:`清單跟上面的「${PL[P0]}」。`),shown.length?u:el("p","sub",(own?"這個時間段":PL[P0])+"沒有列名"));
 // 案件總表預設從 2022 年起；清單範圍不同時要帶過去。
 if(shown.length>6){const m=el("a","","在案件總表看 HRDWG 全部案件"),q=new URLSearchParams({fo:"h"});if(i>=0)q.set("e",i);tr.params(q);if(!own&&P0!==2022)q.set("from",`${P0}-01-01`);m.href=`/apec/projects/?${q}`;R.append(m)}$("panel").replaceChildren(L,R)}
[["s-az","az"],["s-n","n"]].forEach(([id,k])=>$(id).onclick=()=>{by=k;$("s-az").setAttribute("aria-pressed",k==="az");$("s-n").setAttribute("aria-pressed",k==="n");grid()});
const nm=i=>D.e[i][0];
function period(y){P0=y;D.c=ALL.filter(c=>c.y>=y);Y=[];for(let k=y;k<=YC;k++)Y.push(k);max=Math.max(...D.e.map((_,i)=>co(i).length));M=D.e.map((_,p)=>D.e.map((_,q)=>D.c.filter(c=>c.p.includes(p)&&c.c.includes(q)).length));NP=D.e.map((_,i)=>pr(i).length);document.querySelectorAll("[data-y]").forEach(b=>b.setAttribute("aria-pressed",+b.dataset.y===y));grid();pick(sel)}
document.querySelectorAll("[data-y]").forEach(b=>b.onclick=()=>period(+b.dataset.y));
function mat(){const mx=Math.max(...M.flat()),T=$("mx"),h=el("tr");h.append(el("td","self"));D.e.forEach((_,i)=>h.append(el("th",i===sel?"on":"",nm(i))));const hd=add(el("thead"),h),bd=el("tbody");
 D.e.map((_,i)=>i).filter(i=>NP[i]).sort((a,b)=>NP[b]-NP[a]||a-b).forEach(p=>{const r=add(el("tr"),el("th",p===sel?"on":"",`${nm(p)}（${NP[p]}）`));D.e.forEach((_,q)=>{const n=M[p][q],c=el("td",p===q?"self":"",p===q?"–":n||"");if(p!==q){if(n)c.style.background=`color-mix(in srgb,var(--mark) ${8+n/mx*52}%,var(--card))`;c.title=`${nm(p)}提 ${NP[p]} 案，${nm(q)}聯署 ${n} 案`;c.onclick=()=>pick(q)}r.append(c)});bd.append(r)});T.replaceChildren(hd,bd);
 const z=D.e.map((_,i)=>i).filter(i=>!NP[i]).map(nm);$("none").textContent=z.length?`${PL[P0]}沒有提案的不列橫列：${z.join("、")}。`:""}
function keep(){const p=new URLSearchParams();if(sel>=0)p.set("e",sel);if(sel>=0&&vs>=0)p.set("vs",vs);if(P0!==2022)p.set("y",P0);tr.params(p);history.replaceState(null,"",p.size?`?${p}`:location.pathname)}
function pick(i){sel=i;if(vs===i||i<0)vs=-1;document.querySelectorAll(".tile").forEach(t=>t.setAttribute("aria-pressed",+t.dataset.i===i));panel();mat();charts(i,P0,vs);keep()}
const names={},charts=economy({eco:D.e,names,cosponsor:shape.cosponsor(ALL),pick,meet:async()=>{const d=(await import("../data/feed-events.json")).default;Object.assign(names,d.names);return shape.events(d.events)}});
{const p=new URLSearchParams(location.search),n=k=>{const v=p.get(k);return v!==null&&/^\d+$/.test(v)&&+v<D.e.length?+v:-1};sel=n("e");vs=sel<0||n("vs")===sel?-1:n("vs");const v=vs;period([2017,2006].includes(+p.get("y"))?+p.get("y"):2022);if(v>=0){vs=v;panel();charts(sel,P0,vs);keep()}}
