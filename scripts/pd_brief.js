(() => {
  'use strict';
  const id = name => document.getElementById(name);
  const b = JSON.parse(id('data').textContent);
  IntervalView.mount(id('periods'),{
    day:b.day,seq:b.seq,issued:b.issue,dates:b.refs,units:b.units,rows:b.rows,mode:'Remaining'
  });
  const number = n => n.toLocaleString('en-AU',{minimumFractionDigits:2, maximumFractionDigits:2});
  const money = v => v == null ? '—' : '$' + number(v);
  const mw = v => (v>0?'+':'') + v.toLocaleString('en-AU',{maximumFractionDigits:2});
  const esc = v => String(v??'—').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
  const date = d => new Date(d+'T00:00:00Z').toLocaleDateString('en-AU',{day:'numeric',month:'short',timeZone:'UTC'});
  const label = m => m==='A' ? 'A · Repriced' : 'B · Net available';
  const cases = ['A','B'];
  const table = (labels,rows) => '<div tabindex="0" class="table-wrap"><table><thead><tr>'+
    labels.map(x=>'<th>'+esc(x)+'</th>').join('')+'</tr></thead><tbody>'+
    rows.map(row=>'<tr>'+row.map(v=>'<td>'+esc(v)+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
  const flows = a => a.map(mw);
  const parts = s => Object.entries(s.parts).sort((a,b)=>Math.abs(b[1])-Math.abs(a[1]));
  function curveChart(row) {
    const small=window.matchMedia('(max-width:600px)').matches;
    const width=small?382:980, right=width-30;
    const lo=Math.min(0,...row.path.flat()),hi=Math.max(300,...row.path.flat());
    const X=n=>64+(right-64)*(n+1000)/1500;
    const Y=p=>220-194*(p-lo)/(hi-lo);
    const xTicks=small?[-1000,-500,0,500]:b.grid;
    const axes=Array.from({length:5},(_,i)=>{
      const p=lo+i*(hi-lo)/4;
      return '<path stroke="#fff" d="M64 '+Y(p)+'H'+right+'"/><text text-anchor="end" x="58" y="'+(Y(p)+4)+'">'+money(p).split('.')[0]+'</text>';
    }).join('')+xTicks.map(n=>'<path stroke="'+(n===0?'#9faabd':'white')+'" d="M'+X(n)+' 26V220"/><text x="'+X(n)+'" y="240" text-anchor="middle">'+mw(n)+'</text>').join('');
    const curves=row.path.map((prices,i)=>{
      const last=i===row.path.length-1;
      const pts=prices.map((p,j)=>X(b.grid[j])+','+Y(p)).join(' ');
      const colour=last?'var(--raw)':i===0?'#7959c5':'#bdc6d6';
      return '<polyline points="'+pts+'" stroke="'+colour+'" stroke-width="'+(last?3:i===0?2:1.5)+'" '+
        (i===0&&!last?'stroke-dasharray="5 4" ':'')+'fill="none"><title>'+esc(b.vintages[i].issue)+'</title></polyline>';
    }).join('');
    const dots=cases.map((m,i)=>{
      const a=row[m],px=X(Math.min(500,Math.max(-1000,a.mw)));
      return '<circle fill="'+(i?'var(--b)':'var(--a)')+'" stroke="white" stroke-width="1.5" r="'+(i?5:8)+'" cx="'+px+'" cy="'+Y(a.price)+'"><title>'+
        label(m)+' · '+mw(a.mw)+' MW · '+money(a.price)+'</title></circle>';
    }).join('');
    return '<figure><figcaption>Local price ($/MWh) by supply shift (MW)</figcaption>'+
      '<div class="key"><b>Latest</b><b>A · '+mw(row.A.mw)+' MW</b><b>B · '+mw(row.B.mw)+' MW</b>'+
      (row.path.length>1?'<span style="color:#7959c5">┄ First run</span>':'')+'</div>'+
      '<svg class="curve" viewBox="0 0 '+width+' 256" role="img" aria-label="Local price sensitivity across all paired runs">'+
      '<rect x="64" y="26" width="'+(right-64)+'" height="194" fill="#eceef5"/>'+axes+curves+
      '<path stroke="#565f6b" stroke-dasharray="3 4" d="M64 '+Y(300)+'H'+right+'"/>'+dots+'</svg>'+
      '<p class="figure-note">Left of zero is tighter supply. Right of zero is relief. The dotted line marks $300. Grey curves show intervening runs. Markers stop at the published grid limits.</p></figure>';
  }
  function render() {
    const x=b.rows.find(v=>v.region===id('reg').value&&v.j===+id('end').value);
    const r=x.region==='QLD1'?0:1;
    const estimate=cases.map(m=>{
      const a=x[m];
      return [label(m),a.dates.map(date).join(' / '),mw(a.mw),a.kind,money(a.price),money(a.cap),
        money(a.stress),money(a.other)];
    });
    const units=cases.map(m=>{
      const s=x[m];
      const list=parts(s).map(([u,val])=>[u,mw(val),b.units[u][2],b.units[u][1],b.units[u][0]]);
      return '<div class="board"><h3>'+label(m)+' · '+mw(s.mw)+' MW</h3><p class="small">'+
        s.dates.map(date).join(' / ')+' · '+s.matched.join(' / ')+' matched generators</p>'+
        (list.length?table(['DUID','MW','Station','Portfolio','Fuel'],list):'<p>No non-zero unit contributions.</p>')+'</div>';
    }).join('');
    const shockRows=x.curve.map((a,n)=>[mw(b.grid[n]),money(a[0]),money(a[1]),...flows(a.slice(2))]);
    const adjusted=cases.map(m=>{
      const a=x[m],prices=r?[a.other,a.price]:[a.price,a.other];
      return [m+' · '+mw(Math.max(-1000,Math.min(500,a.mw))),...prices.map(money),...flows(a.flows)];
    });
    const direction=x.base<300?'Already below $300':x.need===null?'No published crossing below $300':number(x.need)+' MW to $300';
    id('focus').innerHTML='<div class="callout"><strong>'+x.region+' · '+x.end+' ending</strong> &nbsp; Raw PD '+money(x.base)+'/MWh &nbsp; · &nbsp; '+direction+'</div>'+
      table(['Case','Median day','Shift MW','Pricing','Price $/MWh','Cap $/MWh','Stress price','Other region'],estimate)+
      '<p class="small">An edge price uses the nearest published point. Only a shift above +500 MW has a separate stress price. Matched MW use the sixth dispatch offer on the historical date.</p>'+
      curveChart(x)+'<div class="boards">'+units+'</div><h3>What if each reference day repeated?</h3>'+
      table(['Stack date','A MW','A price','A basis','B MW','B price','B basis'],
        b.refs.map((d,i)=>[date(d),...cases.flatMap(m=>{const a=x[m].profiles[i];return [mw(a[0]),money(a[1]),a[2]]})]))+
      '<h3>Price and interconnector response</h3><p class="small">Positive supply relief is equivalent to lower demand in the selected region. The first eight rows are published solutions. The final two use the MW applied inside the grid.</p>'+
      table(['Relief MW','QLD $/MWh','NSW $/MWh','QNI MW','Directlink MW','VNI MW','PEC MW'],[...shockRows,...adjusted])+
      '<p class="small">Native positive directions are NSW → QLD for QNI and Directlink, VIC → NSW for VNI and NSW → SA for Project EnergyConnect. Negative values reverse those directions.</p>'+
      '<h3>How the local price curve changed at '+x.end+'</h3>'+
      table(['Paired issue',...b.grid.map(n=>n===0?'Raw PD':mw(n)+' MW')],x.path.map((a,i)=>[b.vintages[i].issue.slice(11),...a.map(money)]));
  }
  id('end').replaceChildren(...b.rows.slice(0,48).map(r=>new Option(r.end,r.j)));
  id('end').value=b.rows.filter(x=>x.region===id('reg').value).reduce((a,x)=>a.base>=x.base?a:x).j;
  for(const name of ['end','reg'])id(name).onchange=render;
  window.matchMedia('(max-width:600px)').addEventListener('change',render);
  for(const [name,step] of [['prev',-1],['next',1]])id(name).onclick=()=>{
    id('end').value=1+((+id('end').value+step+47)%48);render();
  };
  for(const cell of document.querySelectorAll('[data-go]'))cell.onclick=()=>{
    [id('reg').value,id('end').value]=cell.dataset.go.split('-');
    render();id('inspect').scrollIntoView();
  };
  function download(name,rows){
    const quote=v=>'"'+String(v??'').replaceAll('"','""')+'"';
    const text=rows.map(r=>r.map(quote).join(',')).join('\r\n');
    const a=document.createElement('a');
    a.href=URL.createObjectURL(new Blob([text],{type:'text/csv;charset=utf-8'}));
    a.download='PD_'+name+'_'+b.day+'_'+b.seq+'.csv';a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),1500);
  }
  id('save').onclick=()=>download('intervals',[
    ['trading_day','end_NEM','region','seq','case','PD','shift_MW','grid_price','basis','stress_price','cap_per_MWh','median_dates','QNI','Directlink','VNI','PEC',...b.grid.map(n=>'local_price_relief_'+n)],
    ...b.rows.flatMap(x=>cases.map(m=>[b.day,x.end,x.region,b.seq,m,x.base,x[m].mw,x[m].price,x[m].kind,x[m].stress,x[m].cap,x[m].dates.join(' / '),...x[m].flows,...x.curve.map(v=>v[x.region==='QLD1'?0:1])]))]);
  id('units').onclick=()=>download('contributors',[
    ['trading_day','end_NEM','region','seq','case','median_dates','DUID','technology','portfolio','plant','MW'],
    ...b.rows.flatMap(x=>cases.flatMap(m=>parts(x[m]).map(([u,v])=>[b.day,x.end,x.region,b.seq,m,x[m].dates.join(' / '),u,...b.units[u],v])))]);
  render();
})();
