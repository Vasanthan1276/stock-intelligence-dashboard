'use strict';
const sector=document.querySelector('#sector'), sort=document.querySelector('#sort'), quality=document.querySelector('#quality'), body=document.querySelector('#candidates'), rows=Array.from(body.rows);
function apply(){
 const arranged=rows.slice();if(sort.value)arranged.sort((a,b)=>Number(b.dataset[sort.value])-Number(a.dataset[sort.value]));
 let visible=0;for(const row of arranged){row.hidden=(sector.value!==''&&row.dataset.sector!==sector.value)||(quality.checked&&Number(row.dataset.quality)<70);if(!row.hidden)visible++;body.append(row);}
 document.querySelector('#count').textContent=visible+' of '+rows.length+' candidates';
}
[sector,sort,quality].forEach(e=>e.addEventListener('change',apply));
const capital=document.querySelector('#capital'), rate=document.querySelector('#yield'), formatter=new Intl.NumberFormat('en-SG',{style:'currency',currency:'SGD'});
function recalc(){const a=capital.valueAsNumber,b=rate.valueAsNumber;const ok=Number.isFinite(a)&&Number.isFinite(b)&&a>=0&&b>=0&&b<=100&&Number.isFinite(a*b);const annual=a*b/100;document.querySelector('#year').textContent=ok?formatter.format(annual):'—';document.querySelector('#month').textContent=ok?formatter.format(annual/12):'—';}
[capital,rate].forEach(e=>e.addEventListener('input',recalc));
const stamp=document.querySelector('#freshness'), age=(Date.now()-Date.parse(stamp.dataset.asof))/3600000;if(!Number.isFinite(age)||age<0||age>72)stamp.textContent='Saved stock scan may be stale or invalid. Verify current market data and independently check the dated research before use.';
