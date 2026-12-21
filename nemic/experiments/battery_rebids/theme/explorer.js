(() => {
  "use strict";
  const get=k=>document.getElementById(k);
  const q=JSON.parse(get("study-data").textContent);
  const title={S1:"Early supply",S2:"Late release",S3:"Higher offers",S4:"FCAS-active",S5:"Mixed offers",S0:"Limited evidence"};
  const full=q.records, nameBy=Object.fromEntries(full.map(v=>[v.duid,v]));
  const dateText={latest:"22 September to 20 December",discovery:"3 July to 30 September",retest:"1 October to 20 December"};
  let selected="MRNBESS1", key="strategy", desc=false, shown=[], dataKey="latest";
  const value=(n,d=0)=>n==null?"n.a.":Number(n).toLocaleString("en-AU",{maximumFractionDigits:d,minimumFractionDigits:d});
  const pct=(n,d=0)=>n==null?"n.a.":value(100*n,d)+"%";
  const txt=(el,val)=>el.textContent=val;
  const money=n=>n==null?"n.a.":(n<0?"−":"")+"$"+value(Math.abs(n),2);
  const create=(tag,cls,content)=>{
    const x=document.createElement(tag);
    if(cls)x.className=cls;
    if(content!=null)x.textContent=content;
    return x;
  };
  const columns=[
    ["duid","DUID"],["region","Region"],["strategy","Group"],["family","Timing"],["mw","MW"],
    ["t30_cheap","T−30"],["peak_cheap","Applied"],["t30_release","Release"],["normal_days","Days"],
    ["confidence","Stability"],["sep_strategy","Sep group"]
  ];
  const sortKeys=new Map([["S1",0],["S2",1],["S3",2],["S4",3],["S5",4],["S0",5]]);
  for (const [id,choices] of [["group",Object.keys(title)],["region",[...new Set(full.map(d=>d.region))].sort()],
     ["family",[...new Set(full.map(d=>d.family))].sort()],["confidence",["stable","moderate","sensitive","unrated"]]]) {
    for(const k of choices)get("filter-"+id).add(new Option(id==="group"?k+" · "+title[k]:k,k));
  }
  const filters=["group","region","family","confidence"];
  const row=get("explorer-head");
  columns.forEach(([field,caption])=>{
    const cell=create("th");
    cell.scope="col";
    const sort=create("button","col-sort",caption);
    sort.type="button";
    sort.addEventListener("click",()=>{
      desc=key===field?!desc:false;key=field;refresh(false);
    });
    cell.append(sort);row.append(cell);
  });
  function order(a,b){
    let x=a[key],y=b[key];
    if(key==="strategy"){x=sortKeys.get(x);y=sortKeys.get(y);}
    if(x==null||y==null)return x==null?(y==null?a.duid.localeCompare(b.duid):1):-1;
    return ((x<y?-1:x>y?1:0)*(desc?-1:1))||a.duid.localeCompare(b.duid);
  }
  function refresh(replace){
    const search=get("filter-key").value.trim().toUpperCase();
    shown=full.filter(u=>{
      const ok=filters.every(k=>!get("filter-"+k).value||u[k==="group"?"strategy":k]===get("filter-"+k).value);
      return ok&&[u.duid,u.name,u.participant,u.station,u.connection].join(" ").toUpperCase().includes(search);
    }).sort(order);
    if(replace&&!shown.some(u=>u.duid===selected))selected=shown.length?shown[0].duid:null;
    txt(get("view-count"),shown.length+" of "+full.length+" units · "+value(shown.reduce((s,u)=>s+u.mw,0))+" MW");
    get("filter-export").disabled=!shown.length;
    Array.from(row.children).forEach((th,i)=>{
      let is=key===columns[i][0];
      th.setAttribute("aria-sort",is?(desc?"descending":"ascending"):"none");
      th.firstChild.textContent=columns[i][1]+(is?(desc?" ↓":" ↑"):"");
    });
    const body=get("explorer-body");
    body.replaceChildren();
    for(const u of shown){
      const tr=create("tr");tr.dataset.uid=u.duid;
      tr.classList.toggle("picked",selected===u.duid);
      tr.addEventListener("click",()=>select(u.duid));
      for(const [field] of columns){
        const cell=create("td");
        let v=u[field];
        if(field==="duid"){
          const b=create("button","identifier",v);
          b.type="button";b.setAttribute("aria-label","Inspect "+v+" "+u.name);
          b.setAttribute("aria-pressed",String(u.duid===selected));cell.append(b);
        } else if(field==="strategy")cell.append(create("span","badge "+v,v));
        else if(["t30_cheap","peak_cheap","t30_release"].includes(field))txt(cell,pct(v,1));
        else txt(cell,v==null?"n.a.":String(v));
        tr.append(cell);
      }
      body.append(tr);
    }
    get("empty-list").hidden=shown.length>0;
    get("explorer-grid").hidden=shown.length===0;
    get("unit-detail").hidden=!selected;
    if(selected)detail();
  }
  function select(id){
    selected=id;
    for(const el of get("explorer-body").children){
      const yes=el.dataset.uid===id;el.classList.toggle("picked",yes);
      el.querySelector("button").setAttribute("aria-pressed",String(yes));
    }
    detail();
    if(get("unit-detail").getBoundingClientRect().top>window.innerHeight*.79)
      get("unit-detail").scrollIntoView({block:"start",behavior:"instant"});
  }
  function detail(){
    const u=nameBy[selected];
    if(!u)return;
    const z=get("unit-facts");z.replaceChildren();
    txt(get("unit-title"),u.duid+" · "+u.name);
    txt(get("unit-basis"),u.region+"  ·  "+value(u.mw)+" MW / "+value(u.mwh,1)+" MWh  ·  "+value(u.hours,2)+" h  ·  "+u.participant+"  ·  "+u.family);
    txt(get("unit-group"),u.strategy+"  "+u.strategy_name);
    get("unit-group").className="badge "+u.strategy;
    txt(get("unit-advice"),u.strategy==="S0"?"The evidence gate failed ("+u.reason+"). "+u.watch:u.watch);
    txt(get("unit-late"),u.path_through==null?"":"On "+value(u.path_through)+" deliveries with an unchanged maximum and price ladder, the offer share moved from "+
      pct(u.path_prior_share,1)+" to "+pct(u.path_final_share,1)+". A large release occurred in "+pct(u.path_clean_rate,1)+
      " of them."+(u.path_lead_p50==null?"":" Median sustained lead was "+value(u.path_lead_p50,1)+" seconds.")+
      " At 18:00, median net movement was "+value(u.at18_net_p50,1)+" MW in the last 21 days.");
    txt(get("unit-trials"),u.test_offer_mae==null?"":"November to 20 December  ·  Offer error "+value(100*u.test_offer_mae,1)+
      " points  ·  Net change error "+value(100*u.test_net_mae,1)+" points  ·  Release Brier score "+value(u.test_release_brier,3)+
      ". The October to December evening deferral changed estimated value by "+money(u.test_evening_gain)+" per MW-day.");
    txt(get("unit-change"),"30 September "+u.sep_strategy+"  ·  20 December "+u.strategy+"  ·  "+u.transition+"  ·  "+u.confidence+
        (u.last_strategy_break?"  ·  Candidate break in week of "+u.last_strategy_break:""));
    const facts=[["T−30 share",pct(u.t30_cheap,1)],["Applied share",pct(u.peak_cheap,1)],["Late releases",pct(u.t30_release,1)],
       ["Matched slots",value(u.late_eligible)],["Daily cycles",value(u.cycles,2)],["FCAS intensity",pct(u.fcas_intensity,1)],
       ["Clean storage",pct(u.clean_soc,1)],["Rebids / day",value(u.rebids_day,1)]];
    for(const [k,v] of facts){
      const cell=create("div");cell.append(create("dt",null,k),create("dd",null,v));z.append(cell);
    }
    txt(get("unit-holdout"),"October to 20 December  ·  "+value(u.ordinary_unit_days)+" ordinary days  ·  "+money(u.ordinary_cash_rate)+
       " estimated energy value per MW-day  ·  "+value(u.spike_unit_bars)+" screened spike slots on "+value(u.spike_dates)+
       " days  ·  "+pct(u.spike_delivered,1)+" estimated discharge relative to rated exposure.");
    txt(get("unit-measured"),u.fpp_complete>0?"Four-second readings were complete for "+value(u.fpp_complete)+" of "+
      value(u.spike_unit_bars)+" screened spike slots on "+value(u.fpp_support)+" dates. Measured export was "+
      pct(u.fpp_observed_fraction,1)+" of rated exposure against a ramp estimate of "+pct(u.fpp_ramp_fraction,1)+" on the same slots.":
      "No screened spike interval had a complete set of verified four-second readings.");
    const extra=[];
    if(u.spike_dates<8)extra.push("Fewer than eight screened event dates.");
    if(!u.soc_usable)extra.push("Storage conditioning lacks support.");
    if(u.co_located||u.shared_cp)extra.push("Co-located plant or a shared connection point can change dispatch.");
    if(u.sep_strategy==="S0"||u.sep_strategy==="new")extra.push("Excluded from the September group comparison.");
    if(u.strategy==="S0")extra.push("Any available profile is descriptive only.");
    txt(get("unit-caveat"),extra.join(" "));
    trace();
  }
  const chart=get("unit-plot");
  const narrow=window.matchMedia("(max-width: 720px)");
  narrow.addEventListener("change",()=>{if(selected)trace()});
  function trace(){
    const points=q.shapes[dataKey][selected];
    get("no-shape").hidden=!!points;
    chart.hidden=!points;
    if(!points){txt(get("chart-window"),dateText[dataKey]+" 2026");txt(get("no-shape"),"No eligible routine days for this DUID in the selected window.");return;}
    const config=q.layout;
    const clock=Array.from({length:48},(_,i)=>String((4+Math.floor(i/2))%24).padStart(2,"0")+":"+(i%2?"30":"00"));
    const lines=[["Available export","#82929c","dash"],["At T−30","#24659e","solid"],["Applied","#00827b","solid"],
      ["Buy at ≥ $50","#b66524","solid"],["Estimated discharge","#755a9a","dot"]];
    const traces=lines.map(([label,color,dash],i)=>({
      type:"scatter",mode:"lines",x:Array.from({length:48},(_,k)=>k),y:points[i],customdata:clock,name:label,
      line:{color,width:i===2?3:2,dash},connectgaps:false,
      hovertemplate:"%{customdata}  ·  "+label+"  %{y:.1%}<extra></extra>"
    }));
    const layout={...config,title:{text:""},hovermode:"x",paper_bgcolor:"#fff",plot_bgcolor:"#fff",
      uirevision:selected+dataKey,margin:{l:57,r:24,t:63,b:55},height:323,autosize:true,
      legend:{orientation:"h",x:0,y:1.06,yanchor:"bottom",font:{family:"Arial",size:11}},
      xaxis:{tickmode:"array",tickvals:[0,8,16,24,32,40,47],ticktext:["04:00","08:00","12:00","16:00","20:00","00:00","03:30"],
             range:[0,47],gridcolor:"#e7edef",zeroline:false,fixedrange:true,title:{text:"Half-hour starting in fixed NEM time"}},
      yaxis:{tickformat:".0%",rangemode:"tozero",range:[0,Math.max(1.04,...points.flat().filter(n=>n!=null).map(n=>n*1.04))],
             gridcolor:"#dfe8ec",zerolinecolor:"#afc1cc",fixedrange:true},
      shapes:[{type:"rect",xref:"x",x0:24,x1:34,yref:"paper",y0:0,y1:1,fillcolor:"#eaf1f6",opacity:.65,line:{width:0},layer:"below"}]};
    if(narrow.matches){
      const smallNames=["Available","At T−30","Applied","Buy ≥ $50","Discharge"];
      traces.forEach((t,i)=>{t.name=smallNames[i]});
      layout.margin={l:39,r:20,t:89,b:52};
      layout.height=325;
      layout.legend={orientation:"h",x:0,y:1.05,yanchor:"bottom",font:{size:10,family:"Arial"},
        entrywidth:.50,entrywidthmode:"fraction"};
      Object.assign(layout.xaxis,{tickvals:[0,12,24,36,47],ticktext:["04:00","10:00","16:00","22:00","03:30"],
        title:{text:"Half-hour start (NEM time)",font:{size:11}},tickfont:{size:10}});
      layout.yaxis.tickfont={size:10};
    }
    Plotly.react(chart,traces,layout,{displayModeBar:false,responsive:true,scrollZoom:false});
    txt(get("chart-window"),dateText[dataKey]+" 2026  ·  Mean share of rated MW on ordinary days with usable observations.");
  }
  filters.forEach(k=>get("filter-"+k).addEventListener("change",()=>refresh(true)));
  get("filter-key").addEventListener("input",()=>refresh(true));
  get("filter-clear").addEventListener("click",()=>{
    filters.forEach(k=>get("filter-"+k).value="");get("filter-key").value="";
    selected="MRNBESS1";desc=false;key="strategy";dataKey="latest";get("trace-window").value="latest";
    refresh(true);get("explorer-grid").scrollTop=0;get("explorer-grid").scrollLeft=0;
  });
  get("trace-window").addEventListener("change",e=>{dataKey=e.target.value;trace()});
  get("filter-export").addEventListener("click",()=>{
    if(!shown.length)return;
    const keys=Object.keys(full[0]);
    const cell=v=>'"'+String(v==null?"":v).replaceAll('"','""')+'"';
    const rows=[keys.join(","),...shown.map(u=>keys.map(k=>cell(u[k])).join(","))];
    const href=URL.createObjectURL(new Blob(["\uFEFF"+rows.join("\r\n")],{type:"text/csv;charset=utf-8;"}));
    const a=create("a");a.href=href;a.download="Selected_DUIDs.csv";document.body.append(a);a.click();a.remove();
    setTimeout(()=>URL.revokeObjectURL(href),10000);
  });
  for(const btn of document.querySelectorAll("[data-jump]"))btn.addEventListener("click",()=>{
    get("filter-clear").click();get("filter-key").value=btn.dataset.jump;refresh(true);
    get("unit-detail").scrollIntoView({block:"start"});
  });
  for(const f of document.querySelectorAll("figure")){
    const image=f.querySelector("img"),wrap=f.querySelector(".chart-scroll");
    const toggle=create("button","magnify","Enlarge");
    toggle.type="button";
    toggle.setAttribute("aria-expanded","false");
    f.querySelector(".figure-links").append(toggle);
    const change=()=>{
      const large=f.classList.toggle("larger");
      wrap.scrollLeft=0;
      txt(toggle,large?"Fit chart":"Enlarge");
      toggle.setAttribute("aria-expanded",String(large));
    };
    toggle.addEventListener("click",change);
    image.addEventListener("click",()=>{if(toggle.offsetWidth>0)change()});
    f.classList.add("has-zoom");
    wrap.before(create("span","zoom-caption","Swipe across to read the full chart"));
  }
  refresh(true);
  window.reportReady=true;
})();
