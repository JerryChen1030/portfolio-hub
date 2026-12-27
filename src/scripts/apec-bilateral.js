// /apec/bilateral/ 的互動：會談、協議、法規與勞務備忘錄。資料隨程式打包，不連外；連結只接受 https。
import cosponsor from "../data/apec-cosponsor.json";
import events_ from "../data/feed-events.json";
import pacts_ from "../data/apec-mou.json";
import { mou, mouNames } from "./apec-mou.js";
import { relation, shape } from "./apec-charts.js";
const D={e:cosponsor.e,tw:cosponsor.tw,ev:events_},YN=Math.max(2026,...events_.events.map(v=>+v.d.slice(0,4)),+new Date().toLocaleDateString("en-CA",{timeZone:"Asia/Taipei"}).slice(0,4));
const go=(a,u)=>{if(u.startsWith("https://"))a.href=u};
const $=i=>document.getElementById(i),el=(t,c,x)=>{const n=document.createElement(t);if(c)n.className=c;if(x!=null)n.textContent=x;return n},add=(p,...k)=>(p.append(...k),p);
const P0=2016,LIM=6;let sel=cosponsor.vn,thm="",wide=true;
const nm=i=>D.e[i][0];
const EV=D.ev.events,evOf=i=>EV.filter(v=>v.a.includes(D.e[i][1])&&+v.d.slice(0,4)>=P0),zn=n=>{const k=D.e.findIndex(e=>e[1]===n);return k<0?(D.ev.names[n]||mouNames[n]||n):nm(k)};
const drawMou=mou({$,el,add,go,zn,sel:()=>D.e[sel][1],tw:D.e[D.tw][1]});
const TP=D.ev.themes;
function events(){const i=sel,en=D.e[i][1],L0=wide?EV.filter(v=>+v.d.slice(0,4)>=P0):evOf(i),has=(v,t)=>(v.tp||[]).includes(t),L=thm?L0.filter(v=>has(v,thm)):L0,B=$("evsec"),hd=add(el("div","head"),el("div")),gap=wide?"":D.ev.gaps[en];
 const btn=(x,on,f,c)=>{const b=el("button",c||"",x);b.type="button";b.setAttribute("aria-pressed",on);b.onclick=f;return b},chips=el("div","chips");
 chips.setAttribute("role","group");chips.setAttribute("aria-label","主題");
 
 add(chips,btn(`全部主題 ${L0.length}`,!thm,()=>{thm="";events()}),...TP.map(t=>[t,L0.filter(v=>has(v,t)).length]).filter(([t,n])=>n||t===thm).map(([t,n])=>btn(`${t} ${n}`,t===thm,()=>{thm=t===thm?"":t;events()})));
 add(hd.firstChild,el("h2","",`${wide?"21 個經濟體":nm(i)}的${thm||"會談、協議與政策"}${thm?"事件":""}`),el("p","sub",`勞動與技能領域共 ${L.length} 筆，2016 年起，部長級以上會談與重大修法為主；2025 年 7 月起的越南與自動整理的事件另收副部長級。`),...(gap?[el("p","sub","缺口："+gap)]:[]));
 if(!L.length){B.replaceChildren(hd,chips,el("p","","這段期間沒有收錄。"));return}
 const y0=Math.max(2016,P0),t0=y0*12,t1=YN*12+11,ps=d=>{const[y,m,q]=d.split("-").map(Number);return((y*12+m-1-t0)+((q||15)-1)/31)/(t1-t0+1)*100},N=["會談","協議","法規與政策"],tl=el("div");
 N.forEach((n,k)=>{const tr=el("div","trk"),q=L.filter(v=>v.k===k),put=[];q.forEach(v=>{const x=ps(v.d),h=put.filter(p=>Math.abs(p-x)<1.7).length;put.push(x);const a=el("a",v.st==="草案審議"?"open":"");go(a,v.u);a.style.left=x+"%";a.style.bottom=4+Math.min(h,3)*13+"px";a.title=`${v.d} ${v.t}`;a.setAttribute("aria-label",a.title);tr.append(a)});tl.append(add(el("div","lane"),el("span","",`${n} ${q.length}`),tr))});
 const tk=el("div","tick");for(let y=y0;y<=YN;y+=y0<2020?2:1){const s=el("span","n",y);s.style.left=ps(y+"-01-01")+"%";tk.append(s)}tl.append(add(el("div","lane"),el("span"),tk),el("p","sub","實心：已舉行、簽署、通過或生效。空心：草案。點圓點看原始網頁。"));
 const g=el("div","evs");N.forEach((n,k)=>{const q=L.filter(v=>v.k===k),b=el("div"),u=el("ul","cases");q.forEach((v,x)=>{const w=el("p"),a=el("a","",v.t);go(a,v.u);w.append(a);const o=v.a.filter(z=>wide||z!==en).map(zn).join("、"),li=add(el("li"),el("p","sub n",v.d.replaceAll("-","/")),w,el("p","",v.s),el("p","sub",[o,v.lv,(v.fm||[]).join("、"),v.st,"來源："+v.src,v.auto?"自動整理":""].filter(Boolean).join("・")),(v.tp||[]).length?add(el("div","tags small"),...v.tp.map(t=>el("span","",t))):"");li.hidden=x>=LIM;u.append(li)});add(b,el("h3","",n),q.length?u:el("p","sub","沒有收錄"));
  if(q.length>LIM){const m=el("button","more-btn",`再看 ${q.length-LIM} 筆`);m.type="button";m.onclick=()=>{u.querySelectorAll("li").forEach(l=>l.hidden=false);m.remove()};b.append(m)}g.append(b)});
 B.replaceChildren(hd,chips,tl,g)}
const S=$("eco");{const o=el("option","","全部 21 個");o.value="";S.append(o)}D.e.forEach((e,i)=>{const o=el("option","",e[0]);o.value=i;S.append(o)});S.onchange=()=>{wide=S.value==="";if(!wide)sel=+S.value;events();drawMou()};
events();drawMou();
{const d={eco:D.e,names:{...D.ev.names,...mouNames},themes:TP,events:shape.events(EV),pacts:shape.pacts(pacts_.pacts)};relation("web",true,d);relation("nations",false,d)}
