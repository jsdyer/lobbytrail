// LDA.gov assigns quarter codes to the period covered, not the submission date.
export const metrics = {share:'Share declaring no activity',reports:'Standard reports',noActivity:'Reports declaring no activity',amendments:'Standard amendments'};
export const stamp = row => row.year + ' Q' + row.quarter;
export const key = row => row.year + '-Q' + row.quarter;
export const value = (row, metric) => metric === 'share' ? 100 * row.noActivity / (row.reports + row.noActivity) : row[metric];
export const count = n => n.toLocaleString('en-CA');
export const display = (row,metric) => metric === 'share' ? value(row,metric).toFixed(2)+'%' : count(value(row,metric));
export function comparison(rows, position, mode) {
  const selected = rows[position];
  if (mode==='base') return rows.find(row=>row.year===rows[0].year && row.quarter===selected.quarter && row.year!==selected.year);
  return rows[position-(mode==='previous' ? 1 : 4)];
}
export function difference(row, base, metric) {
  const delta = value(row,metric)-value(base,metric);
  const sign = delta>0?'+':'';
  if (metric==='share') return sign+delta.toFixed(2)+' percentage points';
  return sign+count(delta)+' ('+sign+(100*delta/value(base,metric)).toFixed(1)+'%)';
}
export function source(row, field) {
  const type = {reports:'Q'+row.quarter,noActivity:'Q'+row.quarter+'Y',amendments:row.quarter+'A'}[field];
  return 'https://lda.gov/api/v1/filings/?'+new URLSearchParams({filing_year:row.year,filing_type:type,page_size:1});
}
