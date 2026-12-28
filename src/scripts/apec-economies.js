// /apec/economies/ 的互動：每個經濟體的提案與聯署。資料隨程式打包，不連外；連結只接受 https。
// 提案數、聯署數與分母一律由 ../lib/apec-counts.js 算。
import cases from "../data/apec-cases.json";
import{economy,shape}from"./apec-charts.js";
import{counts,inPeriod,involved,signed,share,proposalText,cosignText,coverage}from"../lib/apec-counts.js";
import{pageOf}from"../lib/apec-slugs.js";
import{overlaps,sortItems}from"../lib/daterange.js";
import{timeRange}from"./time-range.js";
import{reciprocityTitle}from"../lib/apec-findings.js";
const D={e:cases.e.map((n,i)=>[n,cases.en[i]])},ALL=cases.c;
const go=(a,u)=>{if(u.startsWith("https://"))a.href=u};
const $=i=>document.getElementById(i),el=(t,c,x)=>{const n=document.createElement(t);if(c)n.className=c;if(x!=null)n.textContent=x;return n},add=(p,...k)=>(p.append(...k),p);
const ST=["未獲原則核定","已獲原則核定","執行中","已完成","已撤案","核定後撤銷","狀態未載明"];let P0=2022;const PL={2022:"近五年",2017:"近十年",2006:"2006 年起"};
let N,max,M,NP;
const link=(r,t)=>{const a=el("a","",t);go(a,`https://pdb.apec.org/Lists/${r[14][0]==="p"?"Proposals":"Concept%20Notes"}/DispForm.aspx?ID=${r[14].slice(1)}`);return a};
// APEC 主辦經濟體，只標今年與明年；過了年會自動換。
const HOST={2026:"China",2027:"Viet Nam",2028:"Mexico"},NOW=+new Date().toLocaleDateString("en-CA",{timeZone:"Asia/Taipei"}).slice(0,4);
let sel=-1,vs=-1,by="az";
// 時間段與排序只管面板裡的案件清單；方格、圖與對照表跟年份按鈕（P0）。
const tr=timeRange(()=>{panel();keep()});
function grid(){const o=D.e.map((_,i)=>i);if(by==="n")o.sort((a,b)=>N[b].c-N[a].c||a-b);
 $("grid").replaceChildren(...o.map(i=>{const n=N[i].c,b=el("button","tile");b.setAttribute("aria-pressed",i===sel);b.title=`${D.e[i][1]}：${proposalText(N[i])}；${cosignText(N[i])}`;
  const r=add(el("span","row"),el("span","n",n));const h=[NOW,NOW+1].filter(y=>HOST[y]===D.e[i][1]);if(h.length)r.append(el("small","",`${h[0]} 主辦`));const g=el("span","bar"),f=el("i");f.style.width=n/max*100+"%";g.append(f);
  b.dataset.i=i;b.onclick=()=>pick(i===sel?-1:i);add(b,el("b","",D.e[i][0]),r,g);
  const w=el("div","cell"),a=el("a","own","看專頁");a.href=pageOf(D.e[i][1]);a.setAttribute("aria-label",`看專頁：${D.e[i][0]}`);w.title=b.title;return add(w,b,a)}))}
const TOP=(k,text)=>D.e.map((_,i)=>[i,N[i][k]]).filter(x=>x[1]).sort((a,b)=>b[1]-a[1]||a[0]-b[0]).filter((x,_,q)=>x[1]>=q[Math.min(5,q.length)-1][1]).map(([i])=>`${nm(i)}${text(N[i])}`).join("；");
const pair=(a,b)=>{const x=share(ALL,a,b,P0);return x.of?`${nm(a)}提出且有列聯署方的 HRDWG 案 ${x.of} 件中，${nm(b)}聯署 ${x.n} 件`:`${nm(a)}沒有提出有列聯署方的 HRDWG 案`};
function panel(){const i=sel,all=i<0?inPeriod(ALL,P0):involved(ALL,i,P0),pool=signed(ALL,P0),L=el("div","left"),hd=el("div");
 add(hd,el("h2","",i<0?"21 個經濟體":nm(i)),el("p","sub",i<0?"點上面的方格看單一經濟體，再點一次取消。":D.e[i][1]));add(L,hd);
 if(i>=0){const a=el("a","tap","看完整專頁");a.href=pageOf(D.e[i][1]);hd.append(a)}
 if(i<0)add(L,el("p","",`${PL[P0]}共收 ${all.length} 件，其中 HRDWG ${all.filter(r=>!r[1]).length} 件。${coverage(P0)?coverage(P0)+"。":""}下方圖表只算 HRDWG 有列聯署方的 ${pool.length} 件。`),el("p","",`提案最多：${TOP("p",proposalText)}。`),el("p","",`聯署最多：${TOP("c",cosignText)}。`));
 else{const lab=el("label","vs","對照另一個經濟體"),S=el("select");S.id="vs";
  [[-1,"不對照"],...D.e.map((e,k)=>[k,e[0]]).filter(x=>x[0]!==i)].forEach(([v,n])=>{const o=el("option","",n);o.value=v;S.append(o)});S.value=vs;S.onchange=()=>{vs=+S.value;panel();charts(sel,P0,vs);keep();$("vs").focus()};
  add(L,el("p","",`${PL[P0]}${proposalText(N[i])}。`),el("p","",`${cosignText(N[i])}。`));if(coverage(P0))L.append(el("p","sub",coverage(P0)+"。"));add(L,add(lab,S));if(vs>=0)L.append(el("p","",`${pair(vs,i)}；${pair(i,vs)}。`));
  const T={};pool.filter(r=>r[5].includes(i)||r[6].includes(i)).forEach(r=>(r[16]||[]).forEach(t=>T[t]=(T[t]||0)+1));const tp=el("div"),tg=el("div","tags"),top=Object.entries(T).sort((a,b)=>b[1]-a[1]).slice(0,5);
  top.forEach(([t,n])=>tg.append(el("span","",`${t} ${n}`)));add(tp,el("h3","","官方頁標示的主題"),top.length?tg:el("p","sub","除人力資源發展外，沒有標示其他主題"),el("p","sub","只看 HRDWG 有列聯署方的案。多數案件沒有標示，只能參考。"));L.append(tp)}
 const R=el("div"),u=el("ul","cases");
 // 選了時間段就從全部年份找，不被上面的年份按鈕默默切掉。
 const own=tr.own(),shown=sortItems(own?(i<0?ALL:involved(ALL,i,2006)).filter(r=>overlaps(String(r[0]),tr.range())):all,tr.sort(),r=>String(r[0])),first=tr.sort()==="old"?"最早":"最近";
 tr.note(shown.map(r=>String(r[0])));
 shown.slice(0,6).forEach(r=>{const w=el("p"),en=el("p","sub",r[3]),by=r[5].map(k=>nm(k)).join("、")+"提案";en.lang="en";w.append(link(r,r[4]));
  const who=i<0?`${by}・${r[6].length?`${r[6].length} 個經濟體聯署`:"未列聯署方"}`:r[5].includes(i)?"提案":`聯署・${by}`;u.append(add(el("li"),w,en,el("p","sub",[r[0],cases.f[r[1]][0],who,ST[r[7]]].join("・"))))});
 add(R,el("h3","",shown.length>6?`${first} 6 件，共 ${shown.length} 件`:`${own?"這個時間段":"全部"} ${shown.length} 件`),el("p","sub",`${own?`清單依你選的時間段；左邊的數字與圖表是${PL[P0]}。`:`清單跟上面的「${PL[P0]}」。`}${own&&coverage(+tr.range().from.slice(0,4)||2006)?coverage(+tr.range().from.slice(0,4)||2006)+"。":""}同年先列 HRDWG。`),shown.length?u:el("p","sub",(own?"這個時間段":PL[P0])+"沒有列名"));
 // 案件總表預設從 2022 年起；清單範圍不同時要帶過去。
 if(shown.length>6){const m=el("a","tap","在案件總表看全部案件"),q=new URLSearchParams();if(i>=0)q.set("e",i);tr.params(q);if(!own&&P0!==2022)q.set("from",`${P0}-01-01`);m.href=`/apec/projects/${q.size?`?${q}`:""}`;R.append(m)}$("panel").replaceChildren(L,R)}
[["s-az","az"],["s-n","n"]].forEach(([id,k])=>$(id).onclick=()=>{by=k;$("s-az").setAttribute("aria-pressed",k==="az");$("s-n").setAttribute("aria-pressed",k==="n");grid()});
const nm=i=>D.e[i][0];
function period(y){P0=y;N=D.e.map((_,i)=>counts(ALL,i,y));max=Math.max(...N.map(n=>n.c));M=D.e.map((_,p)=>D.e.map((_,q)=>share(ALL,p,q,y).n));NP=D.e.map((_,i)=>share(ALL,i,i,y).of);document.querySelectorAll("[data-y]").forEach(b=>b.setAttribute("aria-pressed",+b.dataset.y===y));grid();pick(sel)}
document.querySelectorAll("[data-y]").forEach(b=>b.onclick=()=>period(+b.dataset.y));
function mat(){const mx=Math.max(...M.flat()),T=$("mx"),h=el("tr");h.append(el("td","self"));D.e.forEach((_,i)=>h.append(el("th",i===sel?"on":"",nm(i))));const hd=add(el("thead"),h),bd=el("tbody");
 D.e.map((_,i)=>i).filter(i=>NP[i]).sort((a,b)=>NP[b]-NP[a]||a-b).forEach(p=>{const r=add(el("tr"),el("th",p===sel?"on":"",`${nm(p)}（${NP[p]}）`));D.e.forEach((_,q)=>{const n=M[p][q],c=el("td",p===q?"self":"",p===q?"–":n||"");if(p!==q){if(n)c.style.background=`color-mix(in srgb,var(--mark) ${8+n/mx*52}%,var(--card))`;c.title=`${nm(p)}提出且有列聯署方的 HRDWG 案 ${NP[p]} 件，${nm(q)}聯署其中 ${n} 件`;c.onclick=()=>pick(q)}r.append(c)});bd.append(r)});T.replaceChildren(hd,bd);
 $("mx-h").textContent=reciprocityTitle(signed(ALL,P0),D.e.length);
 const z=D.e.map((_,i)=>i).filter(i=>!NP[i]).map(nm);$("none").textContent=z.length?`${PL[P0]}沒有提出有列聯署方 HRDWG 案的不列橫列：${z.join("、")}。`:""}
function keep(){const p=new URLSearchParams();if(sel>=0)p.set("e",sel);if(sel>=0&&vs>=0)p.set("vs",vs);if(P0!==2022)p.set("y",P0);tr.params(p);history.replaceState(null,"",(p.size?`?${p}`:location.pathname)+location.hash)}
function pick(i){sel=i;if(vs===i||i<0)vs=-1;document.querySelectorAll(".tile").forEach(t=>t.setAttribute("aria-pressed",+t.dataset.i===i));panel();mat();charts(i,P0,vs);keep()}
const names={},charts=economy({eco:D.e,names,cosponsor:shape.cosponsor(signed(ALL,2006).map(r=>({y:r[0],p:r[5],c:r[6],s:r[7],self:r[13]}))),pick,meet:async()=>{const d=(await import("../data/feed-events.json")).default;Object.assign(names,d.names);return shape.events(d.events)}});
{const p=new URLSearchParams(location.search),n=k=>{const v=p.get(k);return v!==null&&/^\d+$/.test(v)&&+v<D.e.length?+v:-1};sel=n("e");vs=sel<0||n("vs")===sel?-1:n("vs");const v=vs;period([2017,2006].includes(+p.get("y"))?+p.get("y"):2022);if(v>=0){vs=v;panel();charts(sel,P0,vs);keep()}}
