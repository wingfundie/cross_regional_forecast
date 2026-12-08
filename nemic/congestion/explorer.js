'use strict';
const $ = id => document.getElementById(id);
const q = (node, selector) => node.querySelector(selector);
const state = {catalog:null, cards:[], days:null, quarter:null, replay:null, groups:[], generation:0, replayVersion:0, quarterVersion:0};
const colours = ['#00675c', '#a75c18', '#285b98', '#835287'];
const fmt = (value, digits=1) => typeof value === 'number' && Number.isFinite(value) ? value.toLocaleString('en-AU',{maximumFractionDigits:digits}) : '—';
function node(tag, text, cls) {
  const element = document.createElement(tag);
  if (text !== undefined && text !== null) element.textContent = text;
  if (cls) element.className = cls;
  return element;
}
function option(select, value, label) { select.add(new Option(label, value)); }
function status(element, text, error=false) { element.textContent = text; element.classList.toggle('error',error); }
async function api(url, data) {
  const options = data === undefined ? {} : {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)};
  const result = await fetch(url, options);
  const body = await result.json();
  if (!result.ok) throw new Error(body.error || body.message || 'Request failed (' + result.status + ').');
  return body;
}
function save(name, data, mime='application/json') {
  const link = node('a');
  const url = URL.createObjectURL(new Blob([typeof data === 'string' ? data : JSON.stringify(data,null,2)], {type:mime}));
  link.href = url; link.download = name; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function button(label, action, cls='text') { const b=node('button',label,cls); b.type='button'; b.addEventListener('click',action); return b; }
function table(headers, rows) {
  const scroll = node('div',null,'scroll'); scroll.tabIndex=0;
  const tbl=node('table'), head=tbl.createTHead().insertRow();
  headers.forEach(h => { const th=node('th',h); th.scope='col'; head.append(th); });
  const body=tbl.createTBody();
  rows.forEach(row => {const tr=body.insertRow(); row.forEach(v => tr.insertCell().append(v instanceof Node ? v : document.createTextNode(v === null || v === undefined ? '—' : String(v))));});
  scroll.append(tbl); return scroll;
}
function details(title, content) {const d=node('details'); d.append(node('summary',title),content); return d;}
function raw(title, data) {return details(title,node('pre',JSON.stringify(data,null,2)));}
function downloadButton(title, name, data) {return button(title,()=>save(name,data));}
function indicateBusy(id, busy) {$(id).disabled=busy; $(id).setAttribute('aria-busy',String(busy));}
function invalidateDay() {state.generation++; $('day-results').hidden=true; state.days=null; status($('day-status'),'');}
function orientation(link) {const pair = state.catalog.links[link]; return Array.isArray(pair) ? pair.join(' → ') : link;}
function qniLabel(key) {
  if(key==='any')return 'Any QNI configuration';
  if(key==='unknown')return 'Unknown · coverage unavailable';
  if(key==='mixed')return 'Mixed QNI controls during the day';
  const entry=(state.catalog.qni_states||[]).find(s=>s?.id===key);
  return entry?.label||key;
}
function readCSV(content) {
  const rows=[], row=[]; let item='', quoted=false;
  const input=content.replace(/^\uFEFF/,'').replace(/\r\n?/g,'\n');
  for (let i=0;i<input.length;i++) {
    const c=input[i];
    if (c === '"') {if (quoted && input[i+1]==='"') {item+='"';i++;} else quoted=!quoted;}
    else if (!quoted && c===',') {row.push(item);item='';}
    else if (!quoted && c==='\n') {row.push(item);if (row.some(v=>v.trim()!=='')) rows.push(row.slice());row.length=0;item='';}
    else item+=c;
  }
  if (quoted) throw new Error('Incomplete CSV quote.');
  row.push(item); if(row.some(v=>v.trim()!=='')) rows.push(row);
  if(rows.length!==49) throw new Error('CSV needs a header and exactly 48 half-hour rows.');
  const [headers,...body]=rows;
  if (new Set(headers).size!==headers.length || body.some(r=>r.length!==headers.length)) throw new Error('Check duplicate, missing or extra CSV columns.');
  if(headers.includes('clock') && body.some((r,i)=>r[headers.indexOf('clock')]!==state.catalog.clock[i])) throw new Error('CSV clock order differs from the downloaded template.');
  const output={};
  headers.forEach((h,i)=>{if(h !== 'clock') output[h]=body.map(r=> r[i].trim()==='' ? null : Number(r[i]));});
  return output;
}
function validatedPaths(paths) {
  if (!paths || typeof paths!=='object') throw new Error('The uploaded file needs a paths object or CSV driver columns.');
  const required=state.catalog.drivers.map(d=>d.key);
  const extra=Object.keys(paths).filter(k=>!required.includes(k)); if(extra.length) throw new Error('Unrecognised driver columns: '+extra.join(', '));
  const result={};
  for (const key of required) {
    const v=paths[key]; if (!Array.isArray(v)||v.length!==48||!v.every(n=>typeof n==='number'&&Number.isFinite(n))) throw new Error(key+' requires 48 finite values.');
    result[key]=v.slice();
  }
  return result;
}
function drawInputs(card) {
  const wrap=q(card.el,'.regional-inputs'); wrap.replaceChildren();
  for (const region of state.catalog.regions) {
    const group=node('fieldset'); group.append(node('legend', region));
    for(const driver of state.catalog.drivers.filter(d=>d.region===region)) {
      const original=card.paths[driver.key].slice();
      const row=node('div',null,'driver-row'), sel=node('select'), label=node('label',driver.label+' ('+driver.unit+')');
      sel.id='input-'+card.i+'-'+driver.key; label.htmlFor=sel.id; option(sel,'selected','Selected path');
      for (const level of ['low','base','high']) if (Array.isArray(card.source.profiles?.[driver.key]?.[level])) option(sel,level,level[0].toUpperCase()+level.slice(1)+' profile');
      option(sel,'edit','Edit 48 values…'); const edit=node('textarea');
      edit.setAttribute('aria-label',region+' '+driver.label+' values'); edit.hidden=true; edit.value=card.paths[driver.key].join(', ');
      sel.onchange=()=>{
        invalidateDay(); edit.hidden=sel.value!=='edit';
        if(sel.value==='edit'){edit.value=card.paths[driver.key].join(', '); edit.focus();}
        else {card.paths[driver.key]=sel.value==='selected'?original.slice():card.source.profiles[driver.key][sel.value].slice();edit.value=card.paths[driver.key].join(', ');}
      };
      edit.oninput=()=>{invalidateDay(); const vals=edit.value.trim().split(/[\s,]+/).map(Number); card.paths[driver.key]=vals;
        status(q(card.el,'.path-status'),vals.length===48&&vals.every(Number.isFinite)?'Edited '+driver.label+'.':driver.label+' needs 48 finite values.',vals.length!==48||!vals.every(Number.isFinite));};
      row.append(label,sel,edit);group.append(row);
    }
    wrap.append(group);
  }
}
function unitControlUI(card, initial=[]) {
  const wrap=q(card.el,'.regional-inputs'),contents=node('div'),holder=node('div'),choices=state.catalog.unit_controls||[];
  function add(entry){
    const box=node('fieldset'),which=node('select'),shape=node('select'),constant=node('input'),values=node('textarea'),summary=node('p',null,'notes');
    const lab=(text,el)=>{const l=node('label',text);l.append(el);return l;};
    choices.forEach(u=>option(which,u.id,u.label+' · '+u.unit)); if(entry)which.value=entry.id;
    option(shape,'constant','Constant across all 48 periods');option(shape,'observed','Observed profile on source date');option(shape,'path','Enter 48 values');
    constant.type='number';constant.step='any';const l1=lab('Constant',constant),l2=lab('Half-hour path',values);
    box.className='unit-condition';which.className='unit-choice';shape.className='unit-shape';constant.className='unit-constant';values.className='unit-path';
    function updateSelection(){
      const unit=choices.find(u=>u.id===which.value);if(!unit)return;
      const observed=card.source.unit_paths?.[unit.id];shape.options[1].disabled=!Array.isArray(observed);
      if(shape.value==='observed'&&!Array.isArray(observed))shape.value='constant';
      const supply=Array.isArray(observed)?observed.join(', '):'';
      if(shape.value==='observed')values.value=supply;
      else if(shape.value==='path'&&!values.value.trim())values.value=supply;
      l1.hidden=shape.value!=='constant';l2.hidden=shape.value==='constant';values.readOnly=shape.value==='observed';
      summary.textContent=[unit.region,unit.metric,unit.unit,Number.isFinite(unit.days)?fmt(unit.days)+' days measured':''].filter(Boolean).join(' · ');
    }
    which.onchange=()=>{constant.value='';values.value='';invalidateDay();updateSelection();};shape.onchange=()=>{invalidateDay();updateSelection();};
    constant.oninput=values.oninput=invalidateDay;if(entry){shape.value='path';values.value=entry.values.join(', ');}
    box.append(lab('Unit or electrical group',which),lab('Profile',shape),l1,l2,summary,button('Remove condition',()=>{box.remove();invalidateDay();}));
    holder.append(box);updateSelection();
  }
  if(!choices.length)return;
  contents.append(node('p','Specify MW or storage MWh for named units with measured history. Each matched day must meet the additional conditions.'),holder,button('Add a unit or group',()=>{add();invalidateDay();}));
  const d=details('Condition on generators or electrical groups',contents);if(initial.length)d.open=true;wrap.closest('details').after(d);d.className='whole-day-units';
  initial.forEach(add);
}
function unitControls(card) {
  const seen=new Set();
  return Array.from(card.el.querySelectorAll('.unit-condition')).map(row=>{
    const id=q(row,'.unit-choice').value,mode=q(row,'.unit-shape').value,raw=mode==='constant'?q(row,'.unit-constant').value:q(row,'.unit-path').value;
    if(!raw.trim()||seen.has(id))throw new Error('Give each named unit a complete path and list each control once.');
    const values=mode==='constant'?Array(48).fill(Number(raw)):raw.trim().split(/[\s,]+/).map(Number);
    if(values.length!==48||!values.every(Number.isFinite))throw new Error(id+' needs 48 finite values.');
    seen.add(id);return {id,values};
  });
}
async function loadCard(card) {
  const pending=++card.pending; invalidateDay(); card.ready=false;
  const date=q(card.el,'.profile-date').value;
  status(q(card.el,'.path-status'),'Loading '+date+'…');
  try {
    const source=await api('/api/day/'+encodeURIComponent(date)+'/inputs'); if(pending!==card.pending) return;
    card.source=source; card.paths=validatedPaths(source.paths);
    q(card.el,'.profile-grid').value=source.grid;q(card.el,'.target-date').value=source.date;
    const qni=q(card.el,'.profile-qni');
    qni.value=Array.from(qni.options).some(o=>o.value===source.qni_state)?source.qni_state:'any';
    const outages=q(card.el,'.profile-outage');outages.replaceChildren();option(outages,'any','Any covered outage state');
    [...new Set([...(source.outages||[]),...(state.catalog.outages||[])])].forEach(v=>option(outages,v,(source.outages||[]).includes(v)?v+' · observed on input day':v));
    q(card.el,'.whole-day-units')?.remove();drawInputs(card);unitControlUI(card);card.ready=true;
    const message=['unknown','mixed'].includes(qni.value)?' Select Any QNI configuration to compare across states.':'';
    status(q(card.el,'.path-status'),'Loaded '+date+' · '+state.catalog.drivers.length+' regional paths.'+message);
  } catch(err) {if(pending===card.pending) status(q(card.el,'.path-status'),err.message,true);}
}
function buildCard(i) {
  const el=$('scenario-card').content.firstElementChild.cloneNode(true), card={el,i,ready:false,pending:0};state.cards.push(card);
  q(el,'h3').textContent=i===0?'Scenario A':'Scenario B';
  const dates=q(el,'.profile-date'),grids=q(el,'.profile-grid');
  state.catalog.dates.forEach(v=>option(dates,v,v)); state.catalog.grids.forEach(g=>option(grids,g.id,g.label));
  const qni=q(el,'.profile-qni'),keys=(state.catalog.qni_states||[]).map(s=>typeof s==='string'?s:s.id);
  for(const key of new Set(['any',...keys]))option(qni,key,qniLabel(key));
  qni.onchange=invalidateDay;
  const initial=state.catalog.default_date||(state.catalog.dates.includes('2025-11-25')?'2025-11-25':state.catalog.dates.at(-1));dates.value=initial;
  dates.onchange=()=>loadCard(card);grids.onchange=invalidateDay;q(el,'.target-date').onchange=invalidateDay;q(el,'.profile-outage').onchange=invalidateDay;
  q(el,'.profile-download').onclick=()=>{
    if(!card.ready) return;
    try {const paths=validatedPaths(card.paths), keys=Object.keys(paths);const rows=[['clock',...keys],...state.catalog.clock.map((t,j)=>[t,...keys.map(k=>paths[k][j])])];save('regional-path-'+dates.value+'.csv',rows.map(r=>r.join(',')).join('\r\n'),'text/csv');}
    catch(err){status(q(el,'.path-status'),err.message,true);}
  };
  q(el,'.file-controls').append(document.createTextNode(' · '),button('Download complete scenario',()=>{
    try{save('operating-day-'+dates.value+'.json',cardRequest(card));}catch(err){status(q(el,'.path-status'),err.message,true);}
  }));
  q(el,'.path-upload').onchange=async e=>{
    if(!e.target.files.length) return;
    try{if(!card.ready) throw new Error('Select and load a historical date first.');
      const file=e.target.files[0], input=await file.text();let document;
      if(file.name.toLowerCase().endsWith('.csv')) document={paths:readCSV(input)};
      else {document=JSON.parse(input);if(!document.paths)document={paths:document};}
      if(document.date && !/^\d{4}-\d{2}-\d{2}$/.test(document.date))throw new Error('The modelled delivery date must use YYYY-MM-DD.');
      if(document.grid&&!Array.from(grids.options).some(o=>o.value===document.grid))throw new Error('Unknown grid configuration in upload.');
      if(document.qni_state!==undefined&&!Array.from(qni.options).some(o=>o.value===document.qni_state))throw new Error('Unknown QNI operating or test configuration in upload.');
      const outage=q(el,'.profile-outage');
      if(document.outage&&!Array.from(outage.options).some(o=>o.value===document.outage))throw new Error('Select an outage family available for this day.');
      const units=document.unit_controls||[];
      if(!Array.isArray(units)||units.some(c=>!(state.catalog.unit_controls||[]).some(u=>u.id===c.id)||!Array.isArray(c.values)||c.values.length!==48||!c.values.every(Number.isFinite)))throw new Error('Uploaded generator controls must be listed controls with 48 finite values.');
      const paths=validatedPaths(document.paths);invalidateDay();card.paths=paths;if(document.date)q(el,'.target-date').value=document.date;if(document.grid)grids.value=document.grid;if(document.outage)outage.value=document.outage;
      if(document.qni_state!==undefined)qni.value=document.qni_state;else if(document.grid)qni.value='any';
      q(card.el,'.whole-day-units')?.remove();drawInputs(card);unitControlUI(card,units);status(q(el,'.path-status'),'Loaded '+file.name+' · 48 half-hours.');
    }catch(err){status(q(el,'.path-status'),err.message,true);}finally{e.target.value='';}
  };
  $('scenario-pair').append(el);return loadCard(card);
}
function cardRequest(card) {
  if(!card.ready) throw new Error('Both historical input profiles must be loaded.');
  return {date:q(card.el,'.target-date').value,grid:q(card.el,'.profile-grid').value,qni_state:q(card.el,'.profile-qni').value,outage:q(card.el,'.profile-outage').value,paths:validatedPaths(card.paths),unit_controls:unitControls(card),link:$('flow-link').value};
}
function plot(title, unit, clock, lines, note='') {
  const figure=node('figure',null,'figure'); figure.append(node('figcaption',title+' · '+unit));
  const canvas=node('canvas'), legend=node('div',null,'legend');
  figure.append(canvas,legend);
  const present=lines.filter(s=>Array.isArray(s.values)&&s.values.some(v=>typeof v==='number'&&Number.isFinite(v)));
  present.forEach(s=>{const key=node('span'),swatch=node('b');swatch.style.background=s.colour;key.append(swatch,document.createTextNode(s.label));legend.append(key);});
  canvas.setAttribute('role','img');canvas.setAttribute('aria-label',title+' in '+unit+'. A data table follows.');
  function paint(){
    const rect=canvas.getBoundingClientRect(); if(!rect.width||!rect.height)return;
    const ratio=Math.min(window.devicePixelRatio||1,2),w=rect.width,h=rect.height;
    canvas.width=Math.round(w*ratio);canvas.height=Math.round(h*ratio);
    const ctx=canvas.getContext('2d');ctx.scale(ratio,ratio);ctx.font='11px system-ui';ctx.fillStyle='#485f61';
    if(!present.length){ctx.fillText('No supported values for this selection.',10,h/2);return;}
    const values=present.flatMap(s=>s.values).filter(v=>typeof v==='number'&&Number.isFinite(v));
    let lo=Math.min(...values),hi=Math.max(...values); if(lo===hi){hi+=1;lo-=1;}
    const pad=Math.max(...[lo,hi].map(v=>ctx.measureText(fmt(v,1)).width))+12;
    const right=w-18,top=12,bottom=h-25,x=i=>pad+i*(right-pad)/Math.max(clock.length-1,1),y=v=>bottom-(v-lo)*(bottom-top)/(hi-lo);
    for(let i=0;i<5;i++){const v=lo+(hi-lo)*i/4,yy=y(v);ctx.strokeStyle='#e3e9e6';ctx.beginPath();ctx.moveTo(pad,yy);ctx.lineTo(right,yy);ctx.stroke();ctx.textAlign='right';ctx.fillText(fmt(v,1),pad-5,yy+4);}
    if(lo<=0&&hi>=0){ctx.strokeStyle='#9dabaa';ctx.beginPath();ctx.moveTo(pad,y(0));ctx.lineTo(right,y(0));ctx.stroke();}
    const ticks=Array.from(new Set([0,Math.floor(clock.length/4)-1,Math.floor(clock.length/2)-1,Math.floor(3*clock.length/4)-1,clock.length-1])).filter(i=>i>=0);
    ticks.forEach((i,j)=>{ctx.textAlign=j===0?'left':j===ticks.length-1?'right':'center';ctx.fillText(clock[i],x(i),bottom+17);});
    for(const s of present){ctx.beginPath();ctx.strokeStyle=s.colour;ctx.lineWidth=2;let active=false;
      s.values.forEach((v,i)=>{if(!Number.isFinite(v)){active=false;return;}if(active)ctx.lineTo(x(i),y(v));else ctx.moveTo(x(i),y(v));active=true;});ctx.stroke();} ctx.lineWidth=1;
  }
  new ResizeObserver((_,observer)=>{if(!figure.isConnected)observer.disconnect();else paint();}).observe(canvas);
  figure.append(details('Half-hour values',table(['Ending',...present.map(s=>s.label)],clock.map((t,i)=>[t,...present.map(s=>fmt(s.values[i],2))]))));
  if(note)figure.append(node('p',note));return figure;
}
function describeList(value) {
  if(!Array.isArray(value)||!value.length) return node('p','No supported entries for this selection.','notes');
  if(typeof value[0]==='object') {
    const keys=Object.keys(value[0]);return table(keys.map(k=>k.replaceAll('_',' ')),value.map(o=>keys.map(k=>typeof o[k]==='object'&&o[k]!==null?JSON.stringify(o[k]):o[k])));
  }
  const list=node('ul',null,'notes');value.forEach(s=>list.append(node('li',s)));return list;
}
function evidence(panel, item, label) {
  const resp=item.output, p=item.request, div=node('article',null,'support-card');
  div.append(node('h3',label+' · '+p.date));
  const meta=[resp.status,resp.message,'QNI configuration: '+qniLabel(p.qni_state),Number.isFinite(resp.eligible_days)?fmt(resp.eligible_days,0)+' eligible days':'',Number.isFinite(resp.matched_days)?fmt(resp.matched_days,0)+' matched days':''].filter(Boolean);
  div.append(node('p',meta.join(' · '),'notes'));
  if(Array.isArray(resp.nearest)&&resp.nearest.length) div.append(details('Closest observed days',table(['Historical day','Distance'],resp.nearest.map(v=>[v.date,fmt(v.distance,3)]))));
  if(Array.isArray(resp.differences)&&resp.differences.length)div.append(details('Differences from selected conditions',describeList(resp.differences)));
  if(Array.isArray(resp.mode_drivers)&&resp.mode_drivers.length)div.append(node('h4','Measured differences between alternative network paths'),describeList(resp.mode_drivers));
  if(typeof resp.episodes==='number')div.append(node('p',fmt(resp.episodes,0)+' distinct linked outage episodes among matched days.','notes'));
  else if(resp.episodes)div.append(Array.isArray(resp.episodes)?details('Episode and outage evidence',describeList(resp.episodes)):raw('Episode and outage evidence',resp.episodes));
  const paths=resp.paths||[];
  if(paths.length){
    const choices=node('div',null,'card'),pick=node('select'),lab=node('label',label+' · representative trajectory');lab.append(pick);
    paths.forEach((path,i)=>option(pick,String(i),(path.label||'Path '+(i+1))+' · '+path.date+(Number.isFinite(path.frequency)?' · '+fmt(path.frequency*100)+'%':'')));
    pick.value=String(item.selected||0);
    pick.onchange=()=>{item.selected=Number(pick.value);renderDays();};
    const fetchButton=button('Download observed five-minute intervals',async()=>{
      const path=paths[item.selected||0];fetchButton.disabled=true;
      try{const rows=await api('/api/day/'+encodeURIComponent(path.date)+'/intervals?link='+encodeURIComponent(p.link));save(path.date+'-'+p.link+'-intervals.json',rows);}
      catch(error){status($('day-status'),error.message,true);}finally{fetchButton.disabled=false;}
    });
    choices.append(lab,node('p',resp.message||resp.status||'','notes'));$('day-alternatives').append(choices);div.append(fetchButton);
    const path=paths[item.selected||0];
    if(path.qni_state)div.append(node('p','Observed QNI configuration on the representative day · '+qniLabel(path.qni_state),'notes'));
    const native = node('div'), period=node('select'), times=node('label','Half-hour ending in fixed NEM time'), nativeOutput=node('div');
    state.catalog.clock.forEach((t,i)=>option(period,String(i),t));times.append(period);period.value='35';
    const displayRows=async()=>{
      try{
        const key=p.link+' '+path.date;
        if(item.nativeKey!==key){item.nativeRows=await api('/api/day/'+encodeURIComponent(path.date)+'/intervals?link='+encodeURIComponent(p.link));item.nativeKey=key;}
        const start=Number(period.value)*30;
        const rows=item.nativeRows.filter(r=>{const dt=String(r.time||''), stamp=dt.slice(11,16).split(':').map(Number);let mins=stamp[0]*60+stamp[1];if(mins===0&&dt.slice(0,10)!==path.date)mins=1440;return mins>start&&mins<=start+30;});
        nativeOutput.replaceChildren(table(['Five-minute ending','Flow (MW)','Spread ($/MWh)','Forward headroom (MW)','Reverse headroom (MW)','Export / import setter'],
          rows.map(r=>[String(r.time||'').slice(11,16),fmt(r.flow),fmt(r.spread,2),fmt(r.headroom_forward),fmt(r.headroom_reverse),[r.export_setter||'—',r.import_setter||'—'].join(' / ')])));
        if(rows.length!==6)nativeOutput.append(node('p',rows.length+' of six native intervals are available.','notice warn'));
      }catch(err){nativeOutput.replaceChildren(node('p',err.message,'status error'));}
    };
    period.onchange=displayRows;native.append(times,nativeOutput);
    const drill=details('Inspect native five-minute evidence',native);drill.ontoggle=()=>{if(drill.open)displayRows();};div.append(drill);
    if(Array.isArray(path.setters)) div.append(details('Reported limit setters by half-hour',table(['Ending','Reported setter'],state.catalog.clock.map((t,i)=>[t,typeof path.setters[i]==='object'&&path.setters[i]!==null?JSON.stringify(path.setters[i]):path.setters[i]]))));
    if(path.constraint_sets?.length||path.asset_ids?.length||path.episode_ids?.length)div.append(raw('Invoked sets, assets and linked episodes',{constraint_sets:path.constraint_sets,asset_ids:path.asset_ids,episode_ids:path.episode_ids}));
    if(resp.status==='supported'&&path.member_dates?.length){
      div.append(button('Weight this shape in a quarter',()=>{
        const group={name:label+' · '+p.link+' · '+path.date,member_dates:path.member_dates,frequency:path.frequency,target:''};
        const key=group.member_dates.slice().sort().join('|');
        if(!state.groups.some(g=>g.member_dates.slice().sort().join('|')===key))state.groups.push(group);
        showGroup();$('tab-quarter').click();$('quarter-shape').open=true;$('quarter-shape').scrollIntoView({block:'center'});
      }));
    }
  }
  panel.append(div);
}
function renderDays(){
  const [a,b]=state.days,link=a.request.link, select=item=>item.output.paths?.[item.selected||0]||{};
  const aPath=select(a),bPath=select(b),clock=state.catalog.clock, route=orientation(link);
  $('day-results').hidden=false;$('day-meta').textContent=link+' · '+route+' · each line follows one matched day in the retained history. Retrospective matches can fall after the modelled delivery date.';
  const complete=(values,aggregate)=>Array.isArray(values)&&values.length===48&&values.every(Number.isFinite)?aggregate(values):null;
  const sum=xs=>xs.reduce((s,v)=>s+v,0), mean=xs=>sum(xs)/48;
  const rows=[
    ['Mean signed flow (MW)',p=>complete(p.flows?.[link],mean)],
    ['Mean destination-minus-source spread ($/MWh)',p=>complete(p.spread,mean)],
    ['Tightest forward headroom (MW)',p=>complete(p.headroom_forward,xs=>Math.min(...xs))],
    ['Either endpoint above $300/MWh (hours)',p=>complete(p.scarcity,xs=>sum(xs)*.5)],
    ['Forward settled gross payout ($/unit/day)',p=>complete(p.payout_forward,sum)],
    ['Reverse settled gross payout ($/unit/day)',p=>complete(p.payout_reverse,sum)],
    ['Forward calculated gross payout ($/unit/day)',p=>complete(p.calculated_payout_forward,sum)],
    ['Reverse calculated gross payout ($/unit/day)',p=>complete(p.calculated_payout_reverse,sum)]]
    .map(([label,extract])=>[label,extract(aPath),extract(bPath)]).filter(([,x,y])=>x!==null||y!==null)
    .map(([label,x,y])=>[label,fmt(x,2),fmt(y,2),fmt(x!==null&&y!==null?y-x:null,2)]);
  const summary=$('day-comparison');summary.replaceChildren();if(rows.length)summary.append(table(['Whole-day measure','Scenario A','Scenario B','B minus A'],rows));
  const charts=$('day-charts');charts.replaceChildren();
  const lines=get=>[aPath,bPath].map((p,i)=>({label:'Scenario '+(i===0?'A':'B')+(p.date?' · '+p.date:''),values:get(p),colour:colours[i]}));
  const specs=[
    ['Cleared flow · '+route,'MW',p=>p.flows?.[link],'Positive values follow the displayed link direction.'],
    ['Destination less source price','$/MWh',p=>p.spread,'A negative spread places the higher price at the source.'],
    ['Tightest forward headroom','MW',p=>p.headroom_forward,'Minimum distance from cleared flow to the reported limit across six five-minute intervals.'],
    ['Tightest reverse headroom','MW',p=>p.headroom_reverse,'Minimum reverse-direction headroom across the six intervals.'],
    ['Marginal loss component','$/MWh',p=>p.loss,''],
    ['Forward settled residue','AUD/unit per half-hour',p=>p.payout_forward,'Gross directional pool entitlements where settled dollars and unit shares are observed.'],
    ['Reverse settled residue','AUD/unit per half-hour',p=>p.payout_reverse,''],
    ['Forward calculated residue','AUD/unit per half-hour',p=>p.calculated_payout_forward,'Commissioning estimate from metered transfers, prices, loss shares and dated settlement rules.'],
    ['Reverse calculated residue','AUD/unit per half-hour',p=>p.calculated_payout_reverse,'Calculated values have separate provenance from the settled series.'],
    ['Scarcity exposure','% of five-minute intervals',p=>p.scarcity?.map(v=>Number.isFinite(v)?100*v:null),'Intervals when either endpoint price exceeded $300/MWh.']
  ];
  const endpoints=state.catalog.links[link]; if(Array.isArray(endpoints))endpoints.forEach(r=>specs.push([r+' regional price','$/MWh',p=>p.prices?.[r],'']));
  specs.forEach(([title,u,get,note])=>{const series=lines(get);if(series.some(s=>Array.isArray(s.values)&&s.values.some(Number.isFinite))) charts.append(plot(title,u,clock,series,note));});
  const extra=node('div'),region=node('select'),otherLink=node('select'),selectors=node('div',null,'filters');
  state.catalog.regions.forEach(r=>option(region,r,r));Object.keys(state.catalog.links).forEach(l=>option(otherLink,l,l+' · '+orientation(l)));
  const label1=node('label','Region'),label2=node('label','Simultaneous interconnector');label1.append(region);label2.append(otherLink);selectors.append(label1,label2);
  const network=node('div',null,'chart-grid');
  function redrawNetwork(){network.replaceChildren(plot(region.value+' regional price','$/MWh',clock,lines(p=>p.prices?.[region.value])),plot(otherLink.value+' signed flow','MW',clock,lines(p=>p.flows?.[otherLink.value])));}
  region.onchange=otherLink.onchange=redrawNetwork;extra.append(selectors,network);
  const support=$('day-support');support.replaceChildren();$('day-alternatives').replaceChildren();evidence(support,a,'Scenario A');evidence(support,b,'Scenario B');
  const broader=details('Inspect simultaneous prices and flows in other regions',extra);broader.ontoggle=()=>{if(broader.open)redrawNetwork();};support.prepend(broader);
}
async function compareDays(){
  indicateBusy('run-day',true);const generation=state.generation;
  try {
    const requests=state.cards.map(cardRequest);status($('day-status'),'Matching the two operating days…');
    const outputs=await Promise.all(requests.map(p=>api('/api/day',p)));if(generation!==state.generation)return;
    state.days=requests.map((request,i)=>({request,output:outputs[i],selected:0}));renderDays();
    const same=JSON.stringify(requests[0])===JSON.stringify(requests[1]);
    status($('day-status'),same?'Both scenarios use identical conditions. Edit one path or configuration to measure a change.':'Compared '+requests[0].link+' across both scenarios.');$('day-results').scrollIntoView({block:'start'});
  } catch(err){if(generation===state.generation)status($('day-status'),err.message,true);}
  finally{indicateBusy('run-day',false);}
}
function replayCase(){return (state.catalog.replay?.cases||[]).find(c=>c.case_id===$('replay-case').value);}
function customRow(container, units) {
  const row=node('div',null,'filters control-row'), pick=node('select'),mode=node('select'),amount=node('input'),energy=node('input');
  units.forEach(u=>option(pick,u.duid,u.duid+' · '+u.region));option(mode,'availability','Available capacity');option(mode,'fixed_output','Fixed dispatch output');
  amount.type=energy.type='number';amount.step=energy.step='any';energy.min='0';
  const labelled=(text,input)=>{const label=node('label',text);label.append(input);return label;};
  const m=labelled('Quantity (MW)',amount),en=labelled('Storage energy (MWh)',energy),hint=node('p',null,'notes');
  function bounds(){
    const unit=units.find(u=>u.duid===pick.value);
    amount.value=mode.value==='fixed_output'?unit.observed_mw??'':unit.availability_mw??'';
    energy.value=''; en.hidden=unit.max_storage_mwh==null&&unit.storage_mwh==null; energy.max=unit.max_storage_mwh??'';
    hint.textContent='Observed '+fmt(unit.observed_mw)+' MW · available '+fmt(unit.availability_mw)+' MW · supported range '+fmt(unit.min_mw)+' to '+fmt(unit.max_mw)+' MW.';
  }
  pick.className='control-duid';mode.className='control-mode';amount.className='control-amount';energy.className='control-energy';
  pick.onchange=mode.onchange=bounds;
  row.append(labelled('Dispatch unit',pick),labelled('Control',mode),m,en,button('Remove',()=>row.remove()),hint);container.append(row);bounds();
}
function drawReplayControls(){
  const c=replayCase(),block=$('replay-controls');block.replaceChildren();$('replay-result').hidden=true;status($('replay-status'),'');
  if(!c)return;
  const metrics='Baseline maximum price error '+fmt(c.price_max_error,2)+' $/MWh · flow error '+fmt(c.flow_max_error,2)+' MW.';
  block.append(node('p',metrics,'notes'));
  if(!c.gate_pass){block.append(node('p',c.reason||'This case failed its historical replay gate. Review the observed errors.','notice warn'));return;}
  if($('replay-scenario').value!=='custom'){
    const selected=(c.scenarios||[]).find(s=>s.scenario_id===$('replay-scenario').value);
    if(selected?.controls?.length)block.append(details('Solved intervention controls',describeList(selected.controls)));return;
  }
  const rows=node('div');rows.id='generator-rows';block.append(rows);
  if(c.units?.length){customRow(rows,c.units);block.append(button('Add a dispatch unit',()=>customRow(rows,c.units)));}
  const label=node('label','Conditional PEC transfer allowance (MW)'),amount=node('input');amount.type='number';amount.min='0';amount.step='any';amount.value='0';amount.id='pec-allowance';label.append(amount);block.append(label);
  block.append(node('p','The hypothetical symmetric NSW–SA transfer allowance keeps the historical southern equations fixed. Storage changes must fit the selected case’s unit capabilities.','notes'));
}
function replayChoices(){
  const c=replayCase(),s=$('replay-scenario');s.replaceChildren();
  (c?.scenarios||[]).forEach(v=>option(s,v.scenario_id,v.label||v.scenario_id));
  if (c?.gate_pass && c.units?.length)option(s,'custom','Custom unit controls');
  if(!s.length)option(s,'','Baseline validation');drawReplayControls();
}
async function runReplay(){
  const c=replayCase(),scenario=$('replay-scenario').value;if(!c)return;
  const version=state.replayVersion;
  if(!c.gate_pass){const dest=$('replay-result');dest.replaceChildren(raw('Historical validation evidence',c));dest.hidden=false;return;}
  indicateBusy('run-replay',true);
  try {
    const data={case_id:c.case_id,scenario_id:scenario};
    if(scenario==='custom'){
      data.controls=Array.from($('generator-rows').children).map(row=>{
        const amount=q(row,'.control-amount'),energy=q(row,'.control-energy');if(!amount.value.trim())throw new Error('Enter a quantity for each unit.');
        const record={duid:q(row,'.control-duid').value,mode:q(row,'.control-mode').value,mw:Number(amount.value)};
        if(energy.value.trim())record.storage_mwh=Number(energy.value);return record;
      });
      data.pec_capacity_mw=Number($('pec-allowance').value);
    }
    status($('replay-status'),'Evaluating the selected intervention…');const output=await api('/api/replay',data);if(version!==state.replayVersion)return;state.replay={request:data,output};
    const result=output.scenario||output.result||output, dest=$('replay-result');dest.replaceChildren();dest.hidden=false;
    dest.append(node('h3',result.label||c.interval_end),node('p',[result.status,result.reason||result.message].filter(Boolean).join(' · '),'notes'));
    if(result.outage_evidence?.assumption)dest.append(node('p',result.outage_evidence.assumption,'notice'));
    const entries=(price,delta)=>Object.keys(price||{}).map(key=>[key,fmt(price[key],2),fmt(delta?.[key],2)]);
    const grids=node('div',null,'pair');
    for(const [label,values,change,unit] of [['Regional prices',result.prices,result.delta_prices,'$/MWh'],['Interconnector flows',result.flows,result.delta_flows,'MW']]){
      const box=node('div',null,'card');box.append(node('h4',label),table(['Location','Scenario ('+unit+')','Change ('+unit+')'],entries(values,change)));grids.append(box);}
    dest.append(grids,raw('Solver and control evidence',output),downloadButton('Download replay JSON','dispatch-replay.json',state.replay));status($('replay-status'),'Replay result available.');
  } catch(err){if(version===state.replayVersion)status($('replay-status'),err.message,true);}finally{indicateBusy('run-replay',false);}
}
function applyPreset(){
  const cat=state.catalog.quarter||{}, view=(cat.example_views||{})[$('quarter-preset').value]||{}, tilts=view.tilts||view;
  for(const input of $('quarter-drivers').querySelectorAll('input'))input.value=tilts[input.dataset.key]??0;
  $('quarter-result').hidden=true;
  $('commissioning-options').hidden=$('quarter-preset').value!=='commissioning';
  if(!$('commissioning-options').hidden){
    $('quarter-target').value='2027Q1';$('quarter-asof').value='2026-12-01';
  }
}
function initQuarter() {
  const cat=state.catalog.quarter||{},c=$('quarter-preset');option(c,'','Seasonal baseline');
  Object.keys(cat.example_views||{}).filter(k=>k!=='Seasonal history').forEach(k=>option(c,k,k.replaceAll('_',' ')));
  option(c,'commissioning','Observed PEC commissioning stress');c.onchange=applyPreset;
  for(const [k,label] of Object.entries(cat.drivers||{})){
    const l=node('label',typeof label==='string'?label:label.label||k),input=node('input');
    input.type='number';input.min='-2';input.max='2';input.step='0.1';input.value='0';input.dataset.key=k;
    input.oninput=()=>{$('quarter-result').hidden=true;};l.append(input);$('quarter-drivers').append(l);
  }
  $('quarter-target').value=cat.example_quarter||cat.default_quarter||'2026Q2';
  $('quarter-asof').value=cat.example_as_of||cat.default_as_of||'2026-03-01';
  for(const id of ['quarter-target','quarter-asof','quarter-paths','period-start','period-end','period-multiplier','commissioning-start','commissioning-end'])$(id).oninput=()=>{$('quarter-result').hidden=true;};
  showGroup();
}
function showGroup(){
  const el=$('quarter-group');el.replaceChildren();$('quarter-result').hidden=true;state.quarterVersion++;
  if(!state.groups.length){el.append(node('p','No operating-day shape selected.','notes'));return;}
  state.groups.forEach((group,i)=>{
    const box=node('div',null,'card'),l=node('label','Proposed share of quarter days (%)'),input=node('input');
    input.type='number';input.min=0;input.max=100;input.step='any';input.placeholder='e.g. 5';input.id=i===0?'group-frequency':'group-frequency-'+i;input.value=group.target;
    input.oninput=()=>{group.target=input.value;$('quarter-result').hidden=true;};
    l.append(input);box.append(node('p',group.name+' · '+group.member_dates.length+' observed members · '+fmt(100*group.frequency,1)+'% of qualifying nearest days. Enter the share of all delivery days as a separate assumption.'),l,button('Remove shape',()=>{state.groups.splice(i,1);showGroup();}));el.append(box);
  });
}
async function runQuarter(){
  const version=state.quarterVersion;
  indicateBusy('run-quarter',true);
  try{
    const tilts={};for(const input of $('quarter-drivers').querySelectorAll('input')){if(!input.checkValidity()||input.value.trim()==='')throw new Error('Driver weights must be between −2 and +2.');const value=Number(input.value);if(value!==0)tilts[input.dataset.key]=value;}
    const preset=(state.catalog.quarter.example_views||{})[$('quarter-preset').value]||{};
    const view={tilts,period_weights:[...(preset.period_weights||[])]};
    const start=$('period-start').value,end=$('period-end').value;
    if(start||end){if(!start||!end||end<start||!$('period-multiplier').value.trim())throw new Error('Set a complete source-date range and frequency multiplier.');
      view.period_weights.push({start,end,multiplier:Number($('period-multiplier').value)});}
    if(state.groups.length){const seen=new Set();
      view.day_groups=state.groups.map(group=>{
        if(!group.target.trim()||!Number.isFinite(Number(group.target))||Number(group.target)<0||Number(group.target)>100)throw new Error('Enter a target day share from 0 to 100% for each shape.');
        if(group.member_dates.some(d=>seen.has(d)))throw new Error('Selected shapes share historical dates. Remove an overlapping shape.');
        group.member_dates.forEach(d=>seen.add(d));return {name:group.name,member_dates:group.member_dates,target_frequency:Number(group.target)/100};
      });}
    const commissioning=$('quarter-preset').value==='commissioning';
    if(commissioning&&(state.groups.length||start||end||Object.keys(tilts).length))throw new Error('Remove driver, period and day-shape weights before running a commissioning stress.');
    const request={quarter:$('quarter-target').value.trim().toUpperCase().replace('-',''),as_of:$('quarter-asof').value,paths:Number($('quarter-paths').value),view:commissioning?{commissioning:{start:$('commissioning-start').value,end:$('commissioning-end').value}}:view};
    if(!/^\d{4}Q[1-4]$/.test(request.quarter)||!request.as_of||!Number.isInteger(request.paths)||request.paths<1)throw new Error('Enter a quarter such as 2026Q2, an as-of date and a positive whole path count.');
    status($('quarter-status'),'Sampling coherent historical blocks and settling directions…');const result=await api('/api/quarter',request);if(version!==state.quarterVersion)return;state.quarter={request,result};
    const dest=$('quarter-result');dest.hidden=false;dest.replaceChildren(node('h3',result.quarter+' · directional SRA value'));
    dest.append(node('p',[result.paths+' sampled paths',result.block_days+'-day blocks',result.eligible_days+' eligible historical days'].join(' · '),'notes'));
    if(commissioning)dest.append(node('p','Commissioning stress holds observed testing dispatch and price behaviour as a scenario for the selected quarter. Use the native settlement treatment and uncertainty notes in the evidence.','notice warn'));
    const rows=result.directions||[];dest.append(table(['Direction','Mean $/unit','P10','P50','P90','Mean pool AUD','Evidence'],rows.map(d=>[d.direction,fmt(d.expected_aud_per_unit),fmt(d.p10),fmt(d.p50),fmt(d.p90),fmt(d.expected_pool_aud,0),[d.status,d.reason].filter(Boolean).join(' · ')])));
    const covered=rows.filter(d=>Number.isFinite(d.p10)&&Number.isFinite(d.p90)&&Number.isFinite(d.p50));
    if(covered.length){
      const high=Math.max(1,...covered.map(d=>d.p90)),chart=node('figure',null,'figure'),list=node('div',null,'intervals');
      chart.append(node('figcaption','P10–P90 gross payout by directional unit'),list);
      covered.forEach(d=>{const row=node('div',null,'range-row'),track=node('div',null,'range-track'),bar=node('div',null,'range-bar'),marker=node('span',null,'range-marker');
        bar.style.left=100*d.p10/high+'%';bar.style.width=100*(d.p90-d.p10)/high+'%';marker.style.left=100*d.p50/high+'%';track.append(bar,marker);
        row.append(node('strong',d.direction),track,node('span',fmt(d.p50,0)));list.append(row);});
      chart.append(node('p','Common scale from zero to AUD '+fmt(high,0)+' per unit. The marker and printed value show the median.'));dest.append(chart);
    }
    const counter=rows.filter(d=>d.fixed_dispatch_counterfactual?.expected_aud_per_unit!=null);
    if(counter.length)dest.append(details('Fixed-dispatch loop sensitivities',table(['Direction','Hypothetical mean ($/unit)','Assumption'],counter.map(d=>[d.direction,fmt(d.fixed_dispatch_counterfactual.expected_aud_per_unit),d.fixed_dispatch_counterfactual.assumption]))));
    if(result.day_group_frequencies?.length)dest.append(details('Modelled frequency of selected operating days',describeList(result.day_group_frequencies)));
    if(result.fixed_dispatch_counterfactual)dest.append(raw('Fixed-dispatch settlement counterfactual',result.fixed_dispatch_counterfactual));
    dest.append(raw('Complete scenario and eligibility evidence',result),downloadButton('Download quarterly scenario','quarterly-sra-'+result.quarter+'.json',state.quarter));status($('quarter-status'),'Quarter settled for the supported directions.');
  }catch(err){if(version===state.quarterVersion)status($('quarter-status'),err.message,true);}finally{indicateBusy('run-quarter',false);}
}
function unavailable(message){
  const box=$('connection');box.hidden=false;box.replaceChildren(node('strong','Open the local research server'),node('p',message),node('code','python -m nemic.congestion serve'));
  const para=node('p'),link=node('a','Open the explorer on localhost');link.href='http://127.0.0.1:8064/';para.append(link);box.append(para);
  document.querySelectorAll('.requires-api').forEach(b=>b.disabled=true);
}
async function init() {
  document.querySelectorAll('.tab').forEach(btn=>btn.onclick=()=>{document.querySelectorAll('.tab').forEach(b=>{const on=b===btn;b.classList.toggle('active',on);b.setAttribute('aria-pressed',String(on));$('view-'+b.dataset.view).hidden=!on;});});
  $('help-path').onclick=()=>{$('input-format').open=!$('input-format').open;};
  for (const name of ['replay','quarter']) $('view-'+name).addEventListener('input',()=>{
    state[name+'Version']++;$(name+'-result').hidden=true;status($(name+'-status'),'');
  });
  if(location.protocol==='file:'){unavailable('The standalone report opens from disk. To edit scenarios and calculate fresh results, run this command from the repository root.');return;}
  try{
    state.catalog=await api('/api/catalog');const cat=state.catalog;
    Object.keys(cat.links).forEach(k=>option($('flow-link'),k,k+' · '+orientation(k)));if('VNI' in cat.links)$('flow-link').value='VNI';$('flow-link').onchange=invalidateDay;
    const cases=cat.replay?.cases||[];cases.forEach(c=>option($('replay-case'),c.case_id,c.interval_end+' · '+c.case_id));
    const first=cases.find(c=>c.gate_pass);if(first)$('replay-case').value=first.case_id;
    $('replay-case').onchange=replayChoices;$('replay-scenario').onchange=drawReplayControls;replayChoices();initQuarter();
    if(!cases.length){status($('replay-status'),'Replay evidence is unavailable for this build.');$('run-replay').disabled=true;}
    $('run-day').onclick=compareDays;$('run-replay').onclick=runReplay;$('run-quarter').onclick=runQuarter;
    $('day-download').onclick=()=>{if(state.days)save('congestion-scenario-comparison.json',state.days);};
    await Promise.all([buildCard(0),buildCard(1)]);
  }catch(err){unavailable('The local data service could not be opened. '+err.message);}
}
init();
