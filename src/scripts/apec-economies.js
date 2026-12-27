// /apec/economies/ 的互動：每個經濟體的提案與聯署。資料隨程式打包，不連外；連結只接受 https。
import cosponsor from "../data/apec-cosponsor.json";
import{economy,shape}from"./apec-charts.js";
const D={...cosponsor},YC=Math.max(2026,...cosponsor.c.map(c=>c.y));
const go=(a,u)=>{if(u.startsWith("https://"))a.href=u};
const $=i=>document.getElementById(i),el=(t,c,x)=>{const n=document.createElement(t);if(c)n.className=c;if(x!=null)n.textContent=x;return n},add=(p,...k)=>(p.append(...k),p);
const ST=["未獲原則核定","已獲原則核定","執行中","已完成","已撤案"],ALL=D.c;let P0=2022,Y=[];const PL={2022:"近五年",2017:"近十年",2006:"2006 年起"};
const co=i=>D.c.filter(c=>c.c.includes(i)),pr=i=>D.c.filter(c=>c.p.includes(i));let ours,max,M,NP;
const link=(c,t)=>{const a=el("a","",t);go(a,c.u);return a};
let sel=D.vn,by="az";
function grid(){const o=D.e.map((_,i)=>i);if(by==="n")o.sort((a,b)=>co(b).length-co(a).length||a-b);
 $("grid").replaceChildren(...o.map(i=>{const n=co(i).length,b=el("button","tile");b.setAttribute("aria-pressed",i===sel);b.title=`${D.e[i][1]}：聯署 ${n} 案、提案 ${pr(i).length} 案`;
  const r=add(el("span","row"),el("span","n",n));if(i===D.vn)r.append(el("small","","2027 主辦"));const g=el("span","bar"),f=el("i");f.style.width=n/max*100+"%";g.append(f);
  b.dataset.i=i;b.onclick=()=>pick(i);return add(b,el("b","",D.e[i][0]),r,g)}))}
function panel(){const i=sel,c=co(i),p=pr(i),L=el("div","left"),hd=el("div"),self=i===D.tw;
 add(hd,el("h2","",D.e[i][0]),el("p","sub",D.e[i][1]));
 const s=el("p","",`${PL[P0]}聯署 ${c.length} 案、提案 ${p.length} 案。`+(self?"":`中華臺北的 ${ours.length} 案中，聯署過 ${ours.filter(x=>x.c.includes(i)).length} 案。`));
 const T={};[...c,...p].forEach(x=>x.tp.forEach(t=>T[t]=(T[t]||0)+1));const tp=el("div"),tg=el("div","tags"),top=Object.entries(T).sort((a,b)=>b[1]-a[1]).slice(0,5);
 top.forEach(([t,n])=>tg.append(el("span","",`${t} ${n}`)));add(tp,el("h3","","參與過的案件主題"),top.length?tg:el("p","sub","除人力資源發展外，沒有標示其他主題"));
 if(P0<2022)tp.append(el("p","sub","早年案件多半只標人力資源發展，主題數偏少"));add(L,hd,s,tp);
 const R=el("div"),u=el("ul","cases"),all=D.c.filter(x=>x.p.includes(i)||x.c.includes(i));
 all.slice(0,6).forEach(x=>{const w=el("p");w.append(link(x,x.z||x.t));u.append(add(el("li"),w,el("p","sub",`${x.y}・${x.p.includes(i)?"提案":"聯署"}・${x.p.includes(i)?"":x.p.map(k=>D.e[k][0]).join("、")+"提案・"}${ST[x.s]}`)))});
 add(R,el("h3","",all.length>6?`最近 6 案，共 ${all.length} 案`:`全部 ${all.length} 案`),all.length?u:el("p","sub",PL[P0]+"沒有列名"));
 if(all.length>6){const m=el("a","","在案件總表看全部");m.href=`/apec/projects/?e=${i}${P0===2022?"":`&y=${P0===2006?"all":P0}`}`;R.append(m)}$("panel").replaceChildren(L,R)}
[["s-az","az"],["s-n","n"]].forEach(([id,k])=>$(id).onclick=()=>{by=k;$("s-az").setAttribute("aria-pressed",k==="az");$("s-n").setAttribute("aria-pressed",k==="n");grid()});
const nm=i=>D.e[i][0];
function period(y){P0=y;D.c=ALL.filter(c=>c.y>=y);Y=[];for(let k=y;k<=YC;k++)Y.push(k);ours=D.c.filter(c=>c.p.includes(D.tw));max=Math.max(...D.e.map((_,i)=>co(i).length));M=D.e.map((_,p)=>D.e.map((_,q)=>D.c.filter(c=>c.p.includes(p)&&c.c.includes(q)).length));NP=D.e.map((_,i)=>pr(i).length);document.querySelectorAll("[data-y]").forEach(b=>b.setAttribute("aria-pressed",+b.dataset.y===y));grid();pick(sel)}
document.querySelectorAll("[data-y]").forEach(b=>b.onclick=()=>period(+b.dataset.y));
function mat(){const mx=Math.max(...M.flat()),T=$("mx"),h=el("tr");h.append(el("td","self"));D.e.forEach((_,i)=>h.append(el("th",i===sel?"on":"",nm(i))));const hd=add(el("thead"),h),bd=el("tbody");
 D.e.map((_,i)=>i).filter(i=>NP[i]).sort((a,b)=>NP[b]-NP[a]||a-b).forEach(p=>{const r=add(el("tr"),el("th",p===sel?"on":"",`${nm(p)}（${NP[p]}）`));D.e.forEach((_,q)=>{const n=M[p][q],c=el("td",p===q?"self":"",p===q?"–":n||"");if(p!==q){if(n)c.style.background=`color-mix(in srgb,var(--mark) ${8+n/mx*52}%,var(--card))`;c.title=`${nm(p)}提 ${NP[p]} 案，${nm(q)}聯署 ${n} 案`;c.onclick=()=>pick(q)}r.append(c)});bd.append(r)});T.replaceChildren(hd,bd);
 const z=D.e.map((_,i)=>i).filter(i=>!NP[i]).map(nm);$("none").textContent=z.length?`${PL[P0]}沒有提案的不列橫列：${z.join("、")}。`:""}
function pick(i){sel=i;document.querySelectorAll(".tile").forEach(t=>t.setAttribute("aria-pressed",+t.dataset.i===i));panel();mat();charts(i,P0)}
const names={},charts=economy({eco:D.e,names,cosponsor:shape.cosponsor(ALL),tw:D.tw,pick,meet:async()=>{const d=(await import("../data/feed-events.json")).default;Object.assign(names,d.names);return shape.events(d.events)}});
period(2022);
