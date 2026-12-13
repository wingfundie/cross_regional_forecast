const assert=require('node:assert/strict');
const E=require('../pd_washouts/forward/engine.js');
const lim=[-1000,23200];
const curve=[22000,14000,5000,1200,900,500,300,0].map((x,i)=>[x,x/2,i*100,-i,0,3]);
const p={j:30,z:[curve[4],...curve.filter((x,i)=>i!==4),...curve.filter((x,i)=>i!==4).map(x=>x.map(v=>v+5))]};
assert.deepEqual(E.curve(p,0),curve);
assert.equal(E.curve(p,1)[6][0],305);
assert.equal(E.threshold(curve,0).mw,200);
assert.equal(E.threshold(curve,0).test,500);
assert.equal(E.threshold(curve,0,1000).mw,0);
assert.equal(E.evaluate(curve,-200,lim).value[0],5000);
assert.equal(E.evaluate(curve,150,lim).value[0],400);
assert.equal(E.evaluate(curve,150,lim).value[2],550);
assert.equal(E.evaluate(curve,100,lim).kind,'published');
assert.equal(E.evaluate(curve,1200,lim).excess,700);
assert.equal(E.evaluate(curve,1200,lim).unpriced,200);
assert.equal(E.evaluate(curve,1200,lim).stress[0],-500);
assert.equal(E.evaluate(curve,-1300,lim).stress,null);
assert.equal(E.evaluate(curve,null,lim),null);
const cliff=curve.map(a=>a.slice());cliff[6][0]=20000;
assert.equal(E.evaluate(cliff,900,lim).stress[0],-1000);
assert(E.evaluate(cliff,900,lim).clipped);
assert(E.threshold(cliff,0).nonmono);
const joint=E.joint(curve[4],curve[5],curve[6],0,lim);
assert.equal(joint.add[0],-100); assert.equal(joint.strong[2],600);
assert(E.joint(curve[4],curve[5],curve[3],0,lim).opposite);
assert.equal(E.joint(curve[4],curve[0],curve[0],0,lim).add[0],null);
assert.equal(E.median([40,60]),50);
assert.equal(E.median([4,1,5]),4);
assert.equal(E.median([4,1,null]),null);
assert.equal(E.settled([1,2,3,5,5,null]),null);
assert.equal(E.settled([1,2,3,4,5,300]).below,false);
assert.equal(E.settled([1,2,3,4,5,900]).cap,100);
assert.equal(E.cap(900),600);
assert.equal(E.cap(300),0);
assert.equal(E.cap(-50),0);
assert.equal(E.capRate([900,300,-100]),200);
assert.equal(E.capRate([900,...Array(47).fill(10)]),12.5);
assert.equal(E.capRate([900,null]),null);
assert.equal(E.capRate([]),null);
assert.equal(E.clock(48),'04:00');
const D={refs:['09','10','11'],hold:'12',history:{},limits:lim};
D.refs.forEach((d,i)=>D.history[d]={published:['10','11','12 04:57'][i],series:{
  'QLD1/30/-31':{A:100+i*100},'QLD1/30/-15':{A:50+i*10}}});
const run={k:-15,issue:'12 04:40'};
assert.deepEqual(E.refs(D,'12',run),['09','10']);
assert.equal(E.scenario(D,'12',run,p,0,'A').mw,55);
assert.equal(E.scenario(D,'12',run,p,0,'A',true).mw,150);
assert.equal(E.scenario(D,'12',run,p,0,'A',false,'11'),null);
assert.equal(E.scenario(D,'11',run,p,0,'A').mw,70);
run.issue='12 05:10';
assert.equal(E.scenario(D,'12',run,p,0,'A').mw,60);
const errors=[{basis:'late backfill',price:10,actual:100,base:310,actual_cap:0,washed:true},
  {basis:'received before block',price:180,actual:170,base:500,actual_cap:0,washed:true},
  {basis:'received before block',price:190,actual:220,base:500,actual_cap:2,washed:false}];
assert.equal(E.metrics(errors).mae,20);
assert.equal(E.metrics(errors).falseAlerts,1);
assert.equal(E.metrics(errors).precision,.5);
assert.equal(E.metrics(errors).rawCapMAE,(200+198)/2);
assert.equal(E.metrics(errors).capMAE,1);

const I=require('../pd_washouts/forward/intervals.js');
const dayProfiles=[
  {date:'09',seq:'11',A:600,B:0,units:[['U',600,50],['V',0,-50]]},
  {date:'10',seq:'12',A:150,B:-100,units:[['V',150,-100]]},
  {date:'11',seq:'13',A:60,B:-100,units:[['W',60,-100]]}
];
const period={j:30,end:'19:00',base:900,curve,region:'QLD1',observed:dayProfiles};
const table=I.compare([period],['09','10','11']);
const [repriced,net]=table[0].cases;
assert.deepEqual(repriced.map(s=>s.shift),[600,150,60,150]);
assert.equal(repriced[0].at,500);
assert.equal(repriced[0].excess,100);
assert.deepEqual(repriced[1].points,[[100,500],[200,300]]);
assert.equal(repriced[1].price,400);
assert.equal(repriced[1].cap,100);
assert.equal(I.exportsFor(table,{units:{}},false)[1].cap_per_MWh,100);
assert.equal(repriced[1].delta,-500);
assert.equal(net[0].price,900);
assert.equal(net[0].parts.length,2);
assert.equal(net[1].delta,300);
assert.deepEqual(net[3].parts,[['V',-50],['W',-50]]);
assert.deepEqual(I.replay({...period,observed:dayProfiles.slice(0,2)},'A',-1).parts,[['U',300],['V',75]]);
assert.equal(I.replay({...period,observed:[undefined]},'B',-1),null);
assert.equal(I.replay({...period,region:'NSW1'},'A',1).price,200);
assert.equal(I.exportsFor(table,{units:{}},false).length,8);
assert.equal(I.exportsFor(table,{units:{}},true).length,10);
