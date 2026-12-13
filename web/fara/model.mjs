// Rows preserve the publisher's location labels and two independent event dates.
export const normal = text => text.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()
  .replace(/[^\p{L}\p{N}]+/gu,' ').trim();
export const title = label => label === '*' ? 'All locations' : label === 'USSR' ? label :
  label.toLowerCase().replace(/\b\w/g,c=>c.toUpperCase()).replace(/\b(Of|And|The)\b/g,c=>c.toLowerCase());

export function index(rows) {
  return rows.map(([place,start,end,code,principal,filer,pdf]) =>
    ({place,start,end,code,principal,filer,pdf,text:normal(principal+' '+filer)}));
}

export function options(params,places,min,max) {
  const conf = new URLSearchParams(params);
  const a=places.includes(conf.get('a'))||conf.get('a')==='*'?conf.get('a'):'CANADA';
  const compare=conf.get('b')??'MEXICO';
  const b=a!=='*' && compare!==a && places.includes(compare)?compare:'';
  const num=(key,fallback)=> {
    const n=Number(conf.get(key));
    return Number.isInteger(n)&&n>=min&&n<=max?n:fallback;
  };
  const x=num('from',Math.max(min,max-10)),y=num('to',max-1);
  const event=conf.get('event')==='end'?'end':'start';
  const q=(conf.get('q')||'').slice(0,100);
  return {a,b,from:Math.min(x,y),to:Math.max(x,y),event,q,pick:num('pick',0)};
}

export function groupYears(from,to){
  const span=to-from+1;
  const step=span>40?10:span>16?5:1;
  const buckets=[];
  for(let start=from;start<=to;){
    const end=Math.min(to,start+step-1);
    buckets.push({start,end,label:start===end?String(start):start+'–'+end,a:0,b:0});
    start=end+1;
  }
  return buckets;
}

export function analyze(records,{a,b,q,from,to,event,pick}) {
  const annual=Array.from({length:to-from+1},(_,i)=>({year:i+from,a:0,b:0}));
  const groups=groupYears(from,to);
  const code=/^#?\d+$/.test(q.trim())?q.trim().replace('#',''):'';
  const words=normal(q).split(' ').filter(Boolean);
  const matches=[];
  for(const row of records){
    const side=row.place===a || a==='*'?'a':row.place===b?'b':'';
    if(!side || (code ? row.code!==code : !words.every(w=>row.text.includes(w))))continue;
    if(!row[event])continue;
    const year=Number(row[event].slice(0,4));
    if(year<from||year>to)continue;
    ++annual[year-from][side];
    matches.push(row);
  }
  for(const g of groups)for(let y=g.start;y<=g.end;y++){
    const item=annual[y-from];g.a+=item.a;g.b+=item.b;
  }
  const chosen=groups.find(g=>g.start===pick);
  const rows=(chosen?matches.filter(r=>{
    const year=Number(r[event].slice(0,4));
    return year>=chosen.start&&year<=chosen.end;
  }):matches).sort((x,y)=>y[event].localeCompare(x[event])||x.code.localeCompare(y.code));
  return {rows,groups,annual,chosen};
}

export function totals(annual,side){
  const n=annual.reduce((sum,r)=>sum+r[side],0);
  const peak=Math.max(...annual.map(r=>r[side]));
  const years=annual.filter(r=>r[side]===peak).map(r=>r.year);
  return {n,peak,years};
}

export function csv(annual,state,edition){
  // Export annual aggregates only, with the search phrase kept in the browser.
  const header=['Year','DOJ location','Date field','Matching rows','DOJ file date','Name or number filter applied'];
  const rows=annual.flatMap(({year,a,b})=>[[state.a,a],[state.b,b]].filter(([place])=>place)
    .map(([place,value])=>[year,place==='*'?'All locations':place,state.event==='start'?'Registration':'Termination',value,edition,!!state.q.trim()]));
  return [header,...rows].map(row=>row.map(v=>'"'+String(v).replaceAll('"','""')+'"').join(',')).join('\r\n')+'\r\n';
}
