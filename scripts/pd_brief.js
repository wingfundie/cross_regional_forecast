(() => {
'use strict';
const $=id=>document.getElementById(id), D=JSON.parse($('evidence').textContent), E=Engine;
const num=Number.isFinite, f=(n,k=1)=>num(n)?n.toLocaleString('en-AU',{minimumFractionDigits:k,maximumFractionDigits:k}):'n/a';
const usd=n=>num(n)?'$'+f(n,2):'n/a', mw=n=>num(n)?(n>0?'+':'')+f(n,Number.isInteger(n)?0:2):'unknown';
const pct=n=>num(n)?f(n*100,1)+'%':'n/a', esc=s=>String(s??'Unavailable').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const day=d=>new Date(d+'T00:00Z').toLocaleDateString('en-AU',{timeZone:'UTC',day:'numeric',month:'short'});
const fmtPair=(a,format)=>[...new Set(a)].map(n=>format(n)).join(' / ');
const sum=xs=>xs.reduce((a,b)=>a+b,0), peak=xs=>xs.reduce((a,b)=>a.base>=b.base?a:b);
const colors=['#344766','#08796d','#c45524','#7958bd'], caseName={A:'A · Repriced',B:'B · Net available'};
const heading=(n,label,title)=>`<div class="section-kicker">0${n} / ${label}</div><h2>${title}</h2>`;
const table=(fields,rows,cls='')=>`<div tabindex="0" class="table-wrap ${cls}"><table><thead><tr>${fields.map(v=>`<th>${v}</th>`).join('')}</tr></thead><tbody>${rows.map(row=>`<tr>${row.map(v=>`<td>${v}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
const choices=(id,label,items,value)=>`<label>${label}<select id="${id}">${items.map(([k,v])=>`<option value="${esc(k)}" ${k==value?'selected':''}>${esc(v)}</option>`).join('')}</select></label>`;
const fig=(title,body,note)=>`<figure><figcaption>${title}</figcaption><div class="chart-scroll">${body}</div><p class="figure-note">${note}</p></figure>`;
const note=text=>`<p class="note">${text}</p>`;
const button=(key,text)=>`<button data-save="${key}">${text} ↓</button>`;
const details=(label,html)=>`<details><summary>${label}</summary>${html}</details>`;
const bands=(name,v)=>[name,usd(v[0]),usd(v[1]),...v.slice(2).map(n=>f(n))];
const gridHead=['Demand test as relief','QLD $/MWh','NSW $/MWh','QNI MW','Directlink MW','VNI MW','PEC MW'];
const labels={raw:'Published PD',history:'Prior days at this end',A_lo:'A · lower MW test',A_hi:'A · higher MW test',B_lo:'B · lower MW test',B_hi:'B · higher MW test',p5:'P5 · native prices'};
let r=1, ref=0, m='B', j=null, cohort='spikeScores', uid='', showAll=true;
const run=D.runs.at(-1), contract=E.quarter(D.day);
const payout=n=>num(n)?'$'+f(n,5):'n/a';
const shortcut=n=>num(n)?n*contract.intervals*0.88/(D.limits[1]-300):null;
function cumulative(values){
  let running=0;
  return values.map(n=>running=num(running)&&num(n)?running+n:null);
}
function scenario(line,amount,idx=r,period=j,delivery=D.day){
  const q=E.evaluate(line,amount,D.limits);
  if(!q)return null;
  const prices=q.bracket.map(v=>line[E.grid.indexOf(v)][idx]);
  return {...q,prices,caps:prices.map(p=>E.quarter(delivery).pd(p,period))};
}
function lookup(x){
  const point=run.points[x.j-1],line=E.curve(point,r),base=point.z[0][r],s=x.scenarios[ref];
  return {...x,point,line,base,s,test:scenario(line,s[m],r,x.j),cross:E.threshold(line,r)};
}
function crossing(t){
  const result=t.already?'Already below':t.test==null?'None through +500':t.bracket.map(mw).join(' to ')+' MW';
  return result+(t.nonmono?' · reversal':'');
}
function legend(names){
  return names.map((a,i)=>`<span class="key"><i style="background:${colors[i]}"></i>${a}</span>`).join('');
}
function plot(xs,series,{strike=false,dots=false,unit='',pick=false,step=false,highlight=-1,domain=null}={}){
  const w=920,h=247,l=79,right=w-25,base=h-37;
  const vals=series.flat().filter(num),hi=domain?.[1]??Math.max(1,...vals,strike?300:0),lo=domain?.[0]??Math.min(0,...vals);
  const X=i=>l+(right-l)*(i+.5)/xs.length,Y=y=>base-(base-18)*(y-lo)/(hi-lo);
  let svg=`<svg viewBox="0 0 ${w} ${h}" class="series" role="img"><rect x="${l}" y="15" width="${right-l}" height="${base-15}" fill="#f3f6fa"/>`;
  for(let n=0;n<=4;n++){
    const v=lo+n*(hi-lo)/4;
    svg+=`<line x1="${l}" x2="${right}" y1="${Y(v)}" y2="${Y(v)}" stroke="white"/><text x="${l-10}" y="${Y(v)+4}" text-anchor="end">${unit}${f(v,step?(hi-lo<1?3:2):hi-lo<5?2:0)}</text>`;
  }
  if(highlight>=0)svg+=`<rect x="${X(highlight)-9}" width="18" y="15" height="${base-15}" fill="#6456c5" opacity=".14"/>`;
  for(const v of (strike?[0,300]:[0]))if(v>=lo&&v<=hi)svg+=`<line x1="${l}" x2="${right}" y1="${Y(v)}" y2="${Y(v)}" stroke="${v?'#bc6226':'#aab8c8'}" stroke-dasharray="${v?'5 3':'0'}"/>`;
  series.forEach((ys,k)=>{
    let path='';
    ys.forEach((v,i)=>{
      if(!num(v))return;
      path+=!i||!num(ys[i-1])?'M'+X(i)+' '+Y(v):step?'H'+X(i)+'V'+Y(v):'L'+X(i)+' '+Y(v);
    });
    if(!dots)svg+=`<path d="${path}" stroke="${colors[k]}" stroke-width="2.1" fill="none"/>`;
    ys.forEach((v,i)=>{
      if(num(v))svg+=`<circle cx="${X(i)+(dots?(k-(series.length-1)/2)*7:0)}" cy="${Y(v)}" r="${dots?4.5:2.6}" fill="${colors[k]}"/>`;
    });
  });
  xs.forEach((x,i)=>{
    if(i%Math.ceil(xs.length/11)===0)svg+=`<text x="${X(i)}" y="${h-14}" text-anchor="middle">${esc(x)}</text>`;
    const tip=[x,...series.map((ys,k)=>num(ys[i])?unit+f(ys[i],step?5:2):'unknown')].join(' · ');
    svg+=`<rect x="${X(i)-(right-l)/xs.length/2}" width="${(right-l)/xs.length}" y="10" height="${h-10}" fill="transparent" ${pick?'data-j="'+(i+1)+'"':''}><title>${esc(tip)}</title></rect>`;
  });
  return svg+'</svg>';
}
function bars(rows){
  const scale=Math.max(1,...rows.map(x=>Math.abs(x[1]||0)));
  return `<div class="bars">${rows.map(([name,v])=>`<div><span>${esc(name)}</span><span class="rail">${num(v)?`<i style="width:${Math.abs(v)*50/scale}%;${v<0?'right:50%;background:#c45524':'left:50%'}"></i>`:''}</span><b>${mw(v)}</b></div>`).join('')}</div>`;
}
function dayPanel(rows,x){
  const cols=rows.map(v=>v.end),rr=x.region.slice(0,3);
  const profiles=D.refs.flatMap((d,i)=>['A','B'].map(c=>{
    const tests=rows.map(v=>scenario(v.line,v.scenarios[i][c],r,v.j));
    const caps=[0,1].map(k=>E.total(tests.map(t=>t.caps[k])));
    return [day(d),caseName[c],...caps.map(payout),...caps.map(n=>payout(shortcut(n))),tests.filter(t=>t.excess).length,
      tests.filter((t,n)=>rows[n].base>300&&t.prices.every(y=>y<300)&&!t.excess).length,
      tests.filter(t=>t.prices.some(y=>y<300)&&t.prices.some(y=>y>=300)).length];
  }));
  const prices=[rows.map(v=>v.base),...[0,1].map(k=>rows.map(v=>v.test.prices[k]))];
  const accruals=prices.map(series=>cumulative(series.map((p,i)=>contract.pd(p,rows[i].j))));
  const mid=rows.map(v=>E.median(v.scenarios.map(s=>s[m])));
  const gridRows=rows.filter(v=>showAll||v.base>300);
  $('day').innerHTML=heading(1,rr+' · '+day(x.s.day)+' offers · '+caseName[m],'What changes through the day?')+
    `<p>A tracks minimum MW repriced from above $300 to below it. B tracks the signed change in available offers below $300. Compare them separately. The historical input is the offer at the sixth five-minute interval.</p>`+
    fig(contract.label+' cap payout added through the day · $/MWh',plot(cols,accruals,{unit:'$',pick:true,highlight:j-1,step:true,domain:[0,Math.max(.01,...accruals.flat())]}),legend(['Raw PD','Lower MW test','Higher MW test'])+'Starts at zero for this trading day. Each step adds the selected half-hour contribution. The final values are '+accruals.map(a=>payout(a.at(-1))).join(' / ')+' per MWh.')+
    fig('PD and neighbouring test prices · $/MWh',plot(cols,prices,{strike:true,unit:'$',pick:true,highlight:j-1}),legend(['Raw PD','Lower MW test','Higher MW test'])+'Click any half-hour. The dashed line marks $300. Overlapping tests can hide one another.')+
    fig('Signed MW by reference day · '+caseName[m],plot(cols,D.refs.map((d,i)=>rows.map(v=>v.scenarios[i][m])),{pick:true,highlight:j-1}),legend(D.refs.map(day))+'Each colour follows one observed day. Negative B means less supply below the strike.')+
    `<h3>Contribution to the quarterly cap payout in $/MWh</h3>`+
    table(['Offers','Case','Lower MW test','Higher MW test','Lower at $0.88','Higher at $0.88','Outside grid','Both below on PD spikes¹','Tests split at $300'],profiles)+
    note('The first two money columns use the calendar quarter. The next two scale a full five-minute spike to $0.88. Each column sums the indicated endpoint over the day. Outside the grid both use the last published test. These are two scenarios, not confidence bounds. ¹ Counts exclude outside-grid shifts.')+
    `<h3>All three replays at each half-hour</h3><div class="actions"><button id="filter">${showAll?'Only PD above $300':'Show all 48'}</button>${button('period','Period CSV') || ''}${button('units','Generator CSV')}</div>`+
    table(['End NEM','PD $/MWh','Raw quarter add',...D.refs.map(day),'Tests to below $300','Median MW¹'],gridRows.map(v=>[
      `<button data-j="${v.j}" class="${v.j===j?'active':''}">${v.end}</button>`,usd(v.base),payout(contract.pd(v.base,v.j)),
      ...v.scenarios.map((s,i)=>{
        const t=scenario(v.line,s[m],r,v.j);
        const u=s.units.filter(u=>u[m]).sort((a,b)=>Math.abs(b[m])-Math.abs(a[m]))[0];
        return `<button class="cell ${v.j===j&&ref===i?'active':''}" data-j="${v.j}" data-ref="${i}"><b>${mw(s[m])} MW</b> · ${fmtPair(t.prices,usd)}<small>Quarter +${fmtPair(t.caps,payout)}</small><small>${t.excess?'Edge, '+mw(t.excess)+' MW unpriced':fmtPair(t.bracket,mw)+' MW tested'}</small><small>${u?esc(u.uid)+' '+mw(u[m]):'No matched movement'}</small></button>`;
      }),crossing(v.cross),mw(mid[v.j-1])]),'ledger')+
    note('Select a date cell for its generators, full curve and drivers. Prices follow MW order. ¹ The synthetic median can switch source day between periods and is excluded from day totals.');
}

function pricesPanel(x){
  const {s,point,base,cross,test,line}=x;
  const matched=x.scenarios.filter(v=>(base>300&&v.driver.pd>300)||(base<300&&v.driver.pd<300));
  const votes=matched.map(v=>scenario(line,v[m]));
  const sameState=matched.length?
    matched.map(v=>day(v.day)+' '+mw(v[m])+' MW').join(' · ')+'. Of these, '+votes.filter(v=>!v.excess&&v.prices.every(p=>p<300)).length+' have both tests below $300, '+votes.filter(v=>!v.excess&&v.prices.every(p=>p>=300)).length+' have both at or above, '+votes.filter(v=>!v.excess&&v.prices.some(p=>p<300)&&v.prices.some(p=>p>=300)).length+' split and '+votes.filter(v=>v.excess).length+' lie outside the grid.':
    'No reference observation matches this period, lead and PD state.';
  const history=D.runs.map((run,i)=>{
    const curve=E.curve(run.points[j-1],r),amount=s.shifts[i]['AB'.indexOf(m)];
    return {curve,issue:run.issue.slice(11,16),q:scenario(curve,amount),fixed:scenario(curve,s.shifts[0]['AB'.indexOf(m)]),amount};
  });
  const turns=[...new Set([0,history.length-2,history.length-1])].filter(i=>i>=0).map(i=>history[i]);
  const compare=x.scenarios.flatMap(a=>['A','B'].map(c=>{
    const t=scenario(line,a[c]);
    return [day(a.day),caseName[c],mw(t.mw),fmtPair(t.bracket,mw),fmtPair(t.prices,usd),fmtPair(t.prices.map(p=>p-base),usd),fmtPair(t.caps,payout),mw(t.excess),a.driver.pd>300?'High':a.driver.pd<300?'Quiet':'At strike'];
  }));
  const scenarios=[['Base',point.z[0]],...['25 · higher demand','26 · lower demand','27 · higher demand','28 · lower demand'].map((v,i)=>[v,point.z[15+i]])];
  const a=E.evaluate(E.curve(point,0),D.rows.find(v=>v.region==='QLD1'&&v.j===j).scenarios[ref][m],D.limits);
  const b=E.evaluate(E.curve(point,1),D.rows.find(v=>v.region==='NSW1'&&v.j===j).scenarios[ref][m],D.limits);
  const joint=E.joint(point.z[0],a.value,b.value,r,D.limits);
  const combined=[bands('Approx. additive',joint.add)];
  if(joint.strong)combined.push(bands('Larger single effect for '+E.names[r],joint.strong));
  $('prices').innerHTML=heading(2,day(s.day)+' · '+caseName[m],E.names[r]+' at '+x.end+' NEM')+
    `<div class="highlight"><strong>${usd(base)} PD · ${mw(test.mw)} MW</strong><p>${fmtPair(test.bracket,mw)} MW tested at ${fmtPair(test.prices,usd)}/MWh. Quarter contribution ${payout(contract.pd(base,j))} before the shift and ${fmtPair(test.caps,payout)}/MWh at the tests. ${test.excess?mw(test.excess)+' MW remains unpriced.':''}</p>First tests around $300 · ${crossing(cross)}</div>`+
    table(['Date','Measure','Shift MW','Test MW','PD tests $/MWh','Change $/MWh','Quarter add $/MWh','Excess MW','Past PD'],compare)+
    note('Read pairs in ascending MW order. A split means the exact side of the strike is unresolved. Past PD shows the state of that historical half-hour at matching lead.')+
    '<h3>Which days had a similar PD at this lead?</h3><p>'+sameState+'</p>'+
    note('The comparison holds half-hour and lead fixed, then requires both PD prices on the same side of $300. These are individual '+caseName[m]+' scenarios. The sample cannot establish a washout probability.')+
    fig('Published demand-offset tests · $/MWh',plot(E.grid.map(v=>mw(v)+' MW'),turns.map(u=>u.curve.map(v=>v[r])),{unit:'$',dots:true,strike:true}),legend(turns.map(u=>u.issue))+'NEM issue times. Evenly spaced categories show discrete tests only.')+
    table(gridHead,line.map((v,i)=>bands((test.bracket.includes(E.grid[i])?'● ':'')+mw(E.grid[i])+' MW',v)))+
    note('The dots mark the published tests next to the selected MW. Each row uses the prices and signed link flows from one solve.')+
    `<h3>How the curve changes by run</h3>`+
    table(['Issue','Raw PD','Remaining MW','Remaining tests','Frozen tests',...E.grid.map(x=>mw(x)+' MW')],history.map(u=>[
      u.issue,usd(u.curve[4][r]),mw(u.amount),u.q?fmtPair(u.q.prices,usd):'unknown',u.fixed?fmtPair(u.fixed.prices,usd):'unknown',...u.curve.map(v=>`<span class="heat" style="--heat:${Math.min(1,Math.max(0,(v[r]-300)/Math.max(1,base-300))) *.35}">${usd(v[r])}</span>`)]),'runs')+
    note('Frozen tests hold the opening '+mw(history[0].amount)+' MW constant. Shading shows prices above $300. All prices in $/MWh.')+
    details('Multi-region tests and approximate joint shocks',table(gridHead,scenarios.map(([s,v])=>bands(s,v)))+
      note('Scenarios 25 to 28 also move other regions. Treat them as separate coupled tests. Link flows are signed MW, positive towards QLD on QNI and Directlink, towards NSW on VNI and towards SA on PEC.')+
      table(gridHead,[bands('QLD '+mw(a.at)+' MW',a.value),bands('NSW '+mw(b.at)+' MW',b.value),...combined])+
      note('Joint scenarios use the local test closer to zero for each shift. Adding both changes from base can double count scarcity. The second estimate selects the larger absolute local price response for the displayed region. Opposing signs suppress it. Out-of-market additive prices are blank. Neither enters the quarter contribution.'))+
    (test.stress?details('Separate extrapolated stress',note('Extension of the last slope up to +1,000 MW, clipped to configured price limits. This unverified stress gives '+usd(test.stress[r])+'/MWh. Excess beyond stress '+mw(test.unpriced)+' MW.')):'');
}
function movesPanel(x){
  const {s}=x;
  const sorted=[...s.units].sort((a,b)=>Math.abs(b[m])-Math.abs(a[m])||a.uid.localeCompare(b.uid));
  const changes=sorted.filter(v=>v[m]!==0),parts=new Map();
  for(const u of sorted){
    if(!parts.has(u.party))parts.set(u.party,[0,0,0,0]);
    const row=parts.get(u.party);
    row[0]+=u.A;row[1]+=Math.max(0,u.B);row[2]+=Math.min(0,u.B);row[3]+=u.B;
  }
  const portfolios=[...parts].sort((a,b)=>Math.abs(b[1][m==='A'?0:3])-Math.abs(a[1][m==='A'?0:3]));
  const generatorRows=sorted.map(u=>[
    `<button data-unit="${esc(u.uid)}">${esc(u.uid)}</button>`,esc(u.party),mw(u.A),mw(u.B),mw(u.screen),mw(u.change),f(u.st?.[0]),f(u.st?.[1]),f(u.before[1]),f(u.after[1]),esc(u.before[0]),esc(u.after[0]),`<span class="reason">${esc(u.reason)}</span>`]);
  $('moves').innerHTML=heading(3,day(s.day)+' · '+x.end+' · '+E.names[r],'Who moved the MW?')+
    `<p>Historical PD ${s.seq} issued ${s.issue} NEM. Matched ${s.matched} of ${s.eligible} verified conventional offers, from ${s.registered} mapped non-battery units. ${changes.length} show a non-zero change for ${caseName[m]}.</p>`+
    fig('Largest signed changes · '+caseName[m]+' · MW',changes.length?bars(changes.slice(0,12).map(u=>[u.uid,u[m]])):'<p>No movement within the matched offers.</p>', 'Each bar is one DUID at this half-hour. Green adds MW. Orange removes MW. The full list retains offsets.')+
    table(['Bid participant','A MW','B added MW','B removed MW','Net B MW'],portfolios.filter(([,v])=>v.some(Boolean)).map(([key,v])=>[esc(key),...v.map(mw)]))+
    note('Net by participant ID on the matched bids. Commercial control and price-setting responsibility remain unverified.')+
    `<h3>Unit evidence and availability</h3>`+note('Select a DUID for both ten-band ladders. ST max and PASA are earlier STPASA generation figures from 23:00 two days before delivery. Screen includes ramp and raise reserves. All volumes in MW.')+
    table(['DUID','Participant','A','B','Screen','Δ max','ST max','PASA','PD max','Final max','PD offer (NEM)','Final offer (NEM)','Recorded reason'],generatorRows,'ledger')+
    '<div id="ladder"></div>';
  function ladder(u){
    uid=u.uid;
    $('ladder').innerHTML=`<h3>${esc(u.uid)} · ${esc(D.meta[uid]?.[2])}</h3><p>${esc(u.before[0])} to ${esc(u.after[0])} NEM. Recorded reason · ${esc(u.reason)}</p>`+
      table(['Band','PD $/MWh','PD MW','Final $/MWh','Final MW','Δ MW'],u.before[2].map((p,i)=>[i+1,usd(p),f(u.before[3][i]),usd(u.after[2][i]),f(u.after[3][i]),mw(u.after[3][i]-u.before[3][i])]));
  }
  ladder(sorted.find(u=>u.uid===uid)||sorted[0]);
  $('moves').onclick=evt=>{
    const b=evt.target.closest('[data-unit]');
    if(b){ladder(sorted.find(u=>u.uid===b.dataset.unit));$('ladder').scrollIntoView({block:'center'});}
  };
}
function supplyPanel(x){
  const {s}=x, mark=s.curve.find(row=>row[0]===300);
  const levels=[...new Set([0,100,s.driver.actual,300,500,1000,5000,10000,s.driver.pd,D.limits[1]])].filter(num).sort((a,b)=>a-b);
  const series=levels.map(p=>s.curve.find(v=>v[0]===p)).filter(Boolean);
  const batt=s.battery.filter(u=>num(u[1])&&num(u[2]));
  const amount=(ladder,p)=>Math.min(ladder[1],sum(ladder[2].map((v,i)=>v<p?ladder[3][i]:0)));
  const levelsByUnit=s.units.map(u=>{
    const changes=series.map(([price])=>amount(u.after,price)-amount(u.before,price));
    return [u.uid,...changes];
  }).sort((a,b)=>Math.max(...b.slice(1).map(Math.abs))-Math.max(...a.slice(1).map(Math.abs)));
  if(series.some((v,i)=>Math.abs(sum(levelsByUnit.map(u=>u[i+1]))-v[3])>0.00001))throw Error('Supply ladder mismatch');
  const full=s.screened===s.matched?mark[4]:null;
  const total=num(mark[5])?mark[3]+mark[5]:null;
  const tests=[['B · conventional',s.B],['Ramp and reserve screen',full],['Matched battery offers alone',mark[5]],['B plus matched batteries',total]];
  $('supply').innerHTML=heading(4,day(s.day)+' · '+x.end+' · '+E.names[r],'Where did supply change on the stack?')+
    fig('Change in offered MW below each price',plot(series.map(v=>usd(v[0])),[3,4,5].map(i=>series.map(v=>v[i])),{dots:true}),legend(['Max available','Ramp and reserve screen','Net battery offers'])+'Price marks are discrete categories. The exact ladder includes every occupied band.')+
    table(['Price $/MWh','PD supply MW','Final supply MW','Δ supply MW','Screen Δ MW','Battery Δ MW'],series.map(v=>[usd(v[0]),f(v[1]),f(v[2]),...v.slice(3).map(mw)]))+
    details('Which generators moved at each price?',table(['DUID',...series.map(v=>usd(v[0]))],levelsByUnit.map(([u,...values])=>[esc(u),...values.map(mw)]),'ledger')+
      note('Signed changes in available MW offered strictly below each price. Moving an offer from the cap to $500 can change supply at higher thresholds while leaving the $300 measure unchanged.'))+
    `<div class="actions">${button('curve','Every price band CSV')}</div>`+
    note('Conventional supply uses energy bands strictly below each price, capped at maximum availability. The screen covers '+s.screened+' of '+s.matched+' matches. It applies solution availability, initial MW and ramp-up over 30 minutes in PD versus five minutes in dispatch. It reserves raise regulation and the largest raise contingency service. These different windows include initial-condition effects. The screen is a diagnostic, without full FCAS or network co-optimisation.')+
    `<h3>Separate physical and battery scenarios at $300</h3>`+
    table(['Scenario','Shift MW','Test MW','PD $/MWh','Quarter add $/MWh','Excess MW'],tests.map(([label,amount])=>{
      const v=scenario(x.line,amount);
      return v?[label,mw(amount),fmtPair(v.bracket,mw),fmtPair(v.prices,usd),fmtPair(v.caps,payout),mw(v.excess)]:[label,'unknown','n/a','n/a','n/a','n/a'];
    }))+
    note(s.bduMatched+' of '+s.bduTotal+' mapped batteries have a verified pair of both offer directions. At each price, supply is generation offered below it less charging bids at or above it. These offers have no state-of-charge feasibility test. The matched change is partial. Historical cleared output never enters the forward shock.')+
    details('Battery bids and signed clears by DUID',table(['DUID','PD clear MW','Final clear MW','Δ clear MW','Δ bid at $300 MW'],s.battery.map(([u,a,b,c])=>[esc(u),f(a),f(b),mw(num(a)&&num(b)?b-a:null),mw(c)]))+
    note('Matched clears for '+batt.length+' units. Net swing '+mw(batt.length?sum(batt.map(v=>v[2]-v[1])):null)+' MW. Missing observations remain unknown.'));
}

function historyPanel(x){
  const {s}=x,d=s.driver,observed=scenario(E.curve(s.own,r),d.known);
  const mismatches=D.rows.flatMap(v=>v.scenarios.flatMap((z,index)=>{
    const opposite=z.native.slice(0,5).filter(n=>num(n[4])&&n[4]*z.B<0);
    if(!opposite.length)return [];
    const n=opposite.sort((a,b)=>Math.abs(b[4]-z.B)-Math.abs(a[4]-z.B))[0];
    return [{region:E.regions.indexOf(v.region),period:v.j,end:v.end,index,early:n[4],time:n[0].slice(11,16),last:z.B}];
  })).sort((a,b)=>Math.abs(b.last-b.early)-Math.abs(a.last-a.early));
  const changed=D.rows.flatMap(v=>v.scenarios).filter(z=>z.native.slice(0,5).some(n=>num(n[4])&&n[4]!==z.B)).length;
  const drivers=[['Offers below actual RRP',d.offers],['Lower total demand',d.demand],['Higher wind and solar UIGF',d.uigf],['Net battery clears',d.bdu],['Other scheduled load relief',d.load]];
  const inverse=(v)=>v?v.map(mw).join(' to ')+' MW':esc(d.reason||'Unresolved');
  const cross=x.scenarios.map(v=>{
    const actual=E.settled(v.actual,v.day,j),q=scenario(E.curve(v.own,r),v[m],r,j,v.day);
    return [day(v.day),usd(v.driver.pd),mw(v[m]),fmtPair(q.prices,usd),q.excess?mw(q.excess):'0',usd(actual?.price),usd(actual?.max),payout(actual?.cap),!actual?'Unknown':actual.below?'Yes':'No'];
  });
  $('history').innerHTML=heading(5,E.names[r]+' · '+x.end+' · hindsight','How did these periods settle?')+
    table(['Date','Own PD','Shift MW','Own grid prices','Excess MW','Actual mean','Maximum','Quarter add $/MWh','All six below?'],cross)+
    note('Own PD uses the same lead as the selected target run. The realised offer is known in hindsight. Price and cap columns use $/MWh.')+
    details('Interval six differs in '+changed+' of '+D.rows.length*D.refs.length+' blocks. Inspect '+mismatches.length+' sign reversals',
      note('Each row shows the largest opposite-signed move earlier in the block. Select the end time to load that date and region.')+
      table(['End NEM','Region','Reference','Earlier end','Earlier B MW','Sixth B MW','Change MW'],mismatches.map(t=>[
        '<button data-reversal="'+[t.region,t.period,t.index].join('/')+'">'+t.end+'</button>',E.names[t.region],day(D.refs[t.index]),t.time,mw(t.early),mw(t.last),mw(t.last-t.early)]),'ledger'))+
    fig(day(s.day)+' · native MW shifts by five-minute end',plot(s.native.map(v=>v[0].slice(11,16)),[4,6,5].map(k=>s.native.map(v=>v[k])),{highlight:5}),legend(['Below $300','Below $500','Screen below $300'])+'The highlighted sixth period supplies the forward input. Earlier five-minute changes are diagnostic only.')+
    table(['NEM end','Actual $/MWh','Quarter add $/MWh','Matched','Screened','Δ300','Screen 300','Δ500','Screen 500','Δ at RRP','Screen at RRP'],s.native.map(v=>[v[0].slice(11,16),usd(v[1]),payout(E.quarter(s.day).single(v[1],j)),v[2],v[3],...v.slice(4).map(mw)]))+
    `<h3>Does the MW add up at the final price of ${usd(d.actual)}/MWh?</h3>`+
    fig('Observed changes at interval six · relief MW',bars(drivers),'Offer basis · '+esc(d.offersBasis)+'. The max-availability change alone is '+mw(d.offersRaw)+' MW. Wind and solar use unconstrained generation forecasts. Battery and load clears respond to dispatch.')+
    table(['Diagnostic subtotal','Inverse test MW','Unexplained','Net import change (separate)'],[[mw(d.known)+' MW',inverse(d.implied),inverse(d.residual),mw(d.imports)+' MW']])+
    note('The inverse uses the two tested relief volumes around the realised sixth price on that historical run. Residual equals inverse minus subtotal. A reversal or a price outside published support leaves the inverse unknown. The subtotal excludes imports and equation shifts to avoid double counting network effects.')+
    (observed?note('The subtotal maps to '+fmtPair(observed.bracket,mw)+' MW tests at '+fmtPair(observed.prices,usd)+'/MWh. The sixth actual was '+usd(d.actual)+'/MWh. '+(observed.excess?mw(observed.excess)+' MW remains unpriced. ':'')+'Missing drivers prevent a complete oracle check.'):'')+
    details('Interconnector limits and constraint changes',table(['Link','PD import limit','Final limit','PD equation','Final equation','PD RHS','Final RHS','PD marginal','Final marginal','Factor','ΔRHS / factor MW','Comparison'],d.links.map(l=>[esc(l.name),f(l.pd.limit),f(l.actual.limit),esc(l.pd.id),esc(l.actual.id),f(l.pd.rhs),f(l.actual.rhs),f(l.pd.marginal,2),f(l.actual.marginal,2),f(l.factor,3),mw(l.rhsMW),esc(l.status)]))+
      note('Limits are signed dispatch-solution outputs. They do not measure maximum secure physical transfer capability. A matched equation and version permit a change in RHS divided by the import-direction coefficient, holding every other term fixed. This is only one term in that equation.'))+
    `<div class="actions">${button('drivers','Driver CSV')}${button('native','Five-minute CSV')}</div>`;
}
function reliability(series){
  let svg='<svg viewBox="0 0 690 288" class="reliability" role="img"><rect x="84" y="22" width="560" height="212" fill="#f3f6fa"/><path d="M84 234 L644 22" stroke="#8c95a7" stroke-dasharray="5 5"/>';
  for(let p=0;p<=1;p+=.25){
    svg+=`<text x="${84+p*560}" y="254" text-anchor="middle">${f(100*p,0)}%</text><text x="68" y="${238-p*212}" text-anchor="end">${f(100*p,0)}%</text>`;
  }
  for(const [i,v] of series.entries())for(const [p,y,n] of v.reliability){
    svg+=`<circle cx="${84+p*560}" cy="${234-y*212}" r="${4+Math.sqrt(n/Math.max(1,v.n))*8}" fill="${colors[i]}" fill-opacity=".38" stroke="${colors[i]}" stroke-width="1.5"><title>${labels[v.id]} · share ${pct(p)} · realised ${pct(y)} · n=${n}</title></circle>`;
  }
  return svg+'<text x="357" y="281" text-anchor="middle">Share of historical cases below $300</text><text transform="translate(16 135) rotate(-90)" text-anchor="middle">Actual all-six rate</text></svg>';
}
function skillPanel(){
  const v=D.score.regions[E.regions[r]];
  if(!v){$('skill').innerHTML='<h2>No held-out day for this selection</h2>';return;}
  const scores=v[cohort],w=v.within,bs=w.bootstrap;
  const chart=scores.filter(x=>x.id.startsWith(m+'_')||x.id==='raw');
  const missed=Object.entries(D.actualHold).filter(([period,a])=>E.settled(a[r],D.score.day,+period)?.max>300).map(([id,a])=>E.clock(+id)+' at '+usd(Math.max(...a[r])));
  $('skill').innerHTML=heading(6,day(D.score.day)+' · '+E.names[r]+' · publication proxy','How often did the spike wash out?')+
    `<p>Of ${v.rawSpikes} PD spikes, ${v.spikeScores[0].below} finished with all six prices under $300. Only ${v.scoredSpikes} spike observations fit every replay inside the grid. ${v.missedSpikes} low PD issues preceded an actual spike.</p>
    <p>${v.n.toLocaleString()} issue and delivery pairs repeat the same ${v.deliveryCount} half-hours. ${v.actualSpikes} distinct periods had a price above $300. ${missed.join(', ')}.</p>`+
    choices('cohort','Comparison',[['spikeScores','PD above $300 · edge included'],['scores','Strict common grid · all PD states'],['edgeScores','All states · edge included'],['stateScores','Similar PD state · strict grid'],['p5Scores','P5 matched near delivery · edge included']],cohort)+
    table(['Forecast','Pairs','Brier','CRPS $/MWh','Quarter add MAE $/MWh','Calls','Precision','Recall','False calls'],scores.map(t=>[labels[t.id],t.n,f(t.brier,4),f(t.crps,2),f(t.capMAE,6),t.calls,pct(t.precision),pct(t.recall),t.falseAlerts]))+
    note('All models use the same rows within each comparison. Brier scores the share calling all six below $300. A strict majority constitutes a call. CRPS compares the empirical distribution with the realised half-hour mean. Quarter add MAE compares the expected contribution for each half-hour with the sum of its six actual contributions. Lower scores are better. Across all states these calls include quiet PD.')+
    fig('Reliability · '+caseName[m],reliability(chart),legend(chart.map(t=>labels[t.id]))+'The diagonal is perfect agreement. Circle area indicates sample share. Hover for counts. One held-out day cannot support a region-day confidence interval.')+
    details('Counts behind each observed frequency',table(['Model','Forecast share','Actual all six below','Pairs'],scores.flatMap(t=>t.reliability.map(([a,b,n])=>[labels[t.id],pct(a),pct(b),n]))))+
    note('Each eligible date gets one vote. The first two dates supply '+v.early+' pairs until '+D.score.switch+' NEM. All three supply '+v.late+' pairs after that. The common-grid comparison excludes '+v.excluded+' pairs. The state subset keeps reference prices on the same side of $300 and covers '+v.stateSpikes+' spike pairs. The base rate uses actual reference outcomes at that period. P5 uses six prices issued no later than the matched PD. '+v.received+' pairs have all inputs locally received by issue.')+
    `<h3>Do the same generators shift more during spikes?</h3>`+
    table(['Reference sample','DUIDs','Matched groups','Observations','A lift MW/unit','B lift MW/unit'],[w,...w.omit].map(t=>[t.day?'Omit '+day(t.day):'All three days',t.units,t.strata,t.n,mw(t.A),mw(t.B)]))+
    note('Each group holds DUID, half-hour and lead fixed. The contrast compares PD above versus below $300 within groups. Region-day resampling identified '+bs.identified+' of '+bs.draws+' ordered draws. Exploratory standard errors are '+f(bs.seA,2)+' MW for A and '+f(bs.seB,2)+' MW for B. Sign changes on omission make the estimate unsuitable as a forward adjustment.')+
    `<div class="actions">${button('scores','All scores CSV')}${button('p5','Matched P5 CSV')}</div>`;
  $('cohort').onchange=e=>{cohort=e.target.value;skillPanel();};
}
function exportsFor(kind){
  if(kind==='scores')return Object.entries(D.score.regions).flatMap(([region,v])=>['scores','edgeScores','spikeScores','stateScores','p5Scores'].flatMap(set=>v[set].map(z=>({region,set,...z}))));
  if(kind==='p5')return Object.entries(D.p5).map(([key,s])=>({key,...s}));
  const out=[];
  for(const row of D.rows)for(const s of row.scenarios){
    const idx=E.regions.indexOf(row.region);
    const id={target:D.day,issue:D.issue,seq:run.seq,region:row.region,end:row.end,period:row.j,reference:s.day,source_seq:s.seq};
    if(kind==='period')for(const measure of ['A','B']){
      const line=E.curve(run.points[row.j-1],idx),q=scenario(line,s[measure],idx,row.j);
      out.push({...id,measure,quarter:contract.label,quarter_intervals:contract.intervals,cap_basis:E.capBasis,base_cap_per_MWh:contract.pd(line[4][idx],row.j),low_at_088:shortcut(q.caps[0]),high_at_088:shortcut(q.caps[1]),base:line[4][idx],shift_MW:q.mw,low_MW:q.bracket[0],high_MW:q.bracket[1],low_price:q.prices[0],high_price:q.prices[1],low_cap_per_MWh:q.caps[0],high_cap_per_MWh:q.caps[1],excess_MW:q.excess,matched:s.matched,mapped:s.registered});
    }
    if(kind==='units')for(const u of s.units)out.push({...id,duid:u.uid,participant:u.party,A_MW:u.A,B_MW:u.B,screened_MW:u.screen,delta_max_MW:u.change,pd_bid:u.before[0],final_bid:u.after[0],reason:u.reason,ST_max:u.st?.[0],ST_pasa:u.st?.[1],pd_bands:u.before,final_bands:u.after});
    if(kind==='drivers')out.push({...id,...s.driver});
    if(kind==='native')for(const [end,price,matched,screened,B,physical,b500,screen500,atRRP,screenRRP] of s.native)out.push({...id,native_end:end,price,quarter:E.quarter(s.day).label,quarter_contribution_per_MWh:E.quarter(s.day).single(price,row.j),matched,screened,B,physical,b500,screen500,atRRP,screenRRP});
    if(kind==='curve')for(const [price,before,after,delta,screen,battery] of s.curve)out.push({...id,price,before,after,delta,screen,battery});
  }
  return out;
}
function download(kind){
  const rows=exportsFor(kind);
  if(!rows.length)return;
  const keys=Object.keys(rows[0]);
  const csv=v=>{
    let s=v==null?'':typeof v==='object'?JSON.stringify(v):String(v);
    if(typeof v==='string'&&/^\s*[=+@-]/.test(s))s="'"+s;
    return '"'+s.replaceAll('"','""')+'"';
  };
  const body=[keys.join(','),...rows.map(row=>keys.map(k=>csv(row[k])).join(','))].join('\r\n');
  const link=document.createElement('a');
  link.href=URL.createObjectURL(new Blob([body],{type:'text/csv;charset=utf-8'}));
  link.download=D.day+'_'+D.seq+'_'+kind+'.csv';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),2000);
}
function render(){
  const rows=D.rows.filter(v=>v.region===E.regions[r]).map(lookup);
  const x=rows.find(v=>v.j===j)||peak(rows); j=x.j;
  $('controls').innerHTML=choices('region','Region',[[0,'QLD'],[1,'NSW']],r)+choices('reference','Historical offers',D.refs.map((d,i)=>[i,day(d)]),ref)+
    choices('measure','Measure',Object.entries(caseName),m)+choices('period','End NEM',rows.map(v=>[v.j,v.end]),j)+
    `<a href="#prices">View ${E.names[r]} ${x.end} tests</a><a href="#moves">Generators</a>`;
  $('alert').textContent='Selected '+E.names[r]+' · '+x.end+' NEM · '+day(x.s.day)+' · '+caseName[m]+' · '+mw(x.s[m])+' MW against '+usd(x.base)+' PD.';
  dayPanel(rows,x);pricesPanel(x);movesPanel(x);supplyPanel(x);historyPanel(x);skillPanel();
  $('filter').onclick=()=>{showAll=!showAll;render();};
}
$('controls').onchange=e=>{
  const id=e.target.id,v=e.target.value;
  if(id==='region'){r=+v;j=null;}
  if(id==='reference')ref=+v;
  if(id==='period')j=+v;
  if(id==='measure')m=v;
  uid='';render();
  if(id==='period')$('prices').scrollIntoView();
};
document.addEventListener('click',e=>{
  const reversal=e.target.closest('[data-reversal]');
  if(reversal){
    [r,j,ref]=reversal.dataset.reversal.split('/').map(Number);
    m='B';uid='';render();$('history').scrollIntoView();return;
  }
  const el=e.target.closest('[data-j],[data-save]');if(!el)return;
  if(el.dataset.save){download(el.dataset.save);return;}
  j=+el.dataset.j;if(el.dataset.ref!=null)ref=+el.dataset.ref;
  uid='';render();$('prices').scrollIntoView();
});
$('files').innerHTML=table(['Date','Reference files issued','Received'],D.refs.map(d=>[d,...D.timing[d]]))+table(['Sequence','Paired issue','Receipt','PD source','Sensitivity source'],D.runs.map(u=>[u.seq,u.issue,u.receipt,esc(u.pd),esc(u.sens)]));
render();
})();
