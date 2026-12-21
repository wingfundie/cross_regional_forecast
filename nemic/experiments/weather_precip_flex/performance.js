// All values are local. The view selectors never request data.
(() => {
  const D = JSON.parse(document.getElementById('observations').textContent);
  const series = D.walkforward_series;
  for (const table of document.querySelectorAll('table')) {
    const labels = Array.from(table.tHead.rows[0].cells, cell=>cell.textContent);
    for (const row of table.tBodies[0].rows) {
      Array.from(row.cells).forEach((cell, i)=>cell.dataset.column=labels[i]);
    }
  }
  const navy='#194869', gold='#b77816', green='#008672', red='#bb493b', violet='#7157a5', grey='#8198a9';
  const col = (a,k) => a.map(r=>r[k]);
  const line = (name,x,y,color,extra={}) => ({name,x,y,type:'scatter',mode:'lines+markers',
    line:{color,width:2},marker:{color,size:6}, ...extra});
  const bar = (name,x,y,color) => ({name,x,y,type:'bar',marker:{color}});
  const axis = text => ({title:{text,standoff:9,font:{size:12}},automargin:true,gridcolor:'#e6edf1',
    zerolinecolor:'#9bb1bc',fixedrange:true});
  const states = ['NSW','QLD','VIC'], providers=['GFS','ECMWF'], leads=['D3','D1','D2','D5'];
  const book = {};
  function chart(i, choices, produce) {
    const el = document.getElementById('exhibit-'+i);
    const plot = el.querySelector('.plot'), form=el.querySelector('.controls');
    const fields = Object.entries(choices).map(([name,options])=>{
      const label=document.createElement('label'), input=document.createElement('select');
      label.textContent=name;
      options.forEach(v=>input.add(new Option(v,v)));
      label.append(input);
      form.append(label);
      return input;
    });
    async function draw() {
      const [note,traces,x,y,extra={},hide=[]] = produce(...fields.map(s=>s.value));
      fields.forEach((s,k)=>s.parentNode.hidden=hide.includes(k));
      el.querySelector('.note').textContent=note;
      const legend=el.querySelector('.legend');
      legend.replaceChildren();
      for(const t of traces) {
        if (t.type==='heatmap') continue;
        const item=document.createElement('span');
        item.textContent=t.name;
        item.style.setProperty('--ink', t.line?.color || t.marker.color);
        legend.append(item);
      }
      const small=plot.clientWidth<500;
      await Plotly.react(plot,traces,{paper_bgcolor:'#ffffff',plot_bgcolor:'#ffffff',
        showlegend:false,hovermode:'closest',autosize:true,font:{family:'Arial',size:small?10:12,color:'#284759'},
        margin:{t:14,b:44,r:16,l:52},xaxis:axis(x),yaxis:axis(y),...extra},
        {responsive:true,displayModeBar:false,displaylogo:false,scrollZoom:false});
      el.dataset.ready='true';
    }
    form.onchange=()=>{el.dataset.ready='false';draw()};
    book[i]=draw();
  }

  chart(2,{Provider:providers,Lead:leads,State:['All',...states],Airport:['Overlay','Hide']},(p,l,s,m)=>{
    const rows=series.filter(r=>r.model===p&&'D'+r.lead_days===l&&(s==='All'||s===r.state));
    const limits=[Math.floor(Math.min(...col(rows,'tmax_c'))),Math.ceil(Math.max(...col(rows,'tmax_c')))];
    function points(name,filter,color,airport=false) {
      const g=rows.filter(filter);
      return line(name,col(g,'tmax_c'),col(g,airport?'metar_tmax_c':'era5_tmax_c'),color,
        {mode:'markers',marker:{size:airport?8:6,color,symbol:airport?'circle-open':'circle',opacity:airport?.48:.78},
        text:g.map(r=>r.site+' · '+r.valid_date_aest),
        hovertemplate:'%{text}<br>Forecast %{x:.1f} · Check %{y:.1f}°C<extra>%{fullData.name}</extra>'});
    }
    const traces=[line('Parity',limits,limits,navy,{mode:'lines'}),
      line('−3°C',limits,limits.map(v=>v-3),red,{mode:'lines',line:{dash:'dot',color:red}}),
      points('Verified',r=>r.delta_era5_c>-1.5,green),points('Intermediate',r=>r.delta_era5_c<=-1.5&&r.delta_era5_c>-3,grey),
      points('Other bust',r=>r.delta_era5_c<=-3&&!r.rain,gold),points('Rain bust',r=>r.rain,red)];
    if(m==='Overlay') traces.push(points('METAR ○',r=>r.metar_tmax_c!==null,violet,true));
    return [rows.length+' elevated forecasts · March 2025 to December 2026',traces,'Forecast maximum (°C)','ERA5 or airport maximum (°C)'];
  });
  chart(3,{State:states,Provider:providers,Lead:leads,Site:['Inland','Coastal']},(s,p,l,role)=>{
    const site={NSW:['Bankstown','Sydney'],QLD:['Amberley','Brisbane'],VIC:['Laverton','Melbourne']}[s][+(role==='Coastal')];
    const g=series.filter(r=>r.site===site&&r.model===p&&'D'+r.lead_days===l);
    const dates=col(g,'valid_date_aest');
    const tracks=['q25','q10'].map((k,i)=>line(k,dates,col(g,k),i?navy:green,
      {fill:i?'tonexty':'none',fillcolor:'#00867215',marker:{size:4},connectgaps:false}));
    for(const breach of [false,true]){
      const a=g.filter(r=>(r.delta_era5_c<=r.q10)===breach);
      tracks.push(line(breach?'At or below q10':'Above q10',col(a,'valid_date_aest'),col(a,'delta_era5_c'),breach?red:grey,
        {mode:'markers',text:a.map(r=>'Fold '+r.fold),marker:{size:7,symbol:breach?'diamond':'circle'}}));
    }
    const starts=['2025-03-22','2025-09-08','2026-01-08','2026-05-08','2026-09-08'];
    return [site+' · '+g.length+' forecasts · Lines join eligible dates only',tracks,'Delivery date · fold start','Error (°C)',
      {xaxis:{...axis('Delivery date · fold start'),type:'date',range:['2025-03-15','2026-12-25'],tickvals:starts,
        ticktext:['Mar 25','Sep 25','Jan 26','May 26','Sep 26']},
       shapes:starts.map(x=>({type:'line',x0:x,x1:x,yref:'paper',y0:0,y1:1,line:{width:1,color:'#b1bec6',dash:'dot'}}))}];
  });
  chart(4,{December:['15','14'],Site:['Sydney','Bankstown'],Rain:['ERA5','ECMWF','GFS']},(day,site,rain)=>{
    const g=D.dec14_15_hourly.filter(r=>r.site===site&&r.valid_date_aest.endsWith(day)&&r.hour_aest>=8&&r.hour_aest<=20);
    const by=p=>g.filter(r=>r.model===p), a=by('GFS'), x=col(a,'hour_aest');
    function temp(name,group,key,wind,color) {
      return line(name,x,col(group,key),color,{text:group.map(r=>'Wind '+Math.round(r[wind])+'°'),
        hovertemplate:'%{x}:00 · %{y:.1f}°C<br>%{text}<extra>%{fullData.name}</extra>'});
    }
    const t=[temp('ECMWF D3',by('ECMWF'),'temperature_2m','wind_direction_10m',gold),
      temp('GFS D3',a,'temperature_2m','wind_direction_10m',red),
      temp('ERA5',a,'era5_temperature_2m','era5_wind_direction_10m',navy)];
    if(site==='Sydney'){
      t.push(temp('Airport',a,'metar_temp_c','metar_wind_dir',green));
      if(day==='15') t.push(line('GFS conditional',x,col(a,'conditional_c'),violet,{line:{color:violet,dash:'dot'}}));
    }
    t.unshift({...bar(rain+' rain',x,col(rain==='ERA5'?a:by(rain),rain==='ERA5'?'era5_precipitation':'precipitation'),'#78b9dc'),
      yaxis:'y2',opacity:.5});
    return ['December 2026 · Hover on temperature for wind direction',t,'Hour ending or airport clock hour · AEST','Temperature (°C)',
      {yaxis2:{...axis('Rain (mm)'),overlaying:'y',side:'right',showgrid:false,rangemode:'tozero',range:[0,4]},
       xaxis:{...axis('AEST · hour'),dtick:2}}];
  });
  const cases=D.case_cascades;
  const key=r=>new Date(r.valid_date_aest).toLocaleDateString('en-AU',
    {day:'numeric',month:'short',timeZone:'UTC'})+' · '+r.site;
  chart(5,{Event:[...new Set(cases.map(key))]},event=>{
    const rows=cases.filter(r=>key(r)===event);
    const lines=providers.map((p,j)=>{
      const a=rows.filter(r=>r.model===p).sort((x,y)=>y.lead_days-x.lead_days);
      return line(p,['D5','D3','D2','D1','D0'],[...col(a,'tmax_c'),a[0].d0_tmax_c],j?navy:gold);
    });
    const r=rows[0], airport=r.metar_tmax_c!==null;
    lines.push(line('Checks',['ERA5','METAR'],[r.era5_tmax_c,r.metar_tmax_c],green,{mode:'markers',marker:{size:11}}));
    return [r.site+' · '+r.valid_date_aest+(airport?'':' · No paired airport'),lines,'Vintage and comparator','Maximum (°C)'];
  });
  chart(6,{View:['Average precision','Reliability','Conditional skill'],State:states,Quantile:['Median','q10']},(v,s,q)=>{
    if(v==='Average precision'){
      const names=['B1 rain','B2 peers','M1 logit','M2 trees'], x=['All busts','Rain','Timing','D0'];
      return ['Equal weight per provider and lead · Five folds',names.map((name,i)=>bar(name,x,x.map(k=>{
        const a=D.oos_summary.filter(r=>r.target===k&&r.method===name.slice(0,2));
        return a.reduce((sum,r)=>sum+r.pr_auc,0)/a.length;
      }),[grey,gold,green,navy][i])),'Outcome','PR-AUC',{},[1,2]];
    }
    if(v==='Reliability'){
      const a=D.reliability;
      return ['General busts · M1 pooled bins · Mean cell ECE 3.0 pp',
        [line('Parity',[0,1],[0,1],grey,{mode:'lines'}),line('M1',col(a,'forecast'),col(a,'observed'),green,
        {text:a.map(r=>'n = '+r.n)})],'Forecast probability','Observed frequency',{},[1,2]];
    }
    return ['Phase 2 · Matched against training quantiles',['M2','M3'].map((fit,i)=>{
      const a=D.conditional.filter(r=>r.subset==='all'&&r.state===s&&r.estimator===fit&&r.quantile===(q==='Median'?.5:.1)&&r.lead_days>0);
      return bar(fit,a.map(r=>'D'+r.lead_days),a.map(r=>100*r.pinball_skill),i?green:navy);
    }),'Forecast lead','Pinball skill (%)'];
  });
  chart(7,{View:['Cooling','Addition','Permutation'],Response:['M2 rain','M3 convective','M3 frontal'],Air:['Dry · 12°C','Humid · 5°C'],Quantile:['Median','q10']},(v,fit,air,q)=>{
    if(v!=='Cooling'){
      const a=D.drivers.filter(r=>r.test===v).reverse();
      const delta=v==='Addition';
      return [delta?'M1 · Own weather is the starting fit (0.482)':'M2 · Features reported in at least five cells',
        [{type:'bar',name:delta?'Paired change':'Loss on shuffling',orientation:'h',x:a.map(r=>r.change??0),
          y:a.map(r=>r.name+' ('+r.cells+')'),marker:{color:green},text:a.map(r=>r.change===null?'Base':r.change.toFixed(3)),
          textposition:'auto'}],delta?'Change in PR-AUC':'PR-AUC loss','',{},[1,2,3]];
    }
    const g=D.surface.filter(r=>r.fit===fit.slice(0,2)&&r.heat===(air.startsWith('Dry')?'dry':'humid')&&
      r.regime===(fit.endsWith('frontal')?'coupled_shift':'convective'));
    const xs=[-6,-4,-2,0,2,4],ys=[0,1,3,8,20];
    const z=ys.map(y=>xs.map(x=>g.find(r=>r.precip_peak_mm===y&&r.onset_rel_peak_hr===x)[q==='Median'?'q50':'q10']));
    return ['Δ maximum (°C) · Asterisks mark extrapolated arrivals',
      [{type:'heatmap',x:['−6','−4','−2','0','+2*','+4*'],y:ys.map(String),z,showscale:false,xgap:2,ygap:2,
        colorscale:[[0,'#124361'],[.55,'#67b5b1'],[1,'#f3f7f6']],zmin:q==='Median'?-7:-13,zmax:0,
        texttemplate:'%{z:.1f}',textfont:{size:12},hovertemplate:'%{x} h · %{y} mm · %{z:.2f}°C<extra></extra>'}],
      '','',{xaxis:{...axis('Arrival relative to 15:00 (h)'),type:'category'},yaxis:{...axis('Rain (mm)'),type:'category'}}];
  });
  chart(8,{View:['Thermal and solar','Matched peaks','Peak prices','Afternoon revisions','Forward snapshot'],
    Site:['Melbourne','Amberley','Bankstown','Sydney','Brisbane','Laverton']},(v,site)=>{
    if(v==='Forward snapshot'){
      const g=D.live_forward_snapshot.filter(r=>r.site===site),x=col(g,'lead_days_actual').map(j=>21+j);
      return [g[0].state+' · 22 to 28 December 2026 · No outcomes yet',
        [line('GFS',x,col(g,'tmax_c'),gold),line('Model q10',x,col(g,'implied_tmax_q10_c'),navy),
         line('GEFS P10',x,col(g,'ens_tmax_p10'),green)],'December · delivery day','Maximum (°C)',{xaxis:{...axis('December · delivery day'),dtick:1}}];
    }
    const g=D.nem,x=col(g,'region'), price=v==='Peak prices';
    const groups={
      'Thermal and solar':[['Dry PM','thermal_mw'],['Cloud','cloud_mw'],['Storm PM','net_mw'],['Evening','evening_mw']],
      'Matched peaks':[['Rain less verified','matched_diff_mean_peak_mw']],
      'Peak prices':[['Verified','verified_median_peak_rrp'],['Rain bust','bust_median_peak_rrp']],
      'Afternoon revisions':[['Predispatch','pd_mw'],['ST PASA','st_mw']]
    };
    const notes={'Thermal and solar':'32°C to 27°C · Storm afternoon loses 250 W/m²',
      'Matched peaks':'Season-matched mean difference · 95% weekly intervals','Peak prices':'Warm-season median · Half-hour peaks',
      'Afternoon revisions':'2026 rain busts · Mean change between forecasts'};
    const traces=groups[v].map(([name,k],i)=>bar(name,x,col(g,k),[navy,gold,green,violet][i]));
    if(v==='Matched peaks') traces[0].error_y={type:'data',symmetric:false,
      array:g.map(r=>r.matched_diff_mean_peak_mw_hi95-r.matched_diff_mean_peak_mw),
      arrayminus:g.map(r=>r.matched_diff_mean_peak_mw-r.matched_diff_mean_peak_mw_lo95)};
    return [notes[v],traces,'NEM region',price?'Peak RRP (AUD/MWh)':'Change (MW)',{},[1]];
  });
  Promise.all(Object.values(book)).then(()=>document.body.dataset.ready='true');
})();
