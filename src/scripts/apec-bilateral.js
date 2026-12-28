// /apec/bilateral/ 的互動：經濟體往來圖、會談、協議、法規與勞務備忘錄、經濟體／國家／組織關係圖。資料隨程式打包，不連外；連結只接受 https。
import events_ from "../data/feed-events.json";
import pacts_ from "../data/apec-mou.json";
import { mou, mouNames } from "./apec-mou.js";
import { relation } from "./apec-charts.js";
import { tieMatrix } from "./apec-matrix.js";
import { tieDocs } from "../lib/apec-ties.js";
import { overlaps, rangeText, sortItems } from "../lib/daterange.js";
import { timeRange } from "./time-range.js";
import { pageOf } from "../lib/apec-slugs.js";
import { byTouch, tuck } from "./apec-more.js";
// 只需要經濟體名稱，由頁面帶進來，不為此載入整份案件資料。
const [zh,en]=JSON.parse(document.getElementById("eco").dataset.names);
const D={e:zh.map((n,i)=>[n,en[i]]),ev:events_},YN=Math.max(2026,...events_.events.map(v=>+v.d.slice(0,4)),+new Date().toLocaleDateString("en-CA",{timeZone:"Asia/Taipei"}).slice(0,4));
const go=(a,u)=>{if(u.startsWith("https://"))a.href=u};
const $=i=>document.getElementById(i),el=(t,c,x)=>{const n=document.createElement(t);if(c)n.className=c;if(x!=null)n.textContent=x;return n},add=(p,...k)=>(p.append(...k),p);
const P0=2016,LIM=3;// 每一類先列 3 筆，其餘按「再看」。會談與協議預設不列副部長級與司局級，讓各經濟體口徑一致。法規不分層級。
let sel=-1,thm="",wide=true,low=false;const LOW=v=>v.k<2&&["副部長級","司局級"].includes(v.lv);
const nm=i=>D.e[i][0];
const EV=D.ev.events,evOf=i=>EV.filter(v=>v.a.includes(D.e[i][1])&&+v.d.slice(0,4)>=P0),zn=n=>{const k=D.e.findIndex(e=>e[1]===n);return k<0?(D.ev.names[n]||mouNames[n]||n):nm(k)};
const tr=timeRange(()=>{events();drawMou(false);keep()});
// 方法頁與橋接連結帶進來的條件：th 主題、lv=all 全部層級、mc 備忘錄類別
const asked=new URLSearchParams(location.search);let cat=asked.get("mc")||"";if(!pacts_.pacts.some(p=>(p.c||[]).includes(cat)))cat="";
const drawMou=mou({$,el,add,go,zn,tr,sel:()=>sel<0?null:D.e[sel][1],cat:()=>cat,dropCat:()=>{cat="";keep()}});
const TP=D.ev.themes;if(TP.includes(asked.get("th")))thm=asked.get("th");if(asked.get("lv")==="all")low=true;
function events(){const i=sel,en=wide?"":D.e[i][1],every=wide?EV.filter(v=>+v.d.slice(0,4)>=P0):evOf(i),A0=every.filter(v=>tr.match(v.d)),has=(v,t)=>(v.tp||[]).includes(t),L0=low?A0:A0.filter(v=>!LOW(v)),more=A0.filter(v=>LOW(v)&&(!thm||has(v,thm))).length,L=sortItems(thm?L0.filter(v=>has(v,thm)):L0,tr.sort(),v=>v.d),line=every.filter(v=>(low||!LOW(v))&&(!thm||has(v,thm))),R=tr.range(),B=$("evsec"),hd=add(el("div","head"),el("div")),gap=wide?"":D.ev.gaps[en];
 const btn=(x,on,f,c)=>{const b=el("button",c||"",x);b.type="button";b.setAttribute("aria-pressed",on);b.onclick=f;return b},chips=el("div","chips");
 chips.setAttribute("role","group");chips.setAttribute("aria-label","主題");
 const lv=add(el("div","seg lv"),...[["部長級以上",false],[`全部層級（多 ${more} 筆）`,true]].map(([x,v])=>btn(x,low===v,()=>{low=v;events();keep();document.querySelector('#evsec .lv [aria-pressed="true"]').focus()})));lv.setAttribute("role","group");lv.setAttribute("aria-label","會談與協議的層級");hd.append(lv);
 add(chips,btn(`全部主題 ${L0.length}`,!thm,()=>{thm="";events();keep()}),...TP.map(t=>[t,L0.filter(v=>has(v,t)).length]).filter(([t,n])=>n||t===thm).map(([t,n])=>btn(`${t} ${n}`,t===thm,()=>{thm=t===thm?"":t;events();keep()})));
 // 標題照目前清單寫結論；沒有資料或並列時只寫範圍
 const by=["會談","協議","法規與政策"].map((n,k)=>[n,L.filter(v=>v.k===k).length]).sort((a,b)=>b[1]-a[1]),lead=by[0][1]>by[1][1]?`：收錄的 ${L.length} 筆（${low?"全部層級":"部長級以上"}）裡，${by[0][0]}最多（${by[0][1]} 筆）`:"";
 add(hd.firstChild,el("h2","",`${wide?"21 個經濟體":nm(i)}的${thm||"會談、協議與政策"}${thm?"事件":""}${lead}`),el("p","sub",`勞動與技能領域共 ${L.length} 筆，${tr.own()?`${rangeText(R)}（收錄從 2016 年起）`:"2016 年起"}。會談與協議${low?"列出所有層級":"不含副部長級與司局級"}；法規以重大修法為主。`),...(gap?[el("p","sub","已知缺口："+gap)]:[]));
 tr.note(L.map(v=>v.d));
 if(!line.length){B.replaceChildren(hd,chips,el("p","","這段期間沒有收錄，不代表沒有發生。"));return}
 const y0=Math.max(2016,P0),t0=y0*12,t1=YN*12+11,ps=d=>{const[y,m,q]=d.split("-").map(Number);return((y*12+m-1-t0)+((q||15)-1)/31)/(t1-t0+1)*100},N=["會談","協議","法規與政策"],tl=el("div");
 N.forEach((n,k)=>{const tr=el("div","trk"),q=line.filter(v=>v.k===k),put=[];q.forEach(v=>{const x=ps(v.d),h=put.filter(p=>Math.abs(p-x)<1.7).length;put.push(x);const a=el("a",v.st==="草案審議"?"open":"");go(a,v.u);a.style.left=x+"%";a.style.bottom=4+Math.min(h,3)*13+"px";a.title=`${v.d} ${v.t}`;a.setAttribute("aria-label",a.title);tr.append(a)});
  // 圓點小、又常疊在一起，手指很難點準：碰到這一帶就把附近幾筆列在下面，滑鼠與鍵盤照舊直接開
  const near=el("ul","near");near.hidden=true;near.setAttribute("aria-live","polite");
  tr.onclick=e=>{if(!byTouch(e))return;e.preventDefault();const by=[...tr.children].map(a=>{const r=a.getBoundingClientRect();return[Math.hypot(r.left+r.width/2-e.clientX,r.top+r.height/2-e.clientY),a]}).filter(([d])=>d<=26).sort((a,b)=>a[0]-b[0]).slice(0,8);
   near.replaceChildren(...by.map(([,o])=>{const a=el("a","",o.title);go(a,o.href);return add(el("li"),a)}));near.hidden=!by.length};
  tl.append(add(el("div","lane"),el("span","",`${n} ${q.length}`),tr),near)});
 const tk=el("div","tick");for(let y=y0;y<=YN;y+=y0<2020?2:1){const s=el("span","n",y);s.style.left=ps(y+"-01-01")+"%";tk.append(s)}tl.append(add(el("div","lane years"),el("span"),tk),el("p","sub","時間軸固定是 2016 年起的全部期間，不跟時間段改變。實心：已舉行、簽署、通過或生效。空心：草案。點圓點看原始網頁；用手指點，會在下面列出附近幾筆。"));
 const g=el("div","evs");N.forEach((n,k)=>{const q=L.filter(v=>v.k===k),b=el("div"),u=el("ul","cases");q.forEach(v=>{const w=el("p"),a=el("a","",v.t);go(a,v.u);w.append(a);const o=v.a.filter(z=>wide||z!==en).map(zn).join("、"),li=add(el("li"),el("p","sub n",v.d.replaceAll("-","/")),w,el("p","",v.s),...(v.m?[add(el("p","sub","另見："),...v.m.flatMap((m,j)=>{const b=el("a","",new URL(m).hostname.replace(/^www\./,""));go(b,m);return j?["、",b]:[b]}))]:[]),el("p","sub",[o,v.lv||(k<2?"層級未載明":""),(v.fm||[]).join("、"),v.st,"來源："+v.src,v.auto?"自動整理":""].filter(Boolean).join("・")),(v.tp||[]).length?add(el("div","tags small"),...v.tp.map(t=>el("span","",t))):"");u.append(li)});add(b,el("h3","",n),q.length?u:el("p","sub","沒有收錄"));
  if(q.length>LIM){const m=el("button","more-btn",`再看 ${q.length-LIM} 筆`);m.type="button";tuck([...u.children],LIM,m);b.append(m)}
  // 選了經濟體：它的專頁列全部層級、全部期間，不受這一頁的篩選影響
  if(!wide){const a=el("a","",`到${nm(i)}專頁看完整清單`);a.href=`${pageOf(en)}#talks`;b.append(add(el("p","full"),a))}g.append(b)});
 B.replaceChildren(hd,chips,tl,g)}
const S=$("eco");const own=()=>{const a=$("eco-page");a.hidden=sel<0;if(sel>=0)a.href=pageOf(D.e[sel][1])};{const o=el("option","","全部 21 個");o.value="";S.append(o)}D.e.forEach((e,i)=>{const o=el("option","",e[0]);o.value=i;S.append(o)});const keep=()=>{const p=new URLSearchParams();if(!wide)p.set("e",sel);if(thm)p.set("th",thm);if(low)p.set("lv","all");if(cat)p.set("mc",cat);tr.params(p);history.replaceState(null,"",p.size?`?${p}`:location.pathname)};
const pickEco=()=>{wide=S.value==="";sel=wide?-1:+S.value;events();drawMou(true);own();keep()};S.onchange=pickEco;
{const e=new URLSearchParams(location.search).get("e");if(e!==null&&/^\d+$/.test(e)&&D.e[e]){S.value=e;wide=false;sel=+e}}
events();drawMou(true);own();
// 清單是程式畫出來的，畫完再捲到連結指的那一段
if((asked.get("th")||cat)&&location.hash)document.getElementById(location.hash.slice(1))?.scrollIntoView();
{const docs=tieDocs({events:EV,pacts:pacts_.pacts});tieMatrix({zh,en,docs});relation("nations",{eco:D.e,names:{...D.ev.names,...mouNames},themes:TP,docs})}
