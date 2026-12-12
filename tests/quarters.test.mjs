import {test} from 'node:test';
import assert from 'node:assert/strict';
import {comparison, display, difference, source} from '../web/us/model.mjs';

const rows = Array.from({length:9}, (_,i)=>({
  year:2020+Math.floor(i/4),quarter:i%4+1,reports:80+i,noActivity:20-i,amendments:40
}));
test('share excludes amendments and its change uses percentage points',()=>{
  assert.equal(display(rows[0],'share'),'20.00%');
  assert.equal(difference(rows[8],rows[0],'share'),'-8.00 percentage points');
  assert.equal(difference(rows[8],rows[0],'reports'),'+8 (+10.0%)');
});
test('same quarter, last year and previous quarter stay distinct',()=>{
  for(const [mode,i] of [['year',4],['previous',7],['base',0]]) {
    assert.equal(comparison(rows,8,mode),rows[i]);
    assert.equal(comparison(rows,0,mode),undefined);
  }
});
test('links use the correct filing type in the matching year',()=>{
  for (const [field,code] of [['reports','Q4'],['amendments','4A'],['noActivity','Q4Y']]) {
    const params=new URL(source(rows[7],field)).searchParams;
    assert.equal(params.get('filing_type'),code);
    assert.equal(params.get('filing_year'),'2021');
  }
});
