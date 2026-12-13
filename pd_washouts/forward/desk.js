(async () => {
'use strict';
const $=id=>document.getElementById(id);
const compressed=Uint8Array.from(atob($('archive').textContent),c=>c.charCodeAt(0));
const D=await new Response(new Blob([compressed]).stream().pipeThrough(new DecompressionStream('gzip'))).json();
$('archive').remove();
const E=Engine, R=E.regions, colors=['#385e83','#007d71','#c75a20','#86579d','#9b812c','#8c9ead'];
const tabs=['Outlook','Run evolution','Historical stacks','Interconnectors','Playground','Validation','Sources'];
const state={day:D.target,idx:-1,r:0,j:null,type:'A',freeze:0,tab:0,ref:D.refs[0],fuel:'All',portfolio:'All',
  unit:'',link:2,range:'All',start:1,end:48,qg:0,qb:0,ng:0,nb:0,base:'median',shock:'median',metric:0};
const storage='pd-monitor-'+D.target+D.refs.join();
try{Object.assign(state,JSON.parse(sessionStorage.getItem(storage)||'{}'))}catch{}
const fmt=(v,n=1)=>Number.isFinite(v)?v.toLocaleString('en-AU',{minimumFractionDigits:n,maximumFractionDigits:n}):'—';
const money=(x,n=0)=>Number.isFinite(x)?'$'+fmt(x,n):'—',signed=(x,n=0)=>(x>0?'+':'')+fmt(x,n);
const esc=s=>String(s??'—').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const short=d=>new Date(d+'T00:00:00Z').toLocaleDateString('en-AU',{day:'numeric',month:'short',timeZone:'UTC'});
const label=t=>t==='A'?'A · Repriced':'B · Net cheap';
const region=r=>R[r].slice(0,-1);
const sum=a=>a.length&&a.every(Number.isFinite)?a.reduce((v,x)=>v+x,0):null;
const sel=(k,title,options)=>'<label>'+title+'<select id="s-'+k+'" data-state="'+k+'">'+options.map(([value,text])=>
  '<option value="'+esc(value)+'" '+(String(state[k])===String(value)?'selected':'')+'>'+esc(text)+'</option>').join('')+'</select></label>';
const num=(k,title)=>'<label>'+title+'<input type="number" step="any" data-state="'+k+'" value="'+state[k]+'"></label>';
const field=(name,val)=>'<div><small>'+name+'</small><b>'+val+'</b></div>';
const panel=(name,body,controls='')=>'<section class="panel"><div class="row"><h2>'+name+'</h2><div class="controls">'+controls+'</div></div>'+body+'</section>';
const grid=(a,b)=>'<div class="grid">'+a+b+'</div>';
const table=(cols,rows,keys=[])=>'<div class="scroll"><table><thead><tr>'+cols.map(c=>'<th>'+c+'</th>').join('')+
  '</tr></thead><tbody>'+rows.map((row,i)=>'<tr '+(keys[i]?'class="pick '+(keys[i]===state.j?'sel':'')+'" data-pick="'+keys[i]+'" tabindex="0"':'')+'>'+
  row.map(c=>'<td>'+c+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
const legend=(labels)=>'<div class="legend">'+labels.map((s,i)=>'<span><i style="background:'+colors[i]+'"></i>'+s+'</span>').join('')+'</div>';
const controlsType=()=>sel('type','MW measure',[['A',label('A')],['B',label('B')]]);
const overview=(text)=>'<p class="hint">'+text+'</p>';
const points=Array.from({length:48},(_,i)=>i+1);
const charts=[];
function plot(traces,layout={},handler=null,height=null) {
  const id='chart'+charts.length;
  charts.push({id,traces,layout,handler});
  return '<div id="'+id+'" class="chart" '+(height?'style="height:'+height+'px"':'')+'></div>';
}
function line(x,y,name,i,opts={}) {
  return {x,y,name,type:'scatter',mode:x.length<12?'lines+markers':'lines',line:{width:2.1,color:colors[i%6]},
          hovertemplate:'%{y:,.2f}<extra>'+name+'</extra>',...opts};
}
const timeAxis={tickmode:'array',tickvals:points.filter(j=>j%6===0||j===1),ticktext:points.filter(j=>j%6===0||j===1).map(E.clock),range:[.65,48.35]};
function paint() {
  for(const c of charts) {
    const axis={fixedrange:true,gridcolor:'#e5edef',zerolinecolor:'#b3c7cf',tickfont:{size:11},automargin:true};
    const layout={font:{family:'Segoe UI, Arial',color:'#506877'},paper_bgcolor:'transparent',plot_bgcolor:'transparent',
      margin:{t:13,l:54,b:32,r:16},hovermode:'x unified',showlegend:false,...c.layout,
      xaxis:{...axis,...c.layout.xaxis},yaxis:{...axis,...c.layout.yaxis}};
    Plotly.newPlot(c.id,c.traces,layout,{displayModeBar:false,responsive:true});
    if(c.handler) $(c.id).on('plotly_click',event=>c.handler(event.points[0]));
  }
}
function csv(rows,file) {
  if(!rows.length)return;
  const quote=s=>'"'+String(s??'').replaceAll('"','""')+'"';
  const cols=Object.keys(rows[0]);
  const text=[cols.join(','),...rows.map(row=>cols.map(k=>quote(row[k])).join(','))].join('\r\n');
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type:'text/csv'}));a.download=file+'.csv';a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),1000);
}
let day,runs,run,p,r,j,refs,local,xrows,tabRows=[];
const lookup=(rr,pnt,reg,type,ref=null,frozen=!!state.freeze,extra=0)=>E.scenario(D,day,rr,pnt,reg,type,frozen,ref,extra);
function pick(n,reg=r) {
  if(!run.points.some(x=>x.j===n))return;
  state.j=n;state.r=reg;render();
  document.querySelector('#interval')?.scrollIntoView({block:'start'});
}
function resultCell(v,raw) {
  if(!Number.isFinite(v))return '—';
  return '<span class="'+(v>300?'hot':raw>300&&v<300?'cool':'')+'">'+money(v,2)+'</span>';
}
function thresholdText(t){return t.already?'Already below':t.mw==null?'No cross ≤500':t.bracket.join(' to ')+(t.nonmono?' *':'')}
function code(stateValue){return '<button data-tab="'+stateValue+'">'+tabs[stateValue]+' →</button>'}
function interval() {
  const base=p.z[0][r], lev=[300,1000,5000].map(x=>E.threshold(local,r,x)), a=E.settled(D.days[day].actual[j][r],day,j);
  const rows=[],headline=[];
  for(const t of ['A','B']) {
    let wins=0,n=0;
    for(const ref of [...refs,null]) {
      const s=lookup(run,p,r,t,ref);
      if(!s)continue;
      const v=s.value[r];
      if(ref){n++;if(v<300)wins++}
      rows.push(['<b class="'+t.toLowerCase()+'">'+label(t)+'</b>',ref?short(ref):'<b>Median MW</b>', signed(s.mw,1),
        s.kind==='edge'?'Edge '+signed(s.at)+' · '+signed(s.excess)+' excess':s.bracket.join(' to '),
        resultCell(v,base),signed(base-v,2),base>0?fmt(100*(base-v)/base)+'%':'—',
        !lev[0].already&&lev[0].mw!=null?signed(s.mw-lev[0].mw,1):'—',money(E.quarter(day).pd(v,j),5),
        money(s.stress?.[r],2)+(s.clipped?' †':''),money(E.quarter(day).pd(s.stress?.[r],j),5),s.unpriced?signed(s.unpriced):'—']);
    }
    headline.push(field(t+' · below $300',wins+' / '+n));
  }
  return '<div id="interval">'+panel(region(r)+' · '+E.clock(j)+' ending',
    '<div class="cards">'+field('Raw PD',money(base,2))+lev.map((t,i)=>field('MW tests for $'+[300,'1k','5k'][i],thresholdText(t))).join('')+
    headline.join('')+(a?field('Dispatch mean',money(a.price,2))+field('All six < $300',a.below?'Yes':'No'):'')+'</div>'+
    table(['Measure','Stack','Shift MW','MW points','Price','Drop $','Drop %','Margin MW','Quarter add $/MWh','Stress price','Stress quarter add $/MWh','Unpriced MW'],rows)+
    overview('Positive MW means more cheap supply. Margin is relative to the first tested point below $300. Between tests, single-value summaries use the endpoint nearer zero MW. Agreement counts are scenarios, not probabilities. * Non-monotonic curve. † Stress price clipped. Edge uses the final published point.')+
    (a?overview('Dispatch · '+D.days[day].actual[j][r].map(x=>money(x,2)).join('  /  ')+' · Actual quarter add '+money(a.cap,5)+'/MWh'):''),
    code(1)+code(2)+code(3))+'</div>';
}
function outlook() {
  const cards=R.map((_,reg)=>{
    const x=run.points.map(pt=>pt.j);
    const series=[run.points.map(pt=>pt.z[0][reg]),...['A','B'].map(t=>run.points.map(pt=>lookup(run,pt,reg,t)?.value[reg]??null))];
    const titles=['Raw PD','A · Repriced','B · Net cheap'];
    const traces=series.map((ys,i)=>line(x,ys,titles[i],i,{text:x.map(E.clock),hovertemplate:'%{text} · $%{y:,.2f}<extra>'+titles[i]+'</extra>'}));
    const totals=series.map((ys,i)=>'<div><b class="'+['raw','a','b'][i]+'">'+titles[i]+'</b><div class="hero">'+money(E.quarter(day).profile(ys,x),4)+'</div><small>'+money(E.mean(ys),2)+' avg · '+ys.filter(y=>y>300).length+' high</small></div>').join('');
    return panel(region(reg)+' <span class="kicker"> &nbsp; Quarter add $/MWh</span>',
      '<div class="totals">'+totals+'</div>'+
      plot(traces,{xaxis:timeAxis,yaxis:{tickprefix:'$',tickformat:',.0f'},shapes:[{type:'line',x0:1,x1:48,y0:300,y1:300,line:{dash:'dot',color:'#7890a2',width:1}}]},q=>pick(q.x,reg),218)+
      legend(titles)+overview('Synthetic median MW by period, grid point toward zero. Peak PD '+money(Math.max(...series[0]),2)+' · '+x.length+' half-hours · Click the price curve to inspect a delivery.'),
      '<span class="chip">'+series[0].filter(v=>v>300).length+' above $300</span>');
  });
  const a=xrows('A'),b=xrows('B');
  const ledger=a.map((x,i)=>[x.end,resultCell(x.base,x.base),signed(x.mw),resultCell(x.price,x.base),money(x.cap,5),
    signed(b[i].mw),resultCell(b[i].price,x.base),money(b[i].cap,5),thresholdText(E.threshold(E.curve(run.points[i],r),r)),
    [x,b[i]].filter(v=>v.kind==='edge').map(v=>v.measure).join(' + ')||'—',money(x.actual,2)]);
  const detail=[];
  for(const t of ['A','B']) for(const ref of [...refs,null]){
    const list=xrows(t,ref);
    detail.push([label(t),ref?short(ref):'Median MW',money(E.mean(list.map(x=>x.price)),2),
       money(Math.max(...list.map(x=>x.price??NaN))),list.filter(x=>x.price>300).length,money(E.total(list.map(x=>x.cap)),4),
       list.filter(x=>x.kind==='edge').length,money(E.total(list.map(x=>x.stress_cap??x.cap)),4)]);
  }
  return panel(region(r)+' · MW shifts by half-hour','<div id="periods"></div>')+
    grid(...cards)+panel(region(r)+' · Synthetic median by delivery',overview('Click a row to inspect both views. High means above $300/MWh. Edge marks a shift outside the published grid.')+
    table(['End','Raw PD','A MW','A grid price','A quarter add $/MWh','B MW','B price','B quarter add $/MWh','MW tests for $300','Edge','Actual mean'],ledger,run.points.map(pt=>pt.j)),code(4))+
    interval()+grid(...['A','B'].map(t=>{
      const lines=['Base',...refs.map(short),'Median'];
      const profiles=[a.map(x=>x.base),...[...refs,null].map(ref=>xrows(t,ref).map(x=>x.price))];
      return panel(region(r)+' · '+label(t),plot(profiles.map((values,i)=>line(a.map(x=>x.period),values,lines[i],i,
        i===lines.length-1?{line:{width:3,color:colors[i],dash:'dot'}}:{})),
        {xaxis:timeAxis,yaxis:{tickprefix:'$'}},q=>pick(q.x))+legend(lines));
    }))+panel(region(r)+' · Whole profile',table(['Case','Repeat','Avg price','Peak','Above $300','Quarter add $/MWh','Edge rows','Stress quarter add $/MWh'],detail)+
      overview('Stress replaces edge prices only for relief beyond 500 MW and stops at 1,000 MW. Scenarios use the same clock time on all three dates, including quiet periods.'));
}
function evolution() {
  const hist=runs.map((u,i)=>({u,i,pt:u.points.find(v=>v.j===j)})).filter(z=>z.pt);
  const trials=Array.from(new Set([0,hist.length-2,hist.length-1,hist.findIndex(x=>x.u===run)])).filter(i=>i>=0).map(i=>hist[i]);
  const labels=trials.map(t=>t.u.issue.slice(5,16));
  const curves=trials.map((z,i)=>line(E.grid,E.curve(z.pt,r).map(a=>a[r]),labels[i],i,{mode:'markers'}));
  const metric=+state.metric;
  const z=runs.map(u=>points.map(n=>{
    const v=u.points.find(pt=>pt.j===n);
    if(!v)return null;
    if(!metric)return v.z[0][r];
    return E.threshold(E.curve(v,r),r).mw??550;
  }));
  const heat=plot([{type:'heatmap',z,x:points,y:runs.map(x=>x.issue.slice(5,16)),colorscale:[[0,'#e1f5ef'],[.26,'#76c3b7'],[.52,'#326280'],[.82,'#d47948'],[1,'#842d2b']],
    hovertemplate:'Issue %{y}<br>Period %{x} · %{z:,.1f}<extra></extra>',colorbar:{thickness:10,len:.96},hoverongaps:false}],
    {xaxis:timeAxis,yaxis:{type:'category',autorange:'reversed',nticks:10},hovermode:'closest'},q=>{
      const idx=runs.findIndex(u=>u.issue.slice(5,16)===q.y);if(idx>=0){state.idx=idx;state.j=q.x;render()}
    },Math.min(590,225+runs.length*5));
  const selected=hist.map(({u,pt})=>[u.issue.slice(5,16),money(pt.z[0][r],2),...['A','B'].flatMap(t=>{
    const s=lookup(u,pt,r,t,null,false),f=lookup(u,pt,r,t,null,true);
    return [signed(s?.mw),money(s?.value[r],2),money(f?.value[r],2)];
  }),thresholdText(E.threshold(E.curve(pt,r),r))]);
  const common=runs.at(-1).points.map(t=>t.j);
  const capLines=['PD','A','B'].map((t,i)=>line(runs.map(u=>u.issue.slice(5,16)),runs.map(u=>
    E.quarter(day).profile(u.points.filter(v=>common.includes(v.j)).map(pt=>i?lookup(u,pt,r,t)?.value[r]:pt.z[0][r]),common)),t,i));
  const byRun=hist.map(({u,pt})=>{
    const dyn=lookup(u,pt,r,state.type,null,false)?.value[r], fixed=lookup(u,pt,r,state.type,null,true)?.value[r];
    const first=hist[0], v0=lookup(first.u,first.pt,r,state.type,null,true)?.value[r], delta=pt.z[0][r]-first.pt.z[0][r];
    return [u.issue.slice(5,16),signed(delta,2),signed(fixed-v0-delta,2),signed(dyn-fixed,2),signed(dyn-v0,2)];
  });
  return panel(region(r)+' · Run history',overview('NEM delivery time across columns. Select a cell to change the run and delivery. Blank cells were no longer forward. In MW view, 550 denotes no tested crossing through 500 MW.')+heat,
    sel('metric','Colour by',[[0,'Raw price'],[1,'MW tests for $300']]))+
    grid(panel(E.clock(j)+' · Price response',overview('X is local supply relief in MW. Y is the regional price.')+
      plot(curves,{yaxis:{tickprefix:'$'},xaxis:{tickvals:E.grid,tickangle:-40}})+legend(labels)),
    panel('Quarter payout contribution across issues',overview('Same '+common.length+' deliveries still forward at the latest issue. Each issue shows its own contribution estimate for these periods in AUD/MWh.')+
      plot(capLines,{yaxis:{tickprefix:'$'},xaxis:{type:'category',nticks:6}})+legend(['Raw PD','A','B'])))+
    panel('Remaining versus frozen',table(['Issue','Raw PD','A MW','A dynamic','A frozen','B MW','B dynamic','B frozen','MW tests for $300'],selected.reverse()))+
    panel('Price change since opening',overview('Hold the opening shift constant to isolate changes in curve shape. The remaining difference comes from updated MW.')+
      table(['Issue','Base change','Curve shape','MW change effect','Total Δ $/MWh'],byRun.reverse()),controlsType());
}

function stacks() {
  const k=state.freeze?-31:run.k;
  const summary=D.refs.map(d=>{
    const x=E.profile(D,d,r,j,k);
    return [short(d),x?.seq??'—',x?.units.length??'—',x?.eligible??'—',signed(x?.A,1),signed(x?.B,1),
      money(lookup(run,p,r,'A',d)?.value[r],2),money(lookup(run,p,r,'B',d)?.value[r],2)];
  });
  const header=panel(region(r)+' · '+E.clock(j)+' historical supply',overview('All reference profiles are visible. Scenario prices use only eligible days for the selected replay.')+
    table(['Date','Historical run','Paired units','Matched final','A MW','B MW','A price','B price'],summary),
    sel('ref','Inspect stack',D.refs.map(d=>[d,d])));
  const obj=D.history[state.ref], record=E.profile(D,state.ref,r,j,k);
  if(!record)return header+'<p>Profile unavailable for the selected run.</p>';
  let pairs=record.units.map(([uid,b,a,A,B])=>{
    const [fuel,who,plant]=obj.units[uid],before=obj.ladders[b],after=obj.ladders[a];
    return {uid,fuel,who,plant,before,after,A,B};
  }).sort((x,y)=>Math.abs(y.B)+y.A-Math.abs(x.B)-x.A);
  function options(field){
    const vals=['All',...new Set(pairs.map(x=>x[field]))];
    if(!vals.includes(state[field]))state[field]='All';
    return vals.map(v=>[v,v]);
  }
  const fuels=options('fuel'),firms=options('who');
  if(!firms.some(v=>v[0]===state.portfolio))state.portfolio='All';
  pairs=pairs.filter(x=>(state.fuel==='All'||state.fuel===x.fuel)&&(state.portfolio==='All'||state.portfolio===x.who));
  const unit=pairs.find(x=>x.uid===state.unit)||pairs[0];
  const beforeLow=a=>Math.min(a[1],a[2].reduce((s,x,i)=>s+(x<300?a[3][i]:0),0));
  const agg=panel('Matched generators',overview('Only verified conventional generation. A excludes ambiguous repricing. B includes changes in maximum availability.')+
    table(['Unit','Fuel','Portfolio','A MW','B MW','PD < $300','Final < $300','PD max','Final max'],pairs.map(x=>
      ['<button data-unit="'+esc(x.uid)+'">'+esc(x.uid)+'</button>',esc(x.fuel),esc(x.who),signed(x.A),signed(x.B),
       fmt(beforeLow(x.before)),fmt(beforeLow(x.after)),fmt(x.before[1]),fmt(x.after[1])]))+
    overview(pairs.length+' units selected · A '+signed(sum(pairs.map(x=>x.A)))+' MW · B '+signed(sum(pairs.map(x=>x.B)))+' MW'),
    sel('fuel','Technology',fuels)+sel('portfolio','Portfolio',firms));
  tabRows=pairs.map(x=>({date:state.ref,seq:record.seq,unit:x.uid,portfolio:x.who,fuel:x.fuel,A:x.A,B:x.B,before:JSON.stringify(x.before),after:JSON.stringify(x.after)}));
  const ladder=unit?'<div id="unit">'+panel(esc(unit.uid)+' · '+esc(unit.plant),overview('PD offer '+unit.before[0]+' · Interval-six offer '+unit.after[0])+
     table(['Band','PD $','PD MW','Final $','Final MW'],unit.before[2].map((v,i)=>[i+1,money(v,2),fmt(unit.before[3][i]),money(unit.after[2][i],2),fmt(unit.after[3][i])])) )+'</div>':'';
  return header+agg+grid(ladder,panel('Battery dispatch targets',overview('Signed cleared MW, separate from generator offers. Missing values stay blank. Manual battery relief is available in the playground.')+
    table(['Unit','PD MW','Final MW','Change'],record.battery.map(([id,x,y])=>[esc(id),fmt(x),fmt(y),x==null||y==null?'—':signed(y-x,1)]))));
}
function paired(q,n,base) {
  const combo=E.joint(base,q?.value,n?.value,r,D.limits);
  if(!combo)return [];
  return [['Additive estimate',combo.add],...(combo.strong?[[region(combo.winner)+' dominates',combo.strong]]:[])];
}
function jointPanel(q,n,showPublished=true) {
  const base=p.z[0],joint=E.joint(base,q?.value,n?.value,r,D.limits);
  if(!joint)return '<div class="warn">Both regional inputs are needed.</div>';
  const rows=[['Base',base],['QLD only · '+signed(q.at)+' MW',q.value],['NSW only · '+signed(n.at)+' MW',n.value],
     ...paired(q,n,base)];
  if(showPublished)rows.push(...['25 · load up','26 · load down','27 · load up','28 · load down'].map((s,i)=>[s,p.z[15+i]]));
  const columns=['Scenario','QLD $','NSW $','QNI','Directlink','VNI','PEC','Δ QLD imports','Δ NSW imports'];
  const view=rows.map(([name,v])=>{
    const delta=v.map((x,i)=>x-base[i]);
    return [name,money(v[0],2),money(v[1],2),...v.slice(2).map(x=>fmt(x)),signed(delta[2]+delta[3],1),signed(delta[4]-delta[2]-delta[3]-delta[5],1)];
  });
  tabRows=rows.map(([scenario,v])=>({scenario,...Object.fromEntries(E.names.map((s,i)=>[s,v[i]]))}));
  return (joint.invalid?'<div class="warn">Additive price outside market bounds suppressed. Both shocks may remove the same scarcity.</div>':'')+
   (joint.opposite?'<div class="warn">Opposing responses in '+region(r)+' · strongest-single range '+joint.range.map(v=>money(v,2)).join(' to ')+'.</div>':'')+
   (q.excess||n.excess?'<div class="warn">Joint estimates use the published edge. QLD excess '+signed(q.excess)+' MW · NSW excess '+signed(n.excess)+' MW.</div>':'')+
   table(columns,view)+overview('Positive native flow is NSW → QLD on QNI and Directlink, VIC → NSW on VNI and NSW → SA on PEC. Import changes use signed flows before loss allocation. The stronger response is selected by '+region(r)+' price and carries its own flows. Joint results are approximations.')+
   (showPublished?overview('AEMO 25/26 change NSW, QLD, SA and VIC demand by ±200, ±100, ±50 and ±100 MW. Scenarios 27/28 double those shifts. These are independent comparisons.'):'');
}
function interconnectors(){
  const ref=state.shock==='median'?null:state.shock;
  const q=lookup(run,p,0,state.type,ref),n=lookup(run,p,1,state.type,ref);
  const h=runs.map(u=>[u,u.points.find(x=>x.j===j)]).filter(z=>z[1]);
  const selection=Array.from(new Set([h[0],h.at(-2),h.at(-1),h.find(z=>z[0]===run)])).filter(Boolean);
  const cards=[0,1].map(reg=>panel(region(reg)+' relief · '+E.names[state.link],
    overview('Flow MW versus local relief MW')+
    plot(selection.map(([u,pt],i)=>line(E.grid,E.curve(pt,reg).map(x=>x[state.link]),u.issue.slice(5,16),i,{mode:'markers'})),
      {xaxis:{tickvals:E.grid,tickangle:-40}})+legend(selection.map(([u])=>u.issue.slice(5,16)))));
  return panel('Coupled price and flow responses · '+E.clock(j),jointPanel(q,n),
      controlsType()+sel('shock','Replay',[['median','Median'],...refs.map(d=>[d,d])]))+
    panel('Interconnector sensitivity',overview('Flows describe the response already included in AEMO prices. No second import adjustment is applied. These are dispatch solutions, not secure transfer capacities.'),
      sel('link','Link',E.names.map((n,i)=>[i,n]).slice(2)))+grid(...cards)+
    panel('Change since the opening run',table(['Issue','Base flow','QLD shift','Flow Δ','NSW shift','Flow Δ','Additive flow'],h.map(([u,pt])=>{
      const x=lookup(u,pt,0,state.type,ref),y=lookup(u,pt,1,state.type,ref),i=state.link,b=pt.z[0][i];
      return [u.issue.slice(5,16),fmt(b),signed(x?.at),signed(x?.value[i]-b,1),signed(y?.at),signed(y?.value[i]-b,1),fmt(x?.value[i]+y?.value[i]-b)];
    }).reverse()));
}
function custom(){
  const clock=points.map(n=>[n,E.clock(n)]),inc=pt=>pt.j>=state.start&&pt.j<=state.end;
  const customValue=(pt,reg)=>{
    const m=inc(pt)?(reg?state.ng+state.nb:state.qg+state.qb):0;
    return state.base==='raw'?E.evaluate(E.curve(pt,reg),m,D.limits):lookup(run,pt,reg,state.type,state.base==='median'?null:state.base,!!state.freeze,m);
  };
  const config=panel('Build a MW scenario',overview('Enter signed changes to the selected starting profile. Positive generator MW or net battery injection relieves scarcity. Negative values add pressure. Inputs apply only to the selected interval-ending range.')+
    '<div class="line">'+sel('base','Start from',[['raw','Zero shift'],['median','Median MW'],...refs.map(d=>[d,d])])+controlsType()+
    sel('start','First end',clock)+sel('end','Last end',clock)+'<button data-reset="1">Reset MW</button></div><div class="line">'+
    num('qg','QLD generation')+num('qb','QLD battery')+num('ng','NSW generation')+num('nb','NSW battery')+'</div>');
  const cards=[0,1].map(reg=>{
    const X=run.points.map(pt=>pt.j),s=run.points.map(pt=>customValue(pt,reg));
    const ys=run.points.map(pt=>pt.z[0][reg]),v=s.map(z=>z?.value[reg]),w=s.map(z=>z?.stress?.[reg]??z?.value[reg]);
    return panel(region(reg)+' · Local shock','<div class="cards">'+[ys,v,w].map((a,i)=>field(['PD quarter add','Custom quarter add','Stress quarter add'][i]+' $/MWh',money(E.quarter(day).profile(a,X),4))).join('')+'</div>'+
      plot([ys,v,w].map((a,i)=>line(X,a,['PD','Custom','Stress'][i],i,i===2?{line:{dash:'dot',color:colors[2]}}:{})),{xaxis:timeAxis,yaxis:{tickprefix:'$'}},x=>pick(x.x,reg))+legend(['PD','Custom','Stress']));
  });
  const detail=jointPanel(customValue(p,0),customValue(p,1),false);
  tabRows=run.points.map(pt=>{
    const a=customValue(pt,0),b=customValue(pt,1),c=E.joint(pt.z[0],a?.value,b?.value,r,D.limits);
    return {end:E.clock(pt.j),qMW:a?.mw,qPrice:a?.value[0],qStress:a?.stress?.[0],nMW:b?.mw,nPrice:b?.value[1],
      nStress:b?.stress?.[1],qAdd:c?.add[0],nAdd:c?.add[1],flag:c?.opposite?'Opposed':c?.invalid?'Bounds':''};
  });
  return config+grid(...cards)+panel('Custom response · '+E.clock(j),detail)+panel('Half-hour scenarios',table(
    ['End','QLD MW','QLD $','Stress $','NSW MW','NSW $','Stress $','QLD joint $','NSW joint $','Flag'],
    tabRows.map(x=>[x.end,signed(x.qMW),money(x.qPrice,2),money(x.qStress,2),signed(x.nMW),money(x.nPrice,2),money(x.nStress,2),money(x.qAdd,2),money(x.nAdd,2),x.flag]),run.points.map(pt=>pt.j)));
}

function validation(){
  const sub=runs.flatMap(u=>E.rows(D,day,u,state.type,!!state.freeze)).filter(x=>x.region===R[r]&&x.actual!=null&&x.basis!=='late backfill'&&x.price!=null&&
    (state.range==='All'||(state.range==='Grid'?x.kind!=='edge':state.range==='Edge'?x.kind==='edge':x.stress!=null)));
  tabRows=sub;

  const desc=D.refs.includes(day)?'Hindsight replay · this day’s own remaining MW are applied to each of its curves.':day===D.hold?
    'Holdout by publication proxy · the first two days are used until all three were published. Repeated runs are correlated.':
    'Forward replay · only completed deliveries are scored. Runs received after the block began are excluded.';
  const head=panel('Dispatch comparisons',overview(desc)+overview('Choose a trading day above. A washout requires an original PD above $300 and all six dispatch prices below $300. Each available run and delivery counts once.'),
    controlsType()+sel('range','Coverage',['All','Grid','Edge','Stress'].map(x=>[x,x])));
  if(!sub.length)return head+panel('No settled observations','<p>For the historical checks choose '+D.refs.map(short).join(', ')+(D.hold?' or '+short(D.hold):'')+' in Trading day.</p>');
  const columns=['Group','Pairs','PD MAE','Case MAE','Bias','Quarter add MAE $/MWh','Spikes','Recall','Precision','False calls'];
  const score=(s,a)=>{
    const x=E.metrics(a,state.range==='Stress');
    return [s,x.n,money(x.rawMAE,2),money(x.mae,2),signed(x.bias,2),money(x.capMAE,6),x.spikes,
      x.recall!=null?fmt(x.recall*100)+'%':'—',x.precision!=null?fmt(x.precision*100)+'%':'—',x.falseAlerts];
  };
  const ic=E.names.slice(2).map(n=>{
    const a=sub.filter(x=>Number.isFinite(x[n+'_actual'])&&x[n]!=null);
    const mae=field=>E.mean(a.map(x=>Math.abs(x[field]-x[n+'_actual'])));
    return [n,a.length,fmt(mae(n+'_base')),fmt(mae(n))];
  });
  const half=xrows(state.type),series=[half.map(x=>x.base),half.map(x=>state.range==='Stress'?x.stress:x.price),half.map(x=>x.actual)];
  return head+grid(panel('Selected issue · '+region(r),plot(series.map((y,i)=>line(half.map(x=>x.period),y,['Raw','Case','Actual'][i],i)),{xaxis:timeAxis,yaxis:{tickprefix:'$'}})+legend(['Raw','Case','Actual'])),
    panel('Flow MAE · MW',table(['Link','Pairs','Raw','Grid case'],ic)+overview('Each dip or rise is compared with the mean of six native flow observations. Flow errors always use published-range estimates.')))+
    panel('Lead to block start',table(columns,[score('All leads',sub),...E.bands.map(b=>score(b,sub.filter(x=>x.band===b)))]))+
    panel('Delivery periods',table(columns,points.map(n=>score(E.clock(n),sub.filter(x=>x.period===n)))))+
    panel('Observed outcomes · selected run',table(['End','PD','MW','Adjusted','Actual','Highest','Actual quarter add $/MWh','All six < $300','Ref. days'],half.map(x=>[x.end,money(x.base,2),signed(x.mw),money(x.price,2),money(x.actual,2),money(x.actual_max,2),money(x.actual_cap,5),x.washed==null?'—':x.washed?'Yes':'No',x.reference])));
}
function sources(){
  tabRows=D.sources;
  return panel('Method and coverage',
    '<p>One MW of additional cheap generation is modelled as one MW less local demand. Actual generators have different locations, ramp rates and constraints. These scenarios do not solve dispatch or estimate a calibrated probability.</p>'+
    '<p>Case A counts the minimum within-unit volume moved from strictly above to strictly below $300. Case B subtracts original supply below $300 from final supply below $300, applying each offer’s maximum availability. Never sum the cases. Reference offers use the same clock period and native forecast lead, compared with interval six. Batteries are excluded.</p>'+
    '<p>Published scenario IDs in order of −1,000 to +500 MW relief are 35, 33, 31, 29, base, 30, 32, 34 for QLD and 7, 5, 3, 1, base, 2, 4, 6 for NSW. Single prices use the published point nearer zero MW. Only a tested price strictly below the strike counts. The median combines different source days. Curves can reverse.</p>'+
    '<p>Quarter contribution sums each five-minute excess above $300 divided by all five-minute slots in the calendar quarter. PD assumes the same price in all six slots. Each run is a separate forecast. Prices are bounded in the separate extrapolated stress only, from −$1,000 to $23,200. A single shock changes both regional prices and all four flows. Joint estimates may double-count common scarcity.</p>'+
    '<p>Historical issues use file creation times as publication proxies. Local receipt records ingestion here. Only runs received before delivery and with all required inputs available qualify for forward use. The time selector shows the later of the two file headers. The monitor retains earlier backfilled runs separately from realised outcomes.</p>'+
    table(['Day','Use','Run pairs','Missing slots','Pending','Stack published'],Object.entries(D.days).map(([d,v])=>[d,d===D.target?'Target':d===D.hold?'Holdout':'Hindsight',v.runs.length,v.gaps.join(', ')||'None',v.pending.length,D.history[d]?.published||'—']))+
    '<p>'+D.conflicts+' conflicting keys · '+D.errors.length+' source errors. Native scenario results use the pricing run, intervention 0.</p>'+
    D.errors.map(err=>'<p>'+esc(err)+'</p>').join(''))+
    panel('Source register · '+D.sources.length+' files',overview('Selected pair · '+esc(run.pd)+' / '+esc(run.sens))+
      table(['Product','Created','Received','Source archive','SHA-256'],D.sources.map(x=>[x.kind,x.issue||'Nested ZIP',x.receipt,'<a href="'+esc(x.url)+'" target="_blank" rel="noopener">'+esc(x.file)+'</a>',x.sha256])));
}
function render() {
  for(const chart of charts) if($(chart.id))Plotly.purge(chart.id);
  charts.length=0;
  day=state.day; r=state.r;
  runs=D.days[day].runs;run=runs[state.idx]||runs.at(-1);
  p=run.points.find(x=>x.j===state.j)||run.points.reduce((a,b)=>b.z[0][r]>a.z[0][r]?b:a);
  j=state.j=p.j;refs=E.refs(D,day,run);local=E.curve(p,r);
  if(!refs.includes(state.shock))state.shock='median';
  if(!refs.includes(state.base)&&state.base!=='raw')state.base='median';
  xrows=(t,d=null)=>E.rows(D,day,run,t,!!state.freeze,d).filter(x=>x.region===R[r]);
  try{sessionStorage.setItem(storage,JSON.stringify(state))}catch{}
  $('stamp').textContent='Trading day '+day+'  ·  NEM UTC+10  /  '+runs.length+' paired runs';
  $('status').innerHTML='<strong>'+esc(run.issue)+' NEM</strong><br>Run '+run.seq+' · received '+run.receipt;
  $('tabs').innerHTML=tabs.map((s,i)=>'<button class="'+(i===state.tab?'active':'')+'" data-tab="'+i+'">'+s+'</button>').join('');
  $('controls').innerHTML=sel('day','Trading day',Object.keys(D.days).reverse().map(d=>[d,short(d)+(d===D.target?' · target':d===D.hold?' · holdout':' · replay')]))+
    sel('idx','Paired issue',[[-1,'Latest · '+runs.at(-1).issue.slice(11,16)],...runs.map((u,i)=>[i,u.issue.slice(5,16)]).reverse()])+
    sel('r','Region',[[0,'QLD'],[1,'NSW']])+sel('j','Delivery end',run.points.map(pt=>[pt.j,E.clock(pt.j)]))+
    sel('freeze','Stack timing',[[0,'Remaining MW'],[1,'Frozen opening']])+
    '<div class="right"><button class="download" id="csv">↓ Export CSV</button></div>';
  const issue=D.days[day];
  const brief=D.refs.includes(day)?'Hindsight · own observed MW replay':day===D.hold?'Holdout by publication time · '+refs.map(short).join(' / '):
    refs.length?'Observed offer shifts on '+refs.map(short).join('  /  ')+' · Replayed independently against the selected PD run':'No complete reference set had been published at this issue';
  const late=xrows('A').filter(x=>x.basis==='late backfill').length;
  $('alerts').innerHTML=(issue.gaps.length||issue.pending.length||D.errors.length?'<div class="warn">'+issue.gaps.length+' missing slots · '+issue.pending.length+' incomplete pairs · '+D.errors.length+' source errors. Last complete pair shown by default.</div>':'')+
    (late?'<div class="warn">'+late+' backfilled periods were received after gate and are excluded from forward scores.</div>':'')+
    '<div class="note">'+E.quarter(day).label+' cap payout · $/MWh added by covered deliveries only · '+E.quarter(day).intervals.toLocaleString('en-AU')+' five-minute intervals in the quarter. '+(E.quarter(day).last===40?'Next-quarter intervals after midnight are excluded. ':'')+brief+' · '+(state.freeze?'Frozen opening profile':'Matched by time to delivery')+' · '+(state.tab===0?'A and B are alternatives. ':'')+
     (run.points.length<48?'Remaining half-hours only.':'')+'</div>';
  tabRows=['A','B'].flatMap(t=>[null,...refs].flatMap(d=>E.rows(D,day,run,t,!!state.freeze,d)));
  $('main').innerHTML=[outlook,evolution,stacks,interconnectors,custom,validation,sources][state.tab]();
  if(state.tab===0)IntervalView.mount($('periods'),{
    day,seq:run.seq,issued:run.issue,period:j,dates:refs,units:D.history[D.refs[0]].units,
    mode:state.freeze?'Frozen':'Remaining',rows:IntervalView.liveRows(D,day,run,r,!!state.freeze)
  });
  $('csv').onclick=()=>csv(tabRows,day+'-'+run.seq+'-'+tabs[state.tab]);
  paint();
  const picked=document.querySelector('tr.sel');
  if(picked)picked.parentElement.parentElement.parentElement.scrollTop=Math.max(0,picked.offsetTop-picked.closest('.scroll').offsetTop-125);
}
document.addEventListener('change',e=>{
  const k=e.target.dataset.state;
  if(!k)return;
  state[k]=typeof state[k]==='number'?Number(e.target.value):e.target.value;
  if(k==='day'){state.idx=-1;state.j=null}
  if(k==='start'&&state.start>state.end)state.end=state.start;
  if(k==='end'&&state.end<state.start)state.start=state.end;
  render();
});
document.addEventListener('click',e=>{
  const target=e.target.closest('[data-tab],[data-pick],[data-reset],[data-unit]');
  if(!target)return;
  const x=target.dataset;
  if(x.tab!==undefined){state.tab=+x.tab;render();window.scrollTo(0,0)}
  else if(x.pick)pick(+x.pick);
  else if(x.reset){Object.assign(state,{qg:0,qb:0,ng:0,nb:0});render()}
  else if(x.unit){state.unit=x.unit;render();$('unit').scrollIntoView({block:'center'})}
});
document.addEventListener('keydown',e=>{if(e.key==='Enter'&&e.target.dataset.pick)e.target.click()});
render();
})().catch(err=>{document.getElementById('main').textContent='Could not open the evidence. '+err.message;console.error(err)});
