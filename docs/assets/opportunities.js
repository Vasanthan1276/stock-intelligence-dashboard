'use strict';
(() => {
 const byId = id => document.getElementById(id);
 const sector=byId('sector'),sort=byId('sort'),quality=byId('quality'),body=byId('candidates');
 if(!body||!sector||!sort||!quality)return;
 const search=byId('opportunity-search'),rating=byId('opportunity-rating'),rows=Array.from(body.rows);
 function apply(){
  const arranged=rows.slice(),q=(search?.value||'').trim().toLowerCase();
  if(sort.value==='ticker')arranged.sort((a,b)=>(a.dataset.ticker||'').localeCompare(b.dataset.ticker||''));
  else if(sort.value)arranged.sort((a,b)=>Number(b.dataset[sort.value])-Number(a.dataset[sort.value]));
  let visible=0;
  for(const row of arranged){
   row.hidden=(sector.value!==''&&row.dataset.sector!==sector.value)||(quality.checked&&Number(row.dataset.quality)<70)||(q&&!((row.dataset.search||row.textContent).toLowerCase().includes(q)))||(rating?.value&&row.dataset.rating!==rating.value);
   if(!row.hidden)visible++;body.append(row);
  }
  byId('count').textContent=visible+' of '+rows.length+' candidates';
  const empty=byId('opportunity-empty');if(empty)empty.hidden=visible!==0;
 }
 [sector,sort,quality,rating].filter(Boolean).forEach(e=>e.addEventListener('change',apply));
 if(search)search.addEventListener('input',apply);
 if(byId('opportunity-reset'))byId('opportunity-reset').addEventListener('click',()=>{sector.value='';quality.checked=false;sort.value=sort.dataset.default||'';if(search)search.value='';if(rating)rating.value='';apply();});
 apply();
 const capital=byId('capital'),rate=byId('yield');
 if(capital&&rate){
  const currency=capital.dataset.currency||'SGD';
  const prefix=currency==='USD'?'US$':'S$';
  const formatter=new Intl.NumberFormat('en-SG',{minimumFractionDigits:2,maximumFractionDigits:2});
  function recalc(){const a=capital.valueAsNumber,b=rate.valueAsNumber;const ok=Number.isFinite(a)&&Number.isFinite(b)&&a>=0&&b>=0&&b<=100&&Number.isFinite(a*b);const annual=a*b/100;byId('year').textContent=ok?prefix+formatter.format(annual):'—';byId('month').textContent=ok?prefix+formatter.format(annual/12):'—';}
  [capital,rate].forEach(e=>e.addEventListener('input',recalc));recalc();
 }
 const stamp=byId('freshness');if(stamp){const age=(Date.now()-Date.parse(stamp.dataset.asof))/3600000;if(!Number.isFinite(age)||age<0||age>72)stamp.textContent='Saved stock scan may be stale or invalid. Verify current market data and independently check dated research before use.';}
})();
