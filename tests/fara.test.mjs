import test from 'node:test';
import assert from 'node:assert/strict';
import {index,options,analyze,totals,csv,groupYears} from '../web/fara/model.mjs';

const rows=index([
  ['CANADA','2024-01-01','','79','Québec Arts','ABC',''],
  ['CANADA','2025-05-01','2024-12-01','79','Québec Arts East','ABC',''],
  ['MEXICO','2024-02-01','2025-02-01','790','Fabrica','ABC',''],
]);
const config=q=>options(q,['CANADA','MEXICO'],1942,2026);

test('annual dates keep zeroes, preserve repeated filings and treat dates independently',()=>{
  const {annual,rows:matching}=analyze(rows,config('from=2023&to=2025'));
  assert.deepEqual(annual,[{year:2023,a:0,b:0},{year:2024,a:1,b:1},{year:2025,a:1,b:0}]);
  assert.equal(matching.length,3);
  assert.deepEqual(totals(annual,'a'),{n:2,peak:1,years:[2024,2025]});
  const end=analyze(rows,config('event=end&pick=2024'));
  assert.equal(end.rows.length,1);
  assert.equal(end.rows[0].start,'2025-05-01');
});

test('lookups handle accents and exact registration numbers with one global count',()=>{
  for(const q of ['a=*&q=quebec','q=%2379','q=79']){
    assert.equal(analyze(rows,config(q)).rows.length,2);
  }
  assert.equal(analyze(rows,config('a=*&q=abc')).rows.length,3);
  assert.equal(config('a=*&b=CANADA').b,'');
  assert.equal(config('a=CANADA&b=CANADA').b,'');
  assert.equal(config('from=2200&to=1923').from,2016);
});

test('periods partition long histories including partial final groups',()=>{
  assert.deepEqual(groupYears(1942,2026).map(r=>r.end),[1951,1961,1971,1981,1991,2001,2011,2021,2026]);
  const result=analyze(rows,config('from=1942&to=2026&pick=2022'));
  assert.equal(result.rows.length,3);
  assert.equal(result.chosen.a,2);
});

test('CSV contains annual, filtered numbers without names or the query',()=>{
  const state=config('q=Quebec&from=2024&to=2025');
  const file=csv(analyze(rows,state).annual,state,'2026-12-12');
  assert.equal(file.trim().split('\r\n').length,5);
  assert.match(file,/"CANADA","Registration","1"/);
  assert.doesNotMatch(file,/Arts|Quebec|ABC/);
});
