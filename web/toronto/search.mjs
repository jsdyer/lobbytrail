const $ = id => document.getElementById(id);
const url = new URL(location.href);
const format = value => value.toLocaleString('en-CA');
const node = (name,text) => {
  const element = document.createElement(name);
  element.textContent = text;
  return element;
};
async function load(path) {
  const response = await fetch(new URL(path,import.meta.url));
  if (!response.ok) throw new Error('Source capture unavailable');
  return response.json();
}
const shards = new Map();
let shown = 25;
function timeline(row, labels) {
  const detail = document.createElement('details');
  detail.append(node('summary',row[0]+' · '+(row[3].map(i=>labels[i]).join(', ') || 'Firm unreported')));
  detail.append(node('p',[row[1],row[2],row[5] && 'Approved '+row[5],row[4].map(i=>labels[i]).join(' · ')].filter(Boolean).join(' · ')));
  const area = document.createElement('div');
  detail.append(area);
  detail.addEventListener('toggle',async () => {
    if (!detail.open || area.childElementCount) return;
    const bucket = Number(row[0].slice(2)) % 64;
    try {
      if (!shards.has(bucket)) shards.set(bucket,load('data/'+bucket+'.json'));
      const all = (await shards.get(bucket))[row[0]];
      let entries = all.filter(r=>!$('year').value || r[0].startsWith($('year').value));
      const day = url.searchParams.get('day');
      const role = url.searchParams.get('role');
      if (day && role && url.searchParams.get('q')?.toUpperCase() === row[0]) {
        const filtered = entries.filter(r => r[0] === day && (labels[r[3]] || 'Unspecified role') === role);
        const explanation = node('p',format(filtered.length)+' filed '+(filtered.length === 1 ? 'entry' : 'entries')+' for '+role+' on '+day+'. ');
        const reset = node('a','See all dated entries for this registration');
        const full = new URL(url);
        full.searchParams.delete('day');
        full.searchParams.delete('role');
        reset.href = full.href;
        explanation.append(reset);
        area.append(explanation);
        entries = filtered;
      } else {
        area.append(node('p',format(entries.length)+' dated communication entries'));
      }
      const list = document.createElement('ol');
      let offset = 0;
      const more = node('button','More communication entries');
      function append() {
        for (const r of entries.slice(offset,offset+30)) list.append(node('li',[r[0],...r.slice(1).map(k=>labels[k]).filter(Boolean)].join(' · ')));
        offset += 30;
        more.hidden = offset >= entries.length;
      }
      more.onclick = append;
      area.append(list,more);
      append();
    } catch {
      shards.delete(bucket);
      area.textContent = 'Could not open this timeline. Close and reopen to retry.';
    }
  });
  if ($('q').value.trim().toUpperCase() === row[0]) detail.open = true;
  return detail;
}
async function start() {
  const {cases, labels, sourceDate} = await load('data/index.json');
  const subjects = [...new Set(cases.flatMap(r=>r[4].map(i=>labels[i])))].sort();
  const years = [...new Set(cases.flatMap(r=>Object.keys(r[6])))].sort().reverse();
  for (const [key,values] of [['subject',subjects],['year',years]]) {
    for (const s of values) $(key).add(new Option(s,s));
    const initial=url.searchParams.get(key);
    if (values.includes(initial)) $(key).value = initial;
  }
  $('q').value = url.searchParams.get('q') || '';
  function render() {
    const term=$('q').value.trim().toLowerCase(), subject=$('subject').value, year=$('year').value;
    const scope=cases.filter(r=>(!subject||r[4].some(i=>labels[i]===subject)) &&
      (!term || [r[0],...r[3].map(i=>labels[i])].some(s=>s.toLowerCase().includes(term))));
    const found=scope.filter(r=>!year||r[6][year]);
    const counts=found.reduce((n,r)=>n+(year ? r[6][year] : Object.values(r[6]).reduce((sum,k)=>sum+k,0)),0);
    $('summary').textContent=format(found.length)+(found.length===1?' registration · ':' registrations · ')+format(counts)+(counts===1?' dated communication entry':' dated communication entries');
    const end=Number(year||Number(sourceDate.slice(0,4))-1), first=end-1;
    const firms=y=>new Set(scope.filter(r=>r[6][y]).flatMap(r=>r[3].map(k=>labels[k].toLowerCase())));
    const a=firms(first), b=firms(end), common=[...b].filter(s=>a.has(s)).length;
    $('compare').textContent=years.includes(String(first)) && years.includes(String(end))
      ? 'Named firms with dated entries: '+format(b.size-common)+' in '+end+' only, '+format(common)+' in both years, '+format(a.size-common)+' in '+first+' only.'+(end===Number(sourceDate.slice(0,4))?' The latest year is partial.':'') : '';
    $('list').replaceChildren(...found.slice(0,shown).map(row=>timeline(row,labels)));
    $('more').hidden=shown>=found.length;
    for (const [key,value] of [['q',term],['subject',subject],['year',year]]) {
      if(value) url.searchParams.set(key,value);else url.searchParams.delete(key);
    }
    history.replaceState(null,'',url);
  }
  $('filters').onsubmit=e=>{
    e.preventDefault();
    shown=25;
    url.searchParams.delete('day');
    url.searchParams.delete('role');
    render();
  };
  $('more').onclick=()=>{shown+=25;render();};
  render();
}
start().catch(()=>{$('summary').textContent='Could not load the city index. The saved results below are available.';});
