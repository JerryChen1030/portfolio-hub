// /apec/projects/：查 APEC 案件。資料另外下載，條件寫進網址，可以轉傳。
import{flow,shape}from"./apec-charts.js";
import{counts,proposalText,cosignText,coverage}from"../lib/apec-counts.js";
const $=i=>document.getElementById(i),el=(t,c,x)=>{const n=document.createElement(t);if(c)n.className=c;if(x!=null)n.textContent=x;return n};
const ST=["未獲原則核定","已獲原則核定","執行中","已完成","已撤案","核定後撤銷","狀態未載明"],NET=["","CBN","LSPN","EDNET","跨分組"],K=["q","i","fo","e","r","s","y"],DEF={y:"2022"},STEP=30;
const D=(await import("../data/apec-cases.json")).default,IS=[...$("i").options].slice(1).map(o=>o.textContent);
const col=r=>r[1]===0?`n${r[9]}`:r[1]<10?`f${r[1]}`:"fx",text=D.c.map(r=>`${r[2]} ${r[3]} ${r[4]}`.toLowerCase());
let shown=STEP;
function hits(){const v=Object.fromEntries(K.map(k=>[k,$(k).value])),w=v.q.trim().toLowerCase().split(/\s+/).filter(Boolean),e=v.e===""?-1:+v.e;
 return D.c.filter((r,n)=>w.every(x=>text[n].includes(x))&&(!v.i||r[8].includes(+v.i))&&(!v.fo||(v.fo==="h"?r[1]===0:col(r)===v.fo))&&(e<0||(v.r!=="c"&&r[5].includes(e))||(v.r!=="p"&&r[6].includes(e)))&&(v.s===""||r[7]===+v.s)&&(!v.y||r[0]>=+v.y))}
function row(r){const li=el("li"),b=el("div"),a=el("a","",r[4]),names=x=>x.map(i=>D.e[i]).join("、");
 a.href=`https://pdb.apec.org/Lists/${r[14][0]==="p"?"Proposals":"Concept%20Notes"}/DispForm.aspx?ID=${r[14].slice(1)}`;
 const en=el("p","",r[3]);en.lang="en";
 const money=r[13]?"自籌":r[12]?`APEC 經費 ${r[12].toLocaleString("en-US")} 美元`:"",when=r[10]||r[11]?`預計 ${r[10]||"未載明"}～${r[11]||"未載明"}${r[10]&&r[11]&&r[10]>r[11]?"（官方頁原文如此，前後顛倒）":""}`:"";
 b.append(a,en,el("p","",[D.f[r[1]][0]+(r[9]?`（${NET[r[9]]}）`:""),r[2],r[8].map(i=>IS[i-1]).join("、")||(r[0]>=2022?"不屬於十類議題":""),when,money].filter(Boolean).join("・")),el("p","",`提案：${names(r[5])||"未載明"}${r[6].length?`・聯署：${names(r[6])}`:""}`));
 li.append(el("b","",r[0]),b,el("span","st"+(r[7]===2||r[7]===1?" on":""),ST[r[7]]));return li}
// 選了經濟體就列它的提案數、聯署數；只跟年份走，和經濟體頁同一個算法。
function ecoLine(){const e=$("e").value,y=+$("y").value||2006,B=$("eco-n");B.hidden=e==="";if(e==="")return;const n=counts(D.c,+e,y);B.textContent=`${D.e[+e]}，${y} 年起：${proposalText(n)}；${cosignText(n)}。${coverage(y)?coverage(y)+"。":""}這兩個數字只跟年份走。`}
function draw(push=true){const h=hits(),fo=$("fo").value,cov=fo==="h"||fo[0]==="n"?"":coverage(+$("y").value||2006);ecoLine();$("list").replaceChildren(...h.slice(0,shown).map(row));$("more").hidden=h.length<=shown;
 $("n").textContent=h.length?`共 ${h.length} 件${h.length>shown?`，先列 ${shown} 件`:""}${cov?`（${cov}）`:""}`:"沒有符合的案件，請放寬條件。";
 document.querySelectorAll("#mx button").forEach(b=>b.setAttribute("aria-pressed",b.dataset.i===$("i").value&&b.dataset.f===$("fo").value&&$("y").value==="2022"));
 if(push){const p=new URLSearchParams();K.forEach(k=>{const v=$(k).value;if(v!==(DEF[k]||""))p.set(k,v||"all")});history.replaceState(null,"",p.size?`?${p}`:location.pathname)}}
new URLSearchParams(location.search).forEach((v,k)=>{if(K.includes(k)){$(k).value=v==="all"?"":v;if($(k).value==="undefined"||$(k).selectedIndex===-1)$(k).value=DEF[k]||""}});
$("f").addEventListener("submit",e=>e.preventDefault());$("f").addEventListener("input",()=>{shown=STEP;draw()});
$("f").addEventListener("reset",()=>setTimeout(()=>{shown=STEP;draw()}));
$("more").onclick=()=>{shown+=STEP;draw(false)};
document.querySelectorAll("#mx button").forEach(b=>b.onclick=()=>{$("f").reset();$("i").value=b.dataset.i;$("fo").value=b.dataset.f;shown=STEP;setTimeout(()=>{draw();$("cases").scrollIntoView({behavior:matchMedia("(prefers-reduced-motion:reduce)").matches?"auto":"smooth"})})});
draw(false);
flow({eco:D.e,forums:D.f,issues:IS,cases:shape.cases(D.c)});
