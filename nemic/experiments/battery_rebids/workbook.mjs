import fs from "node:fs/promises";
import path from "node:path";
import { Workbook, SpreadsheetFile, FileBlob } from "@oai/artifact-tool";

const [root, output] = process.argv.slice(2);
const data = JSON.parse(await fs.readFile(path.join(root,"research.json"),"utf8"));
const wb = Workbook.create({defaultFont:"Helvetica Neue"});
const main = wb.worksheets.add("Summary");
const ink = "#183247", muted = "#4C6471", teal = "#155E65", soft = "#E5F1F0";
const font=(color=ink,bold=false,size=10)=>({name:"Helvetica Neue",size,bold,color});
const col = n => (n>26 ? col(Math.floor((n-1)/26)) : "") + String.fromCharCode(65+(n-1)%26);
const put=(sh,addr,x)=>sh.getRange(addr).values=[[x]];
const fmt={pct:"0.0%;(0.0%);0.0%",int:"#,##0;(#,##0);0",dec:"#,##0.0;(#,##0.0);0.0",
  two:"0.00;(0.00);0.00",three:"0.000;(0.000);0.000",cash:"#,##0.00;[Red](#,##0.00);0.00",date:"dd mmm yyyy"};
const spacer=(sh,r,text)=>{
  put(sh,"B"+r,text);
  sh.getRange("A"+r).format.font=font("#899DA4",false,8);
  sh.getRange("B"+r+":H"+r).format.fill=soft;
  sh.getRange("B"+r+":H"+r).format.font=font(teal,true);
  sh.getRange("B"+r+":H"+r).format.rowHeight=20;
};
const input = new Map();
for(const tab of data.tabs) {
  const sh=wb.worksheets.add(tab.name);
  input.set(tab.name,sh);
  sh.showGridLines=false;
  const last=tab.rows.length+1;
  const end=col(tab.columns.length);
  const area="A1:"+end+last;
  const range=sh.getRange(area);
  const raw=tab.rows.map(row=>row.map((v,j)=>{
    if(v!==null && tab.columns[j].kind==="date")return (Date.parse(v.slice(0,10)+"T00:00:00Z")-Date.UTC(1899,11,30))/86400000;
    return v;
  }));
  range.values=[tab.columns.map(v=>v.title),...raw];
  const table=sh.tables.add(area,true,tab.name+"Records");
  table.showFilterButton=true;
  table.style="TableStyleLight1";
  table.showBandedRows=false;
  range.format.font=font();
  range.format.verticalAlignment="center";
  range.format.rowHeight=18;
  const header=sh.getRange("A1:"+end+"1");
  header.format.fill=tab.color;
  header.format.rowHeight=26;
  header.format.font=font("#FFFFFF",true,10);
  header.format.horizontalAlignment="left";
  for(let j=0;j<tab.columns.length;j++){
    const c=col(j+1), spec=tab.columns[j];
    sh.getRange(c+"1:"+c+last).format.columnWidthPx=spec.width;
    if(spec.kind) sh.getRange(c+"2:"+c+last).setNumberFormat(fmt[spec.kind]);
    if(spec.kind!=="date" && spec.kind) sh.getRange(c+"1").format.horizontalAlignment="center";
    if(spec.kind==="date" || (!spec.kind && j>0 && tab.columns[j-1].kind))
      sh.getRange(c+"1:"+c+last).format.horizontalAlignment="center";
  }
  for(let r=3;r<=last;r+=2)sh.getRange("A"+r+":"+end+r).format.fill="#F1F5F7";
  sh.getRange("A2:A"+last).format.font=font(teal,true);
  if(tab.name==="DUIDs") {
    sh.getRange("B2:B"+last).format.wrapText=true;
    for(let i=0;i<tab.rows.length;i++)if(tab.rows[i][1].length>44)sh.getRange("B"+(i+2)).format.rowHeight=31;
    const srow=last+3;
    put(sh,"B"+srow,"Source tables · Public AEMO releases");
    sh.getRange("B"+srow).format.font=font(teal,true);
    for(let i=0;i<data.citations.length;i++){
      const [title,url]=data.citations[i];
      const cell=sh.getRange("B"+(srow+i+1));
      cell.formulas=[['=HYPERLINK("'+url+'","'+title+'")']];
      cell.format.font={...font("#15679B"),underline:"single"};
    }
  }
  sh.freezePanes.freezeColumns(1);
  sh.freezePanes.freezeRows(1);
}
main.showGridLines=false;
const block=main.getRange("A1:H59");
block.format.font=font();
block.format.verticalAlignment="center";
block.format.rowHeight=18;
const widths=[20,105,177,113,123,126,122,133];
widths.forEach((x,j)=>main.getRange(col(j+1)+"1:"+col(j+1)+"36").format.columnWidthPx=x);
put(main,"B2","NEM battery rebidding  |  20 December 2026");
main.getRange("B2:H2").format.font=font(ink,true,14);
main.getRange("B2:H2").format.rowHeight=26;
main.getRange("B2:H2").format.borders={bottom:{style:"thin",color:"#7894A2"}};
put(main,"B3",main.name);
main.getRange("B3").format.font=font(muted);
main.getRange("A4").format.rowHeight=9;
spacer(main,5,"Latest offer patterns  ·  22 September to 20 December 2026");
main.getRange("B6:H6").values=[["Group","Pattern","DUIDs","Export MW","MW share","Stable","Energy MWh"]];
main.getRange("B6:H6").format.font=font(muted,true);
main.getRange("D6:H6").format.horizontalAlignment="right";
const stop=data.rows+1, g="DUIDs!$D$2:$D$"+stop, e="DUIDs!$F$2:$F$"+stop;
const h="DUIDs!$H$2:$H$"+stop, m="DUIDs!$G$2:$G$"+stop;
data.groups.forEach((s,j)=>{
  const r=7+j;
  main.getRange("B"+r+":C"+r).values=[[s.strategy,s.name]];
  main.getRange("D"+r+":H"+r).formulas=[[
    "=COUNTIF("+g+",$B"+r+")",
    "=SUMIF("+g+",$B"+r+","+e+")",
    '=IF($E$13=0,"n.a.",E'+r+'/$E$13)',
    '=COUNTIFS('+g+',$B'+r+','+h+',"stable")',
    "=SUMIF("+g+",$B"+r+","+m+")"
  ]];
  if(j%2===1)main.getRange("B"+r+":H"+r).format.fill="#F2F6F7";
});
main.getRange("B7:B12").format.font=font(teal,true);
put(main,"B13","Total");
main.getRange("D13:H13").formulas=[["D","E","F","G","H"].map(c=>"=SUM("+c+"7:"+c+"12)")];
main.getRange("B13:H13").format.font=font(ink,true);
main.getRange("B13:H13").format.borders={top:{style:"thin",color:"#7C9DA3"}};
main.getRange("D7:E13").setNumberFormat(fmt.int);
main.getRange("F7:F13").setNumberFormat(fmt.pct);
main.getRange("G7:G13").setNumberFormat(fmt.int);
main.getRange("H7:H13").setNumberFormat(fmt.dec);
main.getRange("A14").format.rowHeight=11;
spacer(main,15,"How to read the evidence");
const notes=[
 ["DUIDs","The register includes scheduled bidirectional units. S0 has too little routine evidence to assign a pattern."],
 ["Offers","The evening window is 16:00–21:00 NEM time. T−30 and applied show the share at or below A$300/MWh."],
 ["Release","A release adds at least 20% of available MW below or at the strike on the same price ladder and availability."],
 ["Replay","1 October to 20 December 2026 uses the 30 September labels. New means absent from that earlier register."],
 ["Events","A spike exceeds A$300/MWh. An extreme slot exceeds A$1,000/MWh. A new episode follows a gap over an hour."],
 ["Output","Discharge estimates use a linear ramp to the target, divided by rated exposure. Blank cells indicate insufficient data."],
 ["Execution","E codes describe similar submission patterns. EU is unlinked and E0 has too little history. No vendor is inferred."],
 ["Shifts","The week marks a possible change. Both checks means the shift also survived two alternative penalties."],
 ["Policy","1 Oct to 20 Dec. Both windows fix charging and throughput. All values are A$ per rated MW per day."],
 ["Scope","These are historical comparisons. Settlement, contracts, degradation and the effect of new bids on price are excluded."]
];
notes.forEach(([k,v],i)=>{
  const r=16+i;put(main,"B"+r,k);put(main,"C"+r,v);
  main.getRange("B"+r).format.font=font(teal,true);
  main.getRange("C"+r).format.font=font(ink,false,10);
  main.getRange("A"+r).format.rowHeight=19;
});
main.getRange("A26").format.rowHeight=10;
spacer(main,27,"What distinguishes the groups");
const guide=[
 ["S1","An early offer places at least 70% of prior available volume at or below A$300/MWh."],
 ["S2","A late release occurs in at least 25% of comparable evening intervals."],
 ["S3","At most 40% of the clipped applied stack is at or below A$300/MWh."],
 ["S4","The largest enabled frequency service averages at least 35% of rated MW."],
 ["S5","The remaining supported units have mixed offer patterns."],
 ["Priority","The assignment order is S4, S2, S1, S3, then S5. Individual flags may overlap."],
 ["Stability","Stable requires at least 45 days, 85% block agreement and 80% agreement across alternative specifications."]
];
guide.forEach(([k,v],i)=>{const r=28+i;put(main,"B"+r,k);put(main,"C"+r,v);main.getRange("B"+r).format.font=font(teal,true);});
spacer(main,36,"Supply  ·  30 November to 20 December 2026");
const note=[
 ["Basis","59 supported units. T−30 and applied MW are 21-day medians at or below A$300/MWh. Closed offers count."],
 ["Net","P10, P50 and P90 use daily changes after aggregation. They include availability moves. Do not add percentiles."],
 ["Release","Mean MW added on large same-cap releases. All slots and matched give two denominators for the release rate."],
 ["Scope","Filter to one scope. Group, region and within-region summaries overlap. These are historical references."]
];
note.forEach(([k,v],i)=>{const r=37+i;put(main,"B"+r,k);put(main,"C"+r,v);main.getRange("B"+r).format.font=font(teal,true);});
spacer(main,42,"Further unit evidence  ·  Rightmost columns of Offers and Replay");
put(main,"B43","Strict rate");put(main,"C43","All versions keep the same ladder and maximum. Lead is seconds from sustained increase to interval start.");
put(main,"B44","Errors");put(main,"C44","1 Nov to 20 Dec. MAE uses the 21-day median. The release probability scores the unit and peer blend.");
put(main,"B45","Gains");put(main,"C45","1 Oct to 20 Dec. Change from day-ahead value with a 20% reserve and the 30-minute price warning.");
main.getRange("B43:B45").format.font=font(teal,true);
put(main,"B46","Strict shares");put(main,"C46","Both offers use the sum of the same available MW over deliveries with unchanged maximum and ladder.");
main.getRange("B46").format.font=font(teal,true);
spacer(main,48,"Measured  ·  Four-second AEMO readings during spikes, 1 October to 20 December 2026");
const measured=[
 ["Complete","All 75 readings must be good and match the DUID and participant. Missing readings leave the result blank."],
 ["Output","Gross export divided by rated exposure. Compare measured power and the linear ramp on the same slots."],
 ["Absolute gap","Mean absolute difference in export share. These measurements do not establish financial settlement."],
 ["Starts","First spike without a T−30 price warning. All slots includes high prices excluded by the network screen."]
];
measured.forEach(([k,v],i)=>{const r=49+i;put(main,"B"+r,k);put(main,"C"+r,v);main.getRange("B"+r).format.font=font(teal,true);});
spacer(main,54,"Advance  ·  Move a planned sale forward after a price warning, 1 October to 20 December 2026");
const early=[
 ["Signal","T−30 above A$300/MWh, compared with the price of a later planned sale. No energy is held in reserve."],
 ["Gains","A$ per rated MW-day versus the day-ahead plan. Deferral is the full-day reserve. Ex 12 Oct omits that date."],
 ["Additions","Intervals with higher planned export. Above $300 counts those with a regional price above A$300/MWh."],
 ["Max draw","Largest fall below planned storage as a share of rated MWh. The rule limits this to 20%."],
 ["Limits","Fixed prices, throughput and end charge. These schedules omit actual outages and network dispatch."]
];
early.forEach(([k,v],i)=>{const r=55+i;put(main,"B"+r,k);put(main,"C"+r,v);main.getRange("B"+r).format.font=font(teal,true);});
wb.recalculate();
const scan=async f=>{
  const q=await f.inspect({kind:"match",searchTerm:"#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!",options:{useRegex:true,maxResults:50},maxChars:1800});
  console.log("Errors",q.ndjson);
  if(/#REF!|#DIV\/0!|#VALUE!|#NAME\?|#N\/A|#NUM!|#NULL!|#SPILL!|#CALC!/.test(q.ndjson))throw new Error("formula errors");
};
const check=async (book,label)=>{
  const s=book.worksheets.getItem("Summary");
  const grid=s.getRange("D7:H13").values;
  console.log(label,JSON.stringify(grid));
  const expected=data.groups.map(x=>[x.units,x.mw,x.mw/data.export,x.stable,x.mwh]);
  expected.push([data.rows,data.export,1,data.groups.reduce((n,x)=>n+x.stable,0),data.energy]);
  for(let i=0;i<expected.length;i++)for(let j=0;j<5;j++){
    if(typeof grid[i][j]!=="number"||Math.abs(expected[i][j]-grid[i][j])>1e-5)throw new Error("bad summary "+i+","+j);
  }
  const reads=await book.inspect({kind:"table",range:"Summary!B6:H13",include:"values,formulas",tableMaxRows:9,tableMaxCols:7,maxChars:2500});
  console.log(reads.ndjson);await scan(book);
};
await check(wb,"calculated");
const pkg=await SpreadsheetFile.exportXlsx(wb);
await pkg.save(output);
const saved=await SpreadsheetFile.importXlsx(await FileBlob.load(output));
await check(saved,"reopened");
const checks=[];
for(const t of [{name:"Summary",preview:"A1:H59"},...data.tabs]){
  const sh=saved.worksheets.getItem(t.name);
  if(t.name!=="Summary"){
    const r=t.rows.length;
    for(const k of [0,Math.floor(r/2),r-1]){
      const line=sh.getRange("A"+(k+2)+":"+col(t.columns.length)+(k+2)).values[0];
      if(line[0]!==t.rows[k][0])throw new Error("bad id in "+t.name);
    }
    if(sh.tables.items.length!==1)throw new Error("missing table in "+t.name);
  }
  const png=await saved.render({sheetName:t.name,range:t.preview,scale:1,format:"png"});
  await fs.writeFile(path.join(root,t.name+".png"),new Uint8Array(await png.arrayBuffer()));
  checks.push({name:t.name,preview:t.preview,rows:t.rows?.length||0,tables:sh.tables.items.length});
}
const source=saved.worksheets.getItem("DUIDs");
const cites=source.getRange("B"+(stop+4)+":B"+(stop+3+data.citations.length)).formulas;
for(const [i,[title,target]] of data.citations.entries())if(!cites[i][0].includes(target))throw new Error("citation "+title);
const prev=saved.worksheets.getItem("Summary").getRange("E13").values[0][0];
const original=source.getRange("F2").values[0][0];
source.getRange("F2").values=[[original+1]];
saved.recalculate();
if(saved.worksheets.getItem("Summary").getRange("E13").values[0][0]!==prev+1)throw new Error("failed formula perturbation");
await fs.writeFile(path.join(root,"checks.json"),JSON.stringify({checks,liveTotal:true,links:cites.length,groups:data.groups.length},null,2));
console.log("Reopened, checked and rendered",checks.length);
