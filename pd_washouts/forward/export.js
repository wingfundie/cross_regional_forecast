// Batch exports use exactly the browser's arithmetic.
const fs = require('node:fs'), path = require('node:path'), zlib = require('node:zlib');
const E = require('./engine.js');
const dir=process.argv[2];
const D=JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(dir,'evidence.json.gz'))));
const csv=val=>val==null?'':typeof val==='number'?String(+val.toFixed(6)):'"'+String(val).replaceAll('"','""')+'"';
function write(name,records) {
  if(!records.length)return;
  const keys=Object.keys(records[0]);
  const data=[keys.join(','),...records.map(x=>keys.map(k=>csv(x[k])).join(','))];
  fs.writeFileSync(path.join(dir,name),data.join('\r\n')+'\r\n');
}
const f=x=>x==null?'—':x.toLocaleString('en-AU',{minimumFractionDigits:2,maximumFractionDigits:2});
const target=D.days[D.target], latest=target.runs.at(-1);
const stats=[],forward=[],valid=[],history=[],performance=[];
const md=['# QLD and NSW · PD washout monitor', '',
  'Trading day **'+D.target+'** · NEM time (UTC+10) · Interval ending · Prices and caps in AUD/MWh',
  '', 'Run **'+latest.seq+'** · Paired publication proxy '+latest.issue+' · Local receipt '+latest.receipt+'.',
  '', 'Reference stacks are '+D.refs.join(', ')+'. Both cases use the offer effective at interval six. A is the minimum repriced from above to below $300. B is the signed change in supply below $300 after maximum availability. The columns are independent scenarios.',
  '', '## Latest outlook', '',
  'The table covers '+latest.points.length+' forecast half-hours. Edge values use the last published point. The separate stress replaces those prices only where relief exceeds 500 MW. Each regional shock is independent.',
  '', 'Cap is the positive excess over $300/MWh averaged across every covered interval, including zeros. Realised cap uses the six five-minute excesses separately.',
  '', '| Region | Case | Average | Peak | Above $300 | Cap $/MWh | Edge rows | Stress cap $/MWh |',
  '| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |'];
for(const [day,obj] of Object.entries(D.days)) {
  for(const run of obj.runs) {
    for(const type of ['A','B']) for(const frozen of [false,true]) {
      const rows=E.rows(D,day,run,type,frozen);
      if(day===D.target) {
        forward.push(...rows);
        for(const ref of D.refs) forward.push(...E.rows(D,day,run,type,frozen,ref));
      }
      if(rows.some(x=>x.actual!=null)) valid.push(...rows);
      for(const region of E.regions) {
        const sub=rows.filter(x=>x.region===region);
        const avg=field=>E.mean(sub.map(field));
        const labels=type==='A'&&!frozen?['PD',type]:[type];
        for(const label of labels) {
          const raw=label==='PD',pr=x=>raw?x.base:x.price;
          const average=avg(pr), peak=average==null?null:Math.max(...sub.map(pr));
          const spikes=average==null?null:sub.filter(x=>pr(x)>300).length;
          const cap=E.capRate(sub.map(pr)),edge=raw?0:sub.filter(x=>x.kind==='edge').length;
          const stress=E.capRate(sub.map(x=>raw?x.base:x.stress??x.price));
          stats.push({day,seq:run.seq,issued:run.issue,region,measure:label,mode:rows[0].mode,n:sub.length,
            average,peak,spikes,cap_unit:E.capUnit,cap,edge,stress_cap:stress});
          if(run===latest&&!frozen)md.push('| '+[region,label,f(average),f(peak),spikes??'—',f(cap),edge,f(stress)].join(' | ')+' |');
        }
      }
    }
  }
}
md.push('','## Historical checks','',
 'Each reference day uses its own remaining MW in hindsight. The holdout uses available prior days at the paired issue. Header creation is a historical publication proxy. Error measures weight each paired run and delivery once, so observations repeat across runs. Only complete sets of six dispatch prices are scored.',
 '', '| Day | Region | Case | Pairs | PD MAE | Adjusted MAE | Cap MAE $/MWh | False alerts |',
 '| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |');
for(const day of Object.keys(D.days)) for(const region of E.regions) for(const type of ['A','B']) {
  const selected=valid.filter(x=>x.day===day&&x.region===region&&x.measure===type);
  if(!selected.length)continue;
  for(const mode of ['Remaining','Frozen']) {
    const subset=selected.filter(x=>x.mode===mode);
    const partitions=[['All',subset],...E.bands.map(b=>[b,subset.filter(x=>x.band===b)]),
      ...Array.from({length:48},(_,i)=>[E.clock(i+1),subset.filter(x=>x.period===i+1)])];
    for(const [group,part] of partitions) for(const range of ['All','Grid','Edge','Stress']) {
      const sub=part.filter(x=>range==='Grid'?x.kind!=='edge':range==='Edge'?x.kind==='edge':range==='Stress'?x.stress!=null:true);
      const m=E.metrics(sub,range==='Stress');
      if(!m.n)continue;
      const flows={};
      for(const name of E.names.slice(2)){
        const paired=sub.filter(x=>x.basis!=='late backfill'&&x[name]!=null&&x[name+'_actual']!=null);
        flows[name+'_pairs']=paired.length;
        flows[name+'_base_mae']=E.mean(paired.map(x=>Math.abs(x[name+'_base']-x[name+'_actual'])));
        flows[name+'_grid_mae']=E.mean(paired.map(x=>Math.abs(x[name]-x[name+'_actual'])));
      }
      performance.push({day,region,type,mode,group,range,...m,...flows});
      if(group==='All'&&range==='All'&&mode==='Remaining')
        md.push('| '+[day,region,type,m.n,f(m.rawMAE),f(m.mae),f(m.capMAE),m.falseAlerts].join(' | ')+' |');
    }
  }
}
for(const [day,h] of Object.entries(D.history)) {
  for(const [key,x] of Object.entries(h.series)) {
    const [region,j,k]=key.split('/');
    history.push({day,region,end:E.clock(+j),slot:+k,seq:x.seq,matched:x.units.length,eligible:x.eligible,A:x.A,B:x.B});
  }
}
md.push('', '## Read the evidence', '',
 'Open [the interactive report](index.html) for the run history, generator ladders, flow scenarios and holdout. [Latest cases](latest.csv) and [run summaries](runs.csv) retain scenario values. The [source manifest](manifest.json) records raw hashes and timing.',
 '', 'Additional cheap generation is approximated by lower local demand. AEMO already solves flows under each shock. The monitor never counts flow changes as another supply shift. Linear interpolation between neighbouring points may miss discontinuities. The last segment extends to at most 1,000 MW of relief only in the stress view, with prices clipped to the configured market bounds. Joint shocks do not solve dispatch.',
 '', 'Historical outcomes and the three-day median provide scenario evidence. They do not establish a probability of washout or a validated dispatch forecast. Reported interconnector limits are dispatch outputs, not maximum secure physical transfers.');
write('latest.csv',forward.filter(x=>x.seq===latest.seq&&x.run===latest.run));
write('forward.csv',forward);
write('runs.csv',stats);
write('validation.csv',valid);
write('scores.csv',performance);
write('profiles.csv',history);
fs.writeFileSync(path.join(dir,'REPORT.md'),md.join('\n')+'\n');
