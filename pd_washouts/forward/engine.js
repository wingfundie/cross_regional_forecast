// Shared by the offline report, local dashboard, CSV exporter and tests.
const Engine = (() => {
  const regions = ['QLD1','NSW1'], grid = [-1000,-500,-200,-100,0,100,200,500];
  const names = ['QLD','NSW','QNI','Directlink','VNI','EnergyConnect'];
  const capUnit = '$/MWh';
  const capBasis = 'quarter_contribution';
  const total = a => a.length && a.every(Number.isFinite) ? a.reduce((x,y)=>x+y,0) : null;
  const contracts=new Map();
  function quarter(day) {
    if(contracts.has(day))return contracts.get(day);
    const t=Date.parse(day+'T00:00:00Z');
    if(!Number.isFinite(t))throw Error('Expected NEM delivery date');
    const year=new Date(t).getUTCFullYear(),q=Math.floor(new Date(t).getUTCMonth()/3);
    const stop=Date.UTC(year,3*q+3,1),days=(stop-Date.UTC(year,3*q,1))/86400000;
    const intervals=days*288,last=stop-t===86400000?40:48;
    const single=(price,j)=>j>last?0:Number.isFinite(price)?Math.max(0,price-300)/intervals:null;
    const pd=(price,j)=>{
      const value=single(price,j);
      return value==null?null:value*6;
    };
    const profile=(prices,periods)=>{
      if(periods.length!==prices.length)throw Error('Price and delivery counts differ');
      return total(prices.map((v,i)=>pd(v,periods[i])));
    };
    const contract={label:'Q'+(q+1)+' '+year,days,intervals,last,single,pd,profile};
    contracts.set(day,contract);
    return contract;
  }
  const mean = a => a.length && a.every(Number.isFinite) ? a.reduce((x,y)=>x+y,0)/a.length : null;

  function median(a) {
    if (!a.length || !a.every(Number.isFinite)) return null;
    const v = [...a].sort((x,y)=>x-y);
    return (v[Math.floor((v.length-1)/2)] + v[Math.floor(v.length/2)])/2;
  }
  function curve(point,r) {
    const start = r*7+1;
    return [...point.z.slice(start,start+4), point.z[0], ...point.z.slice(start+4,start+7)];
  }
  function evaluate(line,mw,limits) {
    if (!Number.isFinite(mw)) return null;
    const bounded = Math.max(grid[0],Math.min(grid.at(-1),mw));
    const i = Math.max(1,grid.findIndex(x=>x>=bounded));
    const bracket = grid.includes(bounded) ? [bounded,bounded] : [grid[i-1],grid[i]];
    const at = bracket[mw<0?1:0];
    const segment = x=>line[i-1].map((a,n)=> a+(line[i][n]-a)*(x-grid[i-1])/(grid[i]-grid[i-1]));
    const value = line[grid.indexOf(at)];
    const kind = mw!==bounded ? 'edge' : grid.includes(mw) ? 'published' : 'bracket';
    let stress=null,clipped=false;
    if (mw>500) {
      stress=segment(Math.min(1000,mw)).map((v,n)=>{
        if (n>1) return v;
        const p = Math.min(limits[1],Math.max(limits[0],v));
        if (v!==p) clipped=true;
        return p;
      });
    }
    return {mw,at,kind,value,stress,clipped,excess:mw-bounded,unpriced:mw-Math.max(-1000,Math.min(1000,mw)),bracket};
  }
  function threshold(line,r,strike=300) {
    const p=line.map(v=>v[r]);
    const nonmono=p.some((x,i)=>i && x>p[i-1]+1e-7);
    if(p[4]<strike) return {mw:0,test:0,bracket:[0,0],nonmono,already:true};
    for(let i=5;i<grid.length;i++) if(p[i]<strike) {
      return {mw:grid[i],bracket:[grid[i-1],grid[i]],
              test:grid[i],nonmono,already:false};
    }
    return {mw:null,test:null,nonmono,already:false};
  }
  function joint(base,q,n,r,limits) {
    if(!q || !n) return null;
    const a=q[r]-base[r], b=n[r]-base[r];
    const opposite=a*b<0;
    const add=base.map((x,i)=>q[i]+n[i]-x);
    const invalid=add.slice(0,2).some(x=>x<limits[0] || x>limits[1]);
    const winner=Math.abs(a)>=Math.abs(b)?0:1;
    return {add:add.map((x,i)=> i<2 && (x<limits[0]||x>limits[1]) ? null : x),
            strong:opposite?null:[q,n][winner],winner,invalid,opposite,
            range:[Math.min(q[r],n[r]),Math.max(q[r],n[r])]};
  }
  function refs(data,day,run) {
    if(data.refs.includes(day)) return [day]; // conditional historical replay
    const eligible=data.refs.filter(d=>data.history[d].published<=run.issue);
    if(day===data.hold && eligible.length===2 && eligible.every(d=>data.refs.slice(0,2).includes(d))) return eligible;
    return eligible.length===3 ? eligible : [];
  }
  function profile(data,ref,r,j,k) {
    return data.history[ref]?.series[regions[r]+'/'+j+'/'+k];
  }
  function scenario(data,day,run,p,r,type,frozen=false,ref=null,extra=0) {
    const allowed=refs(data,day,run);
    if(!allowed.length || (ref && !allowed.includes(ref))) return null;
    const values=(ref?[ref]:allowed).map(d=>profile(data,d,r,p.j,frozen?-31:run.k)?.[type]);
    const mw=median(values);
    return mw===null ? null : evaluate(curve(p,r),mw+extra,data.limits);
  }
  function settled(arr,day,j) {
    if(arr?.length!==6 || !arr.every(Number.isFinite)) return null;
    return {price:mean(arr),max:Math.max(...arr),cap:total(arr.map(p=>quarter(day).single(p,j))),below:arr.every(x=>x<300)};
  }
  function clock(j) {
    const m=(j*30+240)%1440;
    return String(Math.floor(m/60)).padStart(2,'0')+':'+String(m%60).padStart(2,'0');
  }
  const bands=['24h+','12–24h','6–12h','2–6h','<2h'];
  function rows(data,day,run,type,frozen=false,ref=null) {
    const list=[];
    const eligible=refs(data,day,run);
    const ready=[run.issue,run.receipt,...eligible.map(d=>data.history[d].receipt)].sort().at(-1);
    for(const p of run.points) for(let r=0;r<2;r++) {
      const local=curve(p,r),base=p.z[0][r], t=threshold(local,r), actual=data.days[day].actual[p.j];
      const contract=quarter(day),a=settled(actual[r],day,p.j),s=scenario(data,day,run,p,r,type,frozen,ref);
      const lead=(p.j-1-run.k)/2;
      const v=s?.value[r]??null, stress=s?.stress?.[r]??null;
      const basis=data.refs.includes(day)?'hindsight':day===data.hold?'publication proxy':
        (!s?'missing':ready<p.gate?'received before block':'late backfill');
      const row={day,region:regions[r],end:clock(p.j),period:p.j,seq:run.seq,run:run.run,issued:run.issue,
        received:run.receipt,ready,basis,gate:p.gate,nominal_lead_hours:lead,band:bands[lead>=24?0:lead>=12?1:lead>=6?2:lead>=2?3:4],
        reference:ref||refs(data,day,run).join(' / '),measure:type,mode:frozen?'Frozen':'Remaining',base,
        mw:s?.mw??null,kind:s?.kind||'missing',excess:s?.excess,unpriced:s?.unpriced,price:v,
        stress,clipped:s?.clipped,cap_unit:capUnit,cap_basis:capBasis,quarter:contract.label,quarter_intervals:contract.intervals,
        raw_cap:contract.pd(base,p.j),cap:contract.pd(v,p.j),stress_cap:contract.pd(stress,p.j),
        applied_mw:s?.at,low_mw:s?.bracket[0],high_mw:s?.bracket[1],
        low_price:s?local[grid.indexOf(s.bracket[0])][r]:null,high_price:s?local[grid.indexOf(s.bracket[1])][r]:null,
        last_test_at_or_above_300:t.already?null:(t.bracket?.[0]??500),tested_300:t.test,first_below_1000:threshold(local,r,1000).mw,
        first_below_5000:threshold(local,r,5000).mw,nonmonotone:t.nonmono,
        margin:s&&t.mw!==null&&!t.already?s.mw-t.mw:null,
        reduction:v===null?null:base-v,reduction_pct:v===null||base<=0?null:100*(base-v)/base,
        actual:a?.price??null,actual_max:a?.max??null,actual_cap:a?.cap??null,washed:a?.below??null,
        other_region_price:s?.value[1-r],stress_remaining_mw:s?.unpriced,
        pd_file:run.pd,sensitivity_file:run.sens};
      for(let i=2;i<6;i++) {
        row[names[i]+'_base']=p.z[0][i];
        row[names[i]]=s?.value[i];
        row[names[i]+'_actual']=mean(actual[i]);
      }
      list.push(row);
    }
    return list;
  }
  function metrics(rows,stress=false) {
    const valid=rows.filter(x=>x.basis!=='late backfill' && x.price!=null && x.actual!=null && (!stress||x.stress!=null));
    const price=x=>stress?x.stress:x.price;
    const spikes=valid.filter(x=>x.base>300);
    const hits=spikes.filter(x=>price(x)<300 && x.washed).length;
    const calls=spikes.filter(x=>price(x)<300).length;
    const washed=spikes.filter(x=>x.washed).length;
    const mv=fn=>mean(valid.map(fn));
    return {n:valid.length,cap_unit:capUnit,rawMAE:mv(x=>Math.abs(x.base-x.actual)),mae:mv(x=>Math.abs(price(x)-x.actual)),
      bias:mv(x=>price(x)-x.actual),capMAE:mv(x=>Math.abs((stress?x.stress_cap:x.cap)-x.actual_cap)),
      rawCapMAE:mv(x=>Math.abs(x.raw_cap-x.actual_cap)),spikes:spikes.length,hits,calls,washed,
      recall:washed?hits/washed:null,precision:calls?hits/calls:null,falseAlerts:calls-hits};
  }
  return {regions,names,grid,capUnit,capBasis,quarter,total,mean,median,curve,evaluate,threshold,joint,refs,profile,scenario,
          settled,clock,bands,rows,metrics};
})();
if(typeof module!=='undefined') module.exports=Engine;
