// Same interval comparison for the live dashboard and the portable briefing.
const IntervalView = (() => {
  'use strict';
  const E=typeof module!=='undefined' && module.exports ? require('./engine.js') : Engine;
  const fmt=(x,p=2)=>x.toLocaleString('en-AU',{minimumFractionDigits:p,maximumFractionDigits:p});
  const mw=x=>(x>0?'+':'')+x.toLocaleString('en-AU',{maximumFractionDigits:3});
  const payout=x=>'$'+fmt(x,5);
  const price=x=>'$'+fmt(x);
  const change=x=>(Math.abs(x)<0.005?'':x<0?'−':'+')+price(Math.abs(x));
  const short=d=>new Date(d+'T00:00:00Z').toLocaleDateString('en-AU',{day:'numeric',month:'short',timeZone:'UTC'});
  const esc=x=>String(x??'—').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
  const label=m=>m==='A'?'A · Repriced':'B · Net available';

  function liveRows(data,day,run,r,frozen) {
    const dates=E.refs(data,day,run);
    return run.points.map(p=>{
      const observed=dates.map(d=>{
        const q=E.profile(data,d,r,p.j,frozen?-31:run.k);
        return q && {date:d,seq:q.seq,A:q.A,B:q.B,matched:q.units.length,eligible:q.eligible,
          units:q.units.filter(u=>u[3]||u[4]).map(u=>[u[0],u[3],u[4]])};
      });
      return {day,region:E.regions[r],j:p.j,end:E.clock(p.j),base:p.z[0][r],curve:E.curve(p,r),observed};
    });
  }

  // Always choose the regional total first. Midpoint and tied profiles share weight.
  function replay(row,m,index) {
    const stacks=index===-1 ? row.observed : [row.observed[index]];
    const shift=E.median(stacks.map(s=>s?.[m]));
    if(shift===null)return null;
    const middle=stacks.filter(s=>s[m]===shift);
    const sources=middle.length ? middle : stacks;
    const byUnit=new Map();
    for(const s of sources)for(const [uid,a,b] of s.units){
      byUnit.set(uid,(byUnit.get(uid)??0)+(m==='A'?a:b)/sources.length);
    }
    const parts=[...byUnit].filter(([,v])=>v!==0).sort(([a,x],[b,y])=>Math.abs(y)-Math.abs(x)||a.localeCompare(b));
    if(Math.abs(parts.reduce((t,[,v])=>t+v,0)-shift)>1e-6)throw Error('Unreconciled interval '+row.region+' '+row.end);
    const r=E.regions.indexOf(row.region);
    const s=E.evaluate(row.curve,shift,[-1000,23200]);
    const points=s.bracket.map(n=>[n,row.curve[E.grid.indexOf(n)][r]]);
    return {m,index,sources,parts,shift,points,at:s.at,excess:s.excess,kind:s.kind,price:s.value[r],
      delta:s.value[r]-row.base,cap:E.quarter(row.day).pd(s.value[r],row.j),flows:s.value.slice(2),other:s.value[1-r]};
  }

  function compare(rows,dates) {
    const indices=dates.map((_,i)=>i);
    if(indices.length>1)indices.push(-1);
    return rows.map(row=>({...row,cases:['A','B'].map(m=>indices.map(i=>replay(row,m,i)))}));
  }

  function exportsFor(rows,options,unitsOnly) {
    const records=[];
    for(const row of rows)for(const values of row.cases)for(const s of values){
      if(!s)continue;
      const contract=E.quarter(row.day);
      const base={quarter:contract.label,quarter_intervals:contract.intervals,cap_basis:E.capBasis,trading_day:options.day,region:row.region,end_NEM:row.end,period:row.j,seq:options.seq,
        issued_NEM:options.issued,timing:options.mode,measure:s.m,reference:s.index===-1?'median':s.sources[0].date,
        source_dates:s.sources.map(q=>q.date).join(' / '),source_sequences:s.sources.map(q=>q.seq).join(' / ')};
      if(unitsOnly){
        for(const [u,n] of s.parts){
          const [fuel,portfolio,station]=options.units[u]??[];
          records.push({...base,DUID:u,station,portfolio,fuel,contribution_MW:n});
        }
      }else{
        records.push({...base,PD:row.base,shift_MW:s.shift,priced_MW:s.at,excess_MW:s.excess,
          low_MW:s.points[0][0],low_price:s.points[0][1],low_quarter_cap_per_MWh:contract.pd(s.points[0][1],row.j),high_MW:s.points[1][0],high_price:s.points[1][1],high_quarter_cap_per_MWh:contract.pd(s.points[1][1],row.j),
          pricing:s.kind,adjusted:s.price,delta:s.delta,raw_cap_per_MWh:E.quarter(row.day).pd(row.base,row.j),cap_per_MWh:s.cap,other_price:s.other,
          QNI:s.flows[0],Directlink:s.flows[1],VNI:s.flows[2],PEC:s.flows[3],
          contributors:s.parts.map(([u,n])=>u+' '+mw(n)).join(' / ')});
      }
    }
    return records;
  }

  function download(records,filename){
    if(!records.length)return;
    const cols=Object.keys(records[0]);
    const quote=v=>'"'+String(typeof v==='number'?Number(v.toFixed(10)):v??'').replaceAll('"','""')+'"';
    const body=[cols.join(','),...records.map(o=>cols.map(c=>quote(o[c])).join(','))].join('\r\n');
    const a=document.createElement('a');
    a.href=URL.createObjectURL(new Blob([body],{type:'text/csv;charset=utf-8'}));
    a.download=filename+'.csv';a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),1200);
  }

  function tile(row,s,heading,key) {
    if(!s)return '<div class="iv-missing">No matched stack</div>';
    const leaders=s.parts.slice(0,2);
    const note=s.parts.length>2?' · '+(s.parts.length-2)+' more':'';
    return '<button type="button" class="iv-cell'+(s.index<0?' iv-mid':'')+'" data-replay="'+key+'">'+
      '<span class="iv-mobile">'+esc(heading)+'</span><span class="iv-line"><b>'+mw(s.shift)+' MW</b> → '+
      '<strong class="'+(s.price<300&&row.base>=300?'iv-below':'')+'">'+s.points.slice(0,s.kind==='bracket'?2:1).map(a=>price(a[1])).join(' / ')+'</strong></span>'+
      '<span class="iv-delta '+(s.delta>0.005?'iv-up':s.delta<-.005?'iv-down':'')+'">Δ '+change(s.delta)+
      ' · Quarter +'+payout(s.cap)+'/MWh'+(s.excess?' · edge '+mw(s.at)+' MW':'')+'</span>'+
      '<span class="iv-unit">'+(leaders.map(([u,n])=>esc(u)+' '+mw(n)).join(' · ')||'No matched movement')+note+'</span></button>';
  }

  function explain(row,s,units) {
    const [a,b]=s.points;
    const point=([n,p])=>mw(n)+' MW at '+price(p);
    const interp=s.kind==='bracket';
    const calc=interp?'Between '+point(a)+' and '+point(b)+'. The displayed grid case uses '+mw(s.at)+' MW. The intermediate price is unknown.':
      s.kind==='edge'?'Published edge of '+point(a)+'. '+mw(s.excess)+' MW outside the curve is unpriced.':'Published point of '+point(a)+'.';
    const source=s.sources.map(q=>short(q.date)+' · '+q.seq+' · '+q.matched+' of '+(q.eligible??'?')+' validated conventional offers matched. Other MW unknown').join(' / ');
    const gains=s.parts.reduce((t,[,n])=>t+Math.max(0,n),0);
    const losses=s.parts.reduce((t,[,n])=>t+Math.min(0,n),0);
    const bars=s.parts.map(([u,n])=>{
      const [fuel,owner,plant]=units[u]??[];
      return '<div class="iv-unitrow"><span><b>'+esc(u)+'</b> · '+esc(plant)+'<small>'+esc(owner)+' · '+esc(fuel)+'</small></span>'+
        '<span class="iv-track"><i style="width:'+50*Math.abs(n/s.parts[0][1])+'%;'+(n<0?'right:50%;background:#b34c26':'left:50%')+'"></i></span>'+
        '<b>'+mw(n)+' MW</b></div>';
    }).join('');
    return '<div class="iv-detailhead"><b>'+row.region.slice(0,3)+' · '+row.end+' ending · '+label(s.m)+' · '+
      (s.index<0?'Median':short(s.sources[0].date))+'</b><button type="button" data-back>Back to periods ↑</button></div>'+
      '<div class="iv-info"><div><h3>'+price(row.base)+' → '+price(s.price)+'</h3><p>'+mw(s.shift)+' MW · Δ '+change(s.delta)+'/MWh</p>'+
      '<p><b>Quarter contribution '+payout(E.quarter(row.day).pd(row.base,row.j))+' → '+payout(s.cap)+'/MWh</b></p>'+
      '<p>'+calc+'</p><p>'+source+(s.sources.length>1?'. Equal weights on these days.':'')+'</p>'+
      '</div>'+
      '<div><b>Added '+mw(gains)+' MW · Removed '+Math.abs(losses).toLocaleString('en-AU')+' MW · Total '+mw(s.shift)+' MW</b>'+
      (bars||'<p>No non-zero changes among the matched offers.</p>')+'</div></div>';
  }

  function sensitivity(row,s) {
    const r=E.regions.indexOf(row.region);
    const line=(name,v)=>'<tr><td>'+name+'</td><td>'+price(v[0])+'</td><td>'+price(v[1])+'</td>'+
      v.slice(2).map(n=>'<td>'+mw(n)+'</td>').join('')+'</tr>';
    const applied=r?[s.other,s.price]:[s.price,s.other];
    return '<details><summary>Full sensitivity and link flows</summary><div class="iv-overflow"><table><thead><tr>'+
      ['Shift MW','QLD $/MWh','NSW $/MWh','QNI MW','Directlink MW','VNI MW','PEC MW'].map(t=>'<th>'+t+'</th>').join('')+
      '</tr></thead><tbody>'+row.curve.map((v,i)=>line(mw(E.grid[i]),v)).join('')+
      line('Applied '+mw(s.at),[...applied,...s.flows])+'</tbody></table></div></details>';
  }

  function mount(root,options) {
    const {dates,units,rows}=options;
    const all=compare(rows,dates);
    const regions=[...new Set(all.map(x=>x.region))];
    const headings=dates.map(short);
    if(dates.length>1)headings.push('Synthetic median');
    const find=key=>root.querySelector('.iv-'+key);
    if(!dates.length){
      root.innerHTML='<p>There is no eligible historical stack for this issue.</p>';
      return;
    }
    root.classList.add('iv');
    root.innerHTML='<div class="iv-controls">'+
      (regions.length>1?'<label>Region<select class="iv-region">'+regions.map(r=>'<option value="'+r+'">'+r.slice(0,3)+'</option>').join('')+'</select></label>':'')+
      '<label>Measure<select class="iv-measure"><option value="AB">A and B</option><option value="A">A · Repriced</option><option value="B">B · Net available</option></select></label>'+
      '<label>Show<select class="iv-filter"><option value="all">All intervals</option><option value="high">Raw PD &gt; $300</option><option value="move">Any shift across $300</option></select></label>'+
      '<label>Jump to end<select class="iv-jump"></select></label><span class="iv-count"></span>'+
      '<button type="button" data-dl="prices">Period CSV ↓</button><button type="button" data-dl="units">Generator CSV ↓</button></div>'+
      '<p class="iv-key"><b>A</b> MW repriced from above $300 to below it. <b>B</b> Change in available MW below $300, including withdrawals. Read separately. '+
      'Each cell shows signed MW and the tested price(s) around it. Delta and the quarter contribution use the point nearer zero MW. The synthetic median mixes days. Unmatched offers and batteries remain unknown. Select a cell for all units and sensitivity points.</p>'+
      '<div class="iv-window" tabindex="0" aria-label="Period shifts and prices"></div><div class="iv-detail" hidden></div>';
    let region=regions[0],period=options.period,visible=[],chosen=null;
    function jump(){
      const el=find('window'),dest=el.querySelector('[data-period="'+period+'"]');
      if(!dest)return;
      const gap=dest.getBoundingClientRect().top-el.getBoundingClientRect().top-find('header').offsetHeight;
      el.scrollTop+=gap-1;
    }
    function draw(){
      const measure=find('measure').value,filter=find('filter').value;
      const measures=[0,1].filter(i=>measure.includes('AB'[i]));
      visible=all.filter(x=>x.region===region&&(filter==='all'||(filter==='high'?x.base>300:
        measures.some(i=>x.cases[i].some(s=>s&&s.points.some(([,v])=>(x.base>=300&&v<300)||(x.base<300&&v>=300)))))));
      find('count').textContent=visible.length+' intervals · NEM';
      find('detail').hidden=true;
      find('jump').innerHTML=visible.map(x=>'<option value="'+x.j+'">'+x.end+'</option>').join('');
      find('jump').disabled=!visible.length;
      if(!visible.length){find('window').innerHTML='<p>No intervals meet this filter.</p>';return;}
      if(!visible.some(x=>x.j===period))period=visible.reduce((a,b)=>a.base>=b.base?a:b).j;
      find('jump').value=period;
      const grid=find('window');
      grid.style.setProperty('--iv-cols',headings.length);
      grid.innerHTML='<div class="iv-header"><span>End · Raw PD</span>'+headings.map(t=>'<span>'+esc(t)+'</span>').join('')+'</div>'+
        visible.map((x,i)=>'<div class="iv-period" data-period="'+x.j+'">'+measures.map(k=>
          '<div class="iv-row"><div class="iv-base"><b>'+x.end+'</b><strong>'+price(x.base)+'</strong><span class="iv-case'+k+'">'+label('AB'[k])+'</span></div>'+
          x.cases[k].map((s,n)=>tile(x,s,headings[n],[i,k,n].join('-'))).join('')+'</div>').join('')+'</div>').join('');
      jump();
    }
    root.onchange=event=>{
      if(event.target===find('region')){region=event.target.value;period=null;}
      if(event.target===find('jump')){period=+event.target.value;find('detail').hidden=true;jump();return;}
      draw();
    };
    root.onclick=event=>{
      const btn=event.target.closest('button');
      if(!btn)return;
      if(btn.dataset.dl){
        const unitsOnly=btn.dataset.dl==='units';
        download(exportsFor(all,options,unitsOnly),'PD_'+options.day+'_'+options.seq+'_'+options.mode+'_'+(unitsOnly?'units':'periods'));
        return;
      }
      if(btn.hasAttribute('data-back')){
        chosen?.focus({preventScroll:true});
        root.scrollIntoView({block:'start'});
        return;
      }
      if(!btn.dataset.replay)return;
      const [i,k,n]=btn.dataset.replay.split('-').map(Number);
      const x=visible[i],s=x.cases[k][n];
      chosen?.classList.remove('iv-selected');
      chosen=btn;chosen.classList.add('iv-selected');
      find('jump').value=period=x.j;
      const detail=find('detail');
      detail.innerHTML=explain(x,s,units)+sensitivity(x,s);
      detail.hidden=false;
      detail.scrollIntoView({block:'start'});
    };
    draw();
  }
  return {liveRows,replay,compare,exportsFor,mount};
})();
if(typeof module!=='undefined' && module.exports)module.exports=IntervalView;
