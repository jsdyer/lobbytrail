import {index, options, analyze, totals, csv, title} from './model.mjs';

const $ = id=>document.getElementById(id);
const el=(tag,text='',cls='')=>{
  const node=document.createElement(tag);node.textContent=text;node.className=cls;return node;
};
const fmt=n=>n.toLocaleString('en-CA');
const link=(text,href)=>{
  const a=el('a',text);a.href=href;a.referrerPolicy='no-referrer';return a;
};
const action=(text,fn)=>{
  const button=el('button',text);button.onclick=fn;return button;
};

function start({files,rows}){
  const edition=files[0].edition;
  const records=index(rows);
  const places=[...new Set(rows.map(row=>row[0]))].sort();
  const min=Math.min(...rows.map(row=>Number(row[1].slice(0,4))));
  const max=Number(edition.slice(0,4));
  const read=hash=>options(hash,places,min,max);
  let state=read(location.hash.slice(1)),page=0,data;
  const size=10;
  $('a').add(new Option('All locations','*'));
  $('b').add(new Option('One location only',''));
  for(const p of places)for(const id of ['a','b'])$(id).add(new Option(title(p),p));
  for(let y=max;y>=min;y--)for(const id of ['from','to'])$(id).add(new Option(String(y),String(y)));
  function update(patch){
    state={...state,pick:0,...patch};
    if(state.a===state.b||state.a==='*')state.b='';
    if(state.from>state.to){
      if('from'in patch)state.to=state.from;
      else state.from=state.to;
    }
    page=0;render();
  }
  function recordsPage(focus=false){
    const {chosen,rows}=data;
    const selected=chosen?.label??state.from+'–'+state.to;
    const pages=Math.ceil(rows.length/size);
    $('summary').textContent=fmt(rows.length)+' matching '+(rows.length===1?'row':'rows')+' · '+selected;
    $('detail').textContent=rows.length?
      'Latest '+(state.event==='start'?'registration':'termination')+' first. Select a registration number to follow it across all locations and years.':
      'No matching rows in this selection. Clear the search, change the dates or try all locations.';
    const container=$('records');container.replaceChildren();
    for(const r of rows.slice(page*size,(page+1)*size)){
      const node=el('article');
      const what=el('div'),who=el('div'),when=el('div'),docs=el('div');
      what.append(el('small',title(r.place)+' · Principal'),el('strong',r.principal));
      const follow=action('Follow #'+r.code,()=>{
        update({a:'*',b:'',from:min,to:max,event:'start',q:'#'+r.code});
        $('q').focus();
      });
      who.append(el('small','Registrant'),el('span',r.filer),follow);
      when.append(el('small','Registered'),el('span',r.start),el('small','Termination'),el('span',r.end||'No date listed'));
      if(r.end&&r.end<r.start)when.append(el('strong','End date precedes registration','flag'));
      if(r.pdf)docs.append(link('Exhibit AB · PDF','https://efile.fara.gov/docs/'+r.pdf));
      else docs.append(el('small','No exact exhibit match'));
      docs.append(link('DOJ index · #'+r.code+' (JSON)','https://efile.fara.gov/api/v1/RegDocs/json/'+r.code));
      node.append(what,who,when,docs);container.append(node);
    }
    $('prev').disabled=page===0;$('next').disabled=page+1>=pages;
    $('page').textContent=pages?'Page '+(page+1)+' of '+fmt(pages):'';
    $('page').parentNode.hidden=pages<=1;
    if(focus)$('summary').focus();
  }
  function render(){
    for(const id of ['a','b','event','q','from','to'])if($(id).value!==String(state[id]))$(id).value=state[id];
    $('b').disabled=state.a==='*';
    for(const op of $('b').options)op.disabled=op.value===state.a;
    data=analyze(records,state);
    const {groups,annual,chosen}=data;
    const sides=state.b?['a','b']:['a'];
    const kind=state.event==='end'?'Terminations':'Registrations';
    $('chart-title').textContent=kind+' · '+(state.from===state.to?state.from:state.from+'–'+state.to);
    $('counts').replaceChildren();$('legend').replaceChildren();$('chart').replaceChildren();
    for(const side of sides){
      const {n,peak,years}=totals(annual,side);
      const label=title(state[side]);
      const box=el('div','','total '+side);
      box.append(el('strong',fmt(n)),el('span',label));
      if(peak&&annual.length>1)box.append(el('small','Most in one year · '+fmt(peak)+' in '+(years.length<=2?years.join(' and '):years[0]+' and '+(years.length-1)+' other years')));
      $('counts').append(box);
      $('legend').append(el('span',label,'key '+side));
    }
    $('context').textContent=(state.event==='end'?'Rows without an end date are excluded. ':'Counted by principal registration date. ')+
      (state.to===max?'Partial year through the '+edition+' file.':'');
    const largest=Math.max(1,...groups.flatMap(g=>[g.a,g.b]));
    const chart=$('chart');chart.style.setProperty('--n',groups.length);
    chart.classList.toggle('compact',groups.length>7);
    groups.forEach((g,i)=>{
      const bar=action('',()=>{
        update({pick:g===chosen?0:g.start});
        $('chart').children[i].focus({preventScroll:true});
      });
      const phrase=g.label+' · '+sides.map(s=>title(state[s])+' '+fmt(g[s])).join(', ');
      bar.title=phrase;bar.setAttribute('aria-label',phrase);
      bar.setAttribute('aria-pressed',String(g===chosen));
      const area=el('span','','pair');
      for(const side of sides){
        const rect=el('span','','bar '+side);
        rect.style.height=(100*g[side]/largest)+'%';
        rect.append(el('span',fmt(g[side]),'value'));area.append(rect);
      }
      const tick=g.start===g.end?g.label:g.start+'\n–'+g.end;
      bar.append(area,el('span',tick,'tick'));chart.append(bar);
    });
    $('hint').textContent=chosen?chosen.label+' · '+sides.map(s=>title(state[s])+' '+fmt(chosen[s])).join(' · ')+'. See matching rows below.':
      'Choose a bar to inspect its records. All bars use the same scale. The CSV covers the full range.';
    $('zoom').hidden=!chosen||chosen.start===chosen.end;$('undo').hidden=!chosen;
    $('notice').textContent='';
    recordsPage();
    const params=new URLSearchParams(state);
    if(!chosen)params.delete('pick');if(!state.q)params.delete('q');
    history.replaceState(null,'','#'+params);
  }
  for(const key of ['a','b','event','from','to']){
    $(key).onchange=()=>update({[key]:['from','to'].includes(key)?Number($(key).value):$(key).value});
  }
  $('q').oninput=()=>update({q:$('q').value});
  $('full').onclick=()=>update({from:min,to:max});
  $('last').onclick=()=>update({from:max-10,to:max-1});
  $('alberta').onclick=()=>update({from:min,to:max,event:'start',a:'CANADA',b:'',q:'Alberta'});
  $('world').onclick=()=>{update({a:'*',b:'',from:min,to:max});$('q').focus()};
  $('reset').onclick=()=>update(read(''));
  $('undo').onclick=()=>update({});
  $('zoom').onclick=()=>update({from:data.chosen.start,to:data.chosen.end});
  $('prev').onclick=()=>{page--;recordsPage(true)};
  $('next').onclick=()=>{page++;recordsPage(true)};
  $('copy').onclick=async()=>{
    try{await navigator.clipboard.writeText(location.href);$('notice').textContent='Link copied.'}
    catch{$('notice').textContent='Copy the link from your address bar.'}
  };
  $('download').onclick=()=>{
    const url=URL.createObjectURL(new Blob([csv(data.annual,state,edition)],{type:'text/csv;charset=utf-8'}));
    const a=link('',url);a.download='fara-'+state.event+'-'+state.from+'-'+state.to+'.csv';a.click();
    setTimeout(()=>URL.revokeObjectURL(url),3000);
  };
  addEventListener('hashchange',()=>{
    if(location.hash==='#sources')$('sources').open=true;
    else if(location.hash.includes('='))update(read(location.hash.slice(1)));
  });
  document.querySelector('a[href="#sources"]').onclick=e=>{
    e.preventDefault();$('sources').open=true;$('sources').querySelector('summary').focus();
  };
  render();$('loading').hidden=true;$('tool').hidden=false;
}
fetch('./records.json').then(response=>{
  if(!response.ok)throw Error('File unavailable');
  return response.json();
}).then(start).catch(()=>{$('loading').textContent='The saved register could not load. Reload or use the DOJ links below.'});
