import {metrics, key, stamp, display, count, value, comparison, difference, source} from './model.mjs';
const $ = id => document.getElementById(id);
const rows=JSON.parse($('source-data').textContent);
const params=new URLSearchParams(location.search);
let current=rows.findIndex(r=>key(r)===params.get('quarter'));
if (current<0) current=rows.length-1;
if (Object.hasOwn(metrics,params.get('metric'))) $('metric').value=params.get('metric');
if (['year','previous','base'].includes(params.get('compare'))) $('compare').value=params.get('compare');
const element=(name,text)=>{const el=document.createElement(name);el.textContent=text;return el};
const cells=[];
const columns=['Year','Q1','Q2','Q3','Q4'];
for (const col of columns) $('matrix').append(element('span',col));
for (const [i,row] of rows.entries()) {
  if (row.quarter===1) $('matrix').append(element('strong',String(row.year)));
  const bar=element('button','');
  bar.type='button';
  bar.addEventListener('click',()=>select(i));
  cells.push(bar);
  $('matrix').append(bar);
}
for (let q=rows.at(-1).quarter; q<4; q++) $('matrix').append(element('span','—'));

function select(position,update=true) {
  current=position;
  const metric=$('metric').value, compare=$('compare').value;
  const row=rows[position], base=comparison(rows,position,compare);
  const max=Math.max(...rows.map(r=>value(r,metric)));
  for (const [i,r] of rows.entries()) {
    const bar=cells[i];
    bar.textContent=display(r,metric);
    bar.style.setProperty('--bar', (value(r,metric)/max*100)+'%');
    bar.setAttribute('aria-label', stamp(r)+', '+metrics[metric]+', '+display(r,metric));
    bar.setAttribute('aria-pressed', String(i===position));
    bar.classList.toggle('reference',r===base);
    bar.title=bar.getAttribute('aria-label')+(r===base?' · Comparison quarter':'');
  }
  $('number').textContent=display(row,metric);
  $('when').textContent=stamp(row)+' · '+['January–March','April–June','July–September','October–December'][row.quarter-1];
  $('measure').textContent=metrics[metric];
  $('difference').textContent=base?difference(row,base,metric)+' from '+stamp(base)+' ('+display(base,metric)+')':'No earlier comparison for this selection. Choose a later quarter.';
  $('explain').textContent=metric==='amendments'
    ?'An amendment corrects a previous filing. Recent quarters have had less time for corrections.'
    :count(row.noActivity)+' of '+count(row.reports+row.noActivity)+' reports declared no activity. This share excludes amendments and terminations.';
  $('back').disabled=current===0;
  $('forward').disabled=$('recent').disabled=current===rows.length-1;
  $('breakdown').textContent='Check the figures for '+stamp(row);
  $('figures').replaceChildren();
  for(const item of [row,base].filter(Boolean)){
    const line=element('p','');
    line.append(element('strong',stamp(item)+' · '));
    for (const field of ['reports','noActivity','amendments']) {
      if(field!=='reports') line.append(' · ');
      const link=element('a',count(item[field])+' '+metrics[field].toLowerCase());
      link.href=source(item,field);link.rel='noreferrer';line.append(link);
    }
    $('figures').append(line);
  }
  $('detail').textContent='Each link opens a live filing query on LDA.gov. Compare its count field with the saved number. The registry can change after the check date.';
  $('copied').textContent='';
  if (update) {
    const target=new URL(location.href);
    target.search=new URLSearchParams({metric,quarter:key(row),compare});
    history.replaceState(null,'',target);
  }
}
$('metric').onchange=$('compare').onchange=()=>select(current);
$('recent').onclick=()=>select(rows.length-1);
$('back').onclick=()=>select(current-1);
$('forward').onclick=()=>select(current+1);
$('share').onclick=async()=>{
  select(current);
  try {await navigator.clipboard.writeText(location.href);$('copied').textContent='Link copied.';}
  catch {$('copied').textContent='Copy this page’s address to share your selection.';}
};
select(current,false);
$('no-js').hidden=true;
$('explorer').hidden=false;
