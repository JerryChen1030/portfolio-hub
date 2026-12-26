// /apec/ 的互動：資料隨程式打包，不連外；連結只接受 https。
import cosponsor from '../data/apec-cosponsor.json';
import events_ from '../data/feed-events.json';
import { mou, mouNames } from './apec-mou.js';
import { graph } from './apec-graph.js';
const D={...cosponsor,ev:events_},YN=Math.max(2026,...events_.events.map(v=>+v.d.slice(0,4)),+new Date().toLocaleDateString("en-CA",{timeZone:"Asia/Taipei"}).slice(0,4)),YC=Math.max(2026,...cosponsor.c.map(c=>c.y));
const go=(a,u)=>{if(u.startsWith('https://'))a.href=u};
const $=i=>document.getElementById(i),el=(t,c,x)=>{const n=document.createElement(t);if(c)n.className=c;if(x!=null)n.textContent=x;return n},add=(p,...k)=>(p.append(...k),p);
const ST=["未獲原則核定","已獲原則核定","執行中","已完成","已撤案"],ALL=D.c;let P0=2022,Y=[];const PL={2022:"近五年",2017:"近十年",2006:"2006 年起"};
const co=i=>D.c.filter(c=>c.c.includes(i)),pr=i=>D.c.filter(c=>c.p.includes(i)),ours5=ALL.filter(c=>c.y>=2022&&c.p.includes(D.tw));let ours,max,M,NP;
const link=(c,t)=>{const a=el("a","",t);go(a,c.u);return a};
let sel=D.vn,by="az",mode="co",thm="",wide=false;const LIM=6;
$("days").textContent=Math.max(0,Math.round((Date.UTC(2027,1,22)-Date.parse(new Date().toLocaleDateString("en-CA",{timeZone:"Asia/Taipei"})))/864e5));
$("at").textContent=D.at;
document.querySelectorAll("#rules>div").forEach(b=>{for(let i=0;i<21;i++)b.querySelector(".dots").append(el("i",i<+b.dataset.k?"on":""))});
function grid(){const o=D.e.map((_,i)=>i);if(by==="n")o.sort((a,b)=>co(b).length-co(a).length||a-b);
 $("grid").replaceChildren(...o.map(i=>{const n=co(i).length,b=el("button","tile");b.setAttribute("aria-pressed",i===sel);b.title=`${D.e[i][1]}：聯署 ${n} 案、提案 ${pr(i).length} 案`;
  const r=add(el("span","row"),el("span","n",n));if(i===D.vn)r.append(el("small","","2027 主辦"));const g=el("span","bar"),f=el("i");f.style.width=n/max*100+"%";g.append(f);
  b.dataset.i=i;b.onclick=()=>pick(i);return add(b,el("b","",D.e[i][0]),r,g)}))}
function panel(){const i=sel,c=co(i),p=pr(i),L=el("div","left"),hd=el("div"),self=i===D.tw;
 add(hd,el("h2","",D.e[i][0]),el("p","sub",D.e[i][1]));
 const s=el("p","",`${PL[P0]}聯署 ${c.length} 案、提案 ${p.length} 案。`+(self?"":`中華臺北的 ${ours.length} 案中，聯署過 ${ours.filter(x=>x.c.includes(i)).length} 案。`));
 const yc=el("div"),g=el("div","cols"+(Y.length>5?" many":"")),v=Y.map(y=>c.filter(x=>x.y===y).length),m=Math.max(1,...v);
 Y.forEach((y,k)=>{const tot=D.c.filter(x=>x.y===y).length,q=el("div"),u=el("u");u.style.height=v[k]?Math.max(4,v[k]/m*100)+"%":"0";q.title=`${y} 年：全部 ${tot} 案，聯署 ${v[k]} 案`;add(q,el("b","n",v[k]),u,el("span","n",Y.length>10?(k%5===0||y===2026?"’"+String(y).slice(2):""):Y.length>5?"’"+String(y).slice(2):y));g.append(q)});
 add(yc,el("h3","","每年聯署案數"),g);
 const lt=el("div"),lg=el("div","cols"),W=[[2006,2011],[2012,2016],[2017,2021],[2022,2026]],tws=[];W.forEach(([a,z])=>{const q=ALL.filter(x=>x.y>=a&&x.y<=z),n=q.filter(x=>x.c.includes(i)).length,r=Math.round(n/q.length*100),d=el("div"),u=el("u"),t=q.filter(x=>x.p.includes(D.tw));u.style.height=r/70*100+"%";d.title=`${a}～${z} 年：全部 ${q.length} 案，聯署 ${n} 案`;add(d,el("b","n",r+"%"),u,el("span","n",`${a}～${String(z).slice(2)}`));lg.append(d);tws.push(`${t.filter(x=>x.c.includes(i)).length}／${t.length}`)});
 add(lt,el("h3","","長期變化：聯署了全部案件的幾成"),lg);if(!self)lt.append(el("p","sub",`其中中華臺北的案，四段時期依序聯署 ${tws.join("、")} 案`));
 const T={};[...c,...p].forEach(x=>x.tp.forEach(t=>T[t]=(T[t]||0)+1));const tp=el("div"),tg=el("div","tags"),top=Object.entries(T).sort((a,b)=>b[1]-a[1]).slice(0,5);
 top.forEach(([t,n])=>tg.append(el("span","",`${t} ${n}`)));add(tp,el("h3","","參與過的案件主題"),top.length?tg:el("p","sub","除人力資源發展外，沒有標示其他主題"));
 if(P0<2022)tp.append(el("p","sub","早年案件多半只標人力資源發展，主題數偏少"));add(L,hd,s,yc,lt,tp);
 const R=el("div"),u=el("ul","cases"),all=D.c.filter(x=>x.p.includes(i)||x.c.includes(i));
 all.slice(0,6).forEach(x=>{const w=el("p");w.append(link(x,x.z||x.t));u.append(add(el("li"),w,el("p","sub",`${x.y}・${x.p.includes(i)?"提案":"聯署"}・${x.p.includes(i)?"":x.p.map(k=>D.e[k][0]).join("、")+"提案・"}${ST[x.s]}`)))});
 add(R,el("h3","",all.length>6?`最近 6 案（共 ${all.length} 案）`:`全部 ${all.length} 案`),all.length?u:el("p","sub",PL[P0]+"沒有列名"));
 $("panel").replaceChildren(L,R)}
[["s-az","az"],["s-n","n"]].forEach(([id,k])=>$(id).onclick=()=>{by=k;$("s-az").setAttribute("aria-pressed",k==="az");$("s-n").setAttribute("aria-pressed",k==="n");grid()});
{const A=ALL.filter(c=>c.y>=2022&&!c.self),X=[4,5,6,7,8,9,10,11],cnt=(f,x)=>A.filter(c=>f(c)&&c.c.length===x).length,F=[["已獲原則核定",c=>c.s!==0,"--mark"],["未獲原則核定",c=>c.s===0,"--alt"]],m=Math.max(...F.flatMap(f=>X.map(x=>cnt(f[1],x))));
 F.forEach(([n,f,k])=>{const b=el("div"),h=el("h3"),q=el("i","key"),r=el("div","hrow");q.style.background=`var(${k})`;add(h,q,`${n} ${A.filter(f).length} 案`);
  X.forEach(x=>{const v=cnt(f,x),d=el("div"),u=el("u");u.style.height=v/m*100+"%";u.style.background=`var(${k})`;d.title=`聯署 ${x} 個：${n} ${v} 案`;add(d,el("span","n",v||""),u);r.append(d)});add(b,h,r);$("hist").append(b)});
 const ax=el("div","axis");X.forEach(x=>ax.append(el("span","n",x)));add($("hist"),add(el("div"),ax,el("p","sub","橫軸是每案的聯署經濟體數，直條是案數")))}
ours5.forEach(c=>{const t=el("div");t.append(link(c,c.z));const w=el("p","sub","聯署："+c.c.map(k=>D.e[k][0]).join("、"));t.append(w);const s=el("span","st"+(c.s===0?" no":""),`${ST[c.s]}${c.self?"・自籌":""}`);$("our").append(add(el("li"),el("span","n",c.y),t,s))});
const nm=i=>D.e[i][0];
function period(y){P0=y;D.c=ALL.filter(c=>c.y>=y);Y=[];for(let k=y;k<=YC;k++)Y.push(k);ours=D.c.filter(c=>c.p.includes(D.tw));max=Math.max(...D.e.map((_,i)=>co(i).length));M=D.e.map((_,p)=>D.e.map((_,q)=>D.c.filter(c=>c.p.includes(p)&&c.c.includes(q)).length));NP=D.e.map((_,i)=>pr(i).length);document.querySelectorAll("[data-y]").forEach(b=>b.setAttribute("aria-pressed",+b.dataset.y===y));grid();pick(sel)}
document.querySelectorAll("[data-y]").forEach(b=>b.onclick=()=>period(+b.dataset.y));
const EV=D.ev.events,evOf=i=>EV.filter(v=>v.a.includes(D.e[i][1])&&+v.d.slice(0,4)>=P0),zn=n=>{const k=D.e.findIndex(e=>e[1]===n);return k<0?(D.ev.names[n]||mouNames[n]||n):nm(k)};
const drawMou=mou({$,el,add,go,zn,sel:()=>D.e[sel][1],tw:D.e[D.tw][1]});
const TP=D.ev.themes;
graph({$,el,add,go,zn,ev:EV,eco:D.e.map(e=>e[1]),themes:D.ev.themes});
function events(){const i=sel,en=D.e[i][1],L0=wide?EV.filter(v=>+v.d.slice(0,4)>=P0):evOf(i),has=(v,t)=>(v.tp||[]).includes(t),L=thm?L0.filter(v=>has(v,thm)):L0,B=$("evsec"),hd=add(el("div","head"),el("div")),gap=wide?"":D.ev.gaps[en];
 const btn=(x,on,f,c)=>{const b=el("button",c||"",x);b.type="button";b.setAttribute("aria-pressed",on);b.onclick=f;return b},seg=el("div","seg"),chips=el("div","chips");
 seg.setAttribute("role","group");seg.setAttribute("aria-label","範圍");chips.setAttribute("role","group");chips.setAttribute("aria-label","主題");
 add(seg,btn(nm(i),!wide,()=>{wide=false;events()}),btn("全部 21 個",wide,()=>{wide=true;events()}));hd.append(seg);
 add(chips,btn(`全部主題 ${L0.length}`,!thm,()=>{thm="";events()}),...TP.map(t=>[t,L0.filter(v=>has(v,t)).length]).filter(([t,n])=>n||t===thm).map(([t,n])=>btn(`${t} ${n}`,t===thm,()=>{thm=t===thm?"":t;events()})));
 add(hd.firstChild,el("h2","",`${wide?"21 個經濟體":nm(i)}的${thm||"會談、協議與政策"}${thm?"事件":""}`),el("p","sub",`勞動與技能領域共 ${L.length} 筆，2016 年起，部長級以上會談與重大修法為主；2025 年 7 月起的越南與自動整理的事件另收副部長級。`),...(gap?[el("p","sub","缺口："+gap)]:[]));
 if(!L.length){B.replaceChildren(hd,chips,el("p","","這段期間沒有收錄。"));return}
 const y0=Math.max(2016,P0),t0=y0*12,t1=YN*12+11,ps=d=>{const[y,m,q]=d.split("-").map(Number);return((y*12+m-1-t0)+((q||15)-1)/31)/(t1-t0+1)*100},N=["會談","協議","法規與政策"],tl=el("div");
 N.forEach((n,k)=>{const tr=el("div","trk"),q=L.filter(v=>v.k===k),put=[];q.forEach(v=>{const x=ps(v.d),h=put.filter(p=>Math.abs(p-x)<1.7).length;put.push(x);const a=el("a",v.st==="草案審議"?"open":"");go(a,v.u);a.style.left=x+"%";a.style.bottom=4+Math.min(h,3)*13+"px";a.title=`${v.d} ${v.t}`;a.setAttribute("aria-label",a.title);tr.append(a)});tl.append(add(el("div","lane"),el("span","",`${n} ${q.length}`),tr))});
 const tk=el("div","tick");for(let y=y0;y<=YN;y+=y0<2020?2:1){const s=el("span","n",y);s.style.left=ps(y+"-01-01")+"%";tk.append(s)}tl.append(add(el("div","lane"),el("span"),tk),el("p","sub","實心：已舉行、簽署、通過或生效。空心：草案。點圓點看原始網頁。"));
 const g=el("div","evs");N.forEach((n,k)=>{const q=L.filter(v=>v.k===k),b=el("div"),u=el("ul","cases");q.forEach((v,x)=>{const w=el("p"),a=el("a","",v.t);go(a,v.u);w.append(a);const o=v.a.filter(z=>wide||z!==en).map(zn).join("、"),li=add(el("li"),el("p","sub n",v.d.replaceAll("-","/")),w,el("p","",v.s),el("p","sub",[o,v.lv,(v.fm||[]).join("、"),v.st,"來源："+v.src,v.auto?"自動整理":""].filter(Boolean).join("・")),(v.tp||[]).length?add(el("div","tags small"),...v.tp.map(t=>el("span","",t))):"");li.hidden=x>=LIM;u.append(li)});add(b,el("h3","",n),q.length?u:el("p","sub","沒有收錄"));
  if(q.length>LIM){const m=el("button","more-btn",`再看 ${q.length-LIM} 筆`);m.type="button";m.onclick=()=>{u.querySelectorAll("li").forEach(l=>l.hidden=false);m.remove()};b.append(m)}g.append(b)});
 B.replaceChildren(hd,chips,tl,g)}
function svg(t,a,...k){const n=document.createElementNS("http://www.w3.org/2000/svg",t);for(const x in a)n.setAttribute(x,a[x]);n.append(...k);return n}
function net(){const s=sel,W=600,H=520,cx=W/2,cy=H/2,R=178,o=D.e.map((_,i)=>i).filter(i=>i!==s),mxs=Math.max(5,...o.map(i=>mode==="ev"?EV.filter(v=>v.k<2&&v.a.includes(D.e[i][1])&&v.a.includes(D.e[s][1])).length:Math.max(M[i][s],M[s][i])));
 $("net-h").textContent=`${nm(s)}和誰互動`;$("m-co").setAttribute("aria-pressed",mode==="co");$("m-ev").setAttribute("aria-pressed",mode==="ev");
 const E2=mode==="ev"?evOf(s).filter(v=>v.k<2):[],ec=i=>E2.filter(v=>v.a.includes(D.e[i][1])).length;$("net-s").textContent=mode==="ev"?"線越粗，共同參加的會談與協議越多，含多邊場合。點外圈的名字可以換一個經濟體。":"線越粗，案數越多。點外圈的名字可以換一個經濟體。";
 const v=svg("svg",{viewBox:`50 20 500 480`,role:"img","aria-label":`${nm(s)}與其他經濟體的聯署往來`}),ln=svg("g",{}),nd=svg("g",{});
 o.forEach((i,k)=>{const a=-Math.PI/2+k*2*Math.PI/o.length,x=cx+R*Math.cos(a),y=cy+R*Math.sin(a),out=mode==="ev"?ec(i):M[i][s],inn=mode==="ev"?0:M[s][i],px=-Math.sin(a),py=Math.cos(a);
  [[out,"--mark",1,mode==="ev"?`${nm(s)}與${nm(i)}：${out} 筆會談或協議`:`${nm(s)}聯署${nm(i)}的案：${out} 案`],[inn,"--alt",-1,`${nm(i)}聯署${nm(s)}的案：${inn} 案`]].forEach(([n,c,d,t])=>{if(!n)return;const w=1.5+n/mxs*11,b=22*d;
   ln.append(svg("path",{d:`M${cx} ${cy}Q${(cx+x)/2+px*b} ${(cy+y)/2+py*b} ${x} ${y}`,fill:"none",stroke:`var(${c})`,"stroke-width":w,"stroke-linecap":"round","stroke-opacity":.72},svg("title",{},t)))});
  const act=out+inn,lx=cx+(R+15)*Math.cos(a),ly=cy+(R+15)*Math.sin(a),an=Math.abs(Math.cos(a))<.16?"middle":Math.cos(a)>0?"start":"end";
  const g=svg("g",{class:"nd"},svg("circle",{cx:x,cy:y,r:16,fill:"transparent"}),svg("circle",{cx:x,cy:y,r:act?6:4,fill:act?"var(--ink)":"var(--track)",stroke:"var(--bg)","stroke-width":2}),svg("text",{x:lx,y:ly+5+(an==="middle"?(Math.sin(a)>0?6:-5):0),"text-anchor":an,class:act?"":"off"},nm(i)));g.onclick=()=>pick(i);nd.append(g)});
 const len=nm(s).length*16+28;v.append(ln,nd,svg("rect",{x:cx-len/2,y:cy-17,width:len,height:34,rx:4,fill:"var(--card)",stroke:"var(--mark)","stroke-width":1.5}),svg("text",{x:cx,y:cy+5.5,"text-anchor":"middle",class:"me"},nm(s)));$("ring").replaceChildren(v);
 const box=(ttl,c,rows,den,no)=>{const b=el("div"),h=el("h3"),q=el("i","key"),u=el("ul","rk");q.style.background=`var(${c})`;add(h,q,ttl);const l=rows.filter(x=>x[1]).sort((a,b)=>b[1]-a[1]||a[0]-b[0]),mx=l.length?l[0][1]:1;
  l.slice(0,6).forEach(([i,n])=>{const g=el("span","bar"),f=el("i");f.style.width=n/mx*100+"%";f.style.background=`var(${c})`;g.append(f);u.append(add(el("li"),el("span","",nm(i)),g,el("span","n",`${n}／${den(i)} 案`)))});
  return add(b,h,l.length?u:el("p","sub",no),l.length>6?el("p","sub",`另有 ${l.length-6} 個經濟體`):"")};
 if(mode==="ev"){const T={},B2={};E2.forEach(v=>v.a.forEach(n=>{if(n!==D.e[s][1]){T[n]=(T[n]||0)+1;if(v.k===1||(v.fm||[]).includes("雙邊"))if(v.a.length===2)B2[n]=(B2[n]||0)+1}}));const l=Object.entries(T).sort((a,b)=>b[1]-a[1]),b=el("div"),u=el("ul","rk"),q=el("i","key"),h=el("h3");q.style.background="var(--mark)";add(h,q,`${nm(s)}的會談與協議對象`);l.slice(0,10).forEach(([n,c])=>{const g=el("span","bar"),f=el("i");f.style.width=c/l[0][1]*100+"%";g.append(f);u.append(add(el("li"),el("span","",zn(n)),g,el("span","n",B2[n]&&B2[n]<c?`${c} 筆（雙邊 ${B2[n]}）`:c+" 筆")))});add(b,h,l.length?u:el("p","sub","這段期間沒有收錄"),l.length>10?el("p","sub",`另有 ${l.length-10} 個對象`):"");$("lists").replaceChildren(b,el("p","sub","含非 APEC 國家與國際組織。內容列在下方。"));return}
 $("lists").replaceChildren(box(`${nm(s)}聯署過誰的案`,"--mark",o.map(i=>[i,M[i][s]]),i=>NP[i],PL[P0]+"沒有聯署別人的案"),box(`誰聯署過${nm(s)}的案`,"--alt",o.map(i=>[i,M[s][i]]),()=>NP[s],NP[s]?"提案沒有其他經濟體聯署":PL[P0]+"沒有提案"),el("p","sub","右邊數字是「聯署案數／提案方的總案數」"))}
function mat(){const mx=Math.max(...M.flat()),T=$("mx"),h=el("tr");h.append(el("td","self"));D.e.forEach((_,i)=>h.append(el("th",i===sel?"on":"",nm(i))));const hd=add(el("thead"),h),bd=el("tbody");
 D.e.map((_,i)=>i).filter(i=>NP[i]).sort((a,b)=>NP[b]-NP[a]||a-b).forEach(p=>{const r=add(el("tr"),el("th",p===sel?"on":"",`${nm(p)}（${NP[p]}）`));D.e.forEach((_,q)=>{const n=M[p][q],c=el("td",p===q?"self":"",p===q?"–":n||"");if(p!==q){if(n)c.style.background=`color-mix(in srgb,var(--mark) ${8+n/mx*52}%,var(--card))`;c.title=`${nm(p)}提 ${NP[p]} 案，${nm(q)}聯署 ${n} 案`;c.onclick=()=>pick(q)}r.append(c)});bd.append(r)});T.replaceChildren(hd,bd);
 const z=D.e.map((_,i)=>i).filter(i=>!NP[i]).map(nm);$("none").textContent=z.length?`${PL[P0]}沒有提案的不列橫列：${z.join("、")}。`:""}
function pick(i){sel=i;wide=false;document.querySelectorAll(".tile").forEach(t=>t.setAttribute("aria-pressed",+t.dataset.i===i));panel();net();mat();events();drawMou()}
$("m-co").onclick=()=>{mode="co";net()};$("m-ev").onclick=()=>{mode="ev";net()};
period(2022);
