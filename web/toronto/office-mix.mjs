const mix = document.querySelector('#office-mix');
const plot = mix.querySelector('.office-plot');
const picker = mix.querySelector('#office-picker');
const panels = [...mix.querySelectorAll('.office-detail')];
const columns = [...mix.querySelectorAll('.office-year')];
const scales = mix.querySelector('.office-scales');
const choiceFromHash = () => location.hash.match(/^#office-(\d{4})$/)?.[1];
const years = new Set(columns.map(column => column.dataset.year));

function show(year) {
  if (!years.has(year)) year = mix.dataset.default;
  picker.value = year;
  for (const panel of panels) {
    const active = panel.id === 'office-' + year;
    panel.hidden = !active;
    panel.open = active;
  }
  for (const column of columns) {
    if (column.dataset.year === year) column.setAttribute('aria-current', 'true');
    else column.removeAttribute('aria-current');
  }
}

function select(year) {
  show(year);
  const url = new URL(location.href);
  url.hash = 'office-' + year;
  history.replaceState(null, '', url);
}

for (const column of columns) {
  column.addEventListener('click', event => {
    if (event.altKey || event.ctrlKey || event.shiftKey || event.metaKey) return;
    event.preventDefault();
    select(column.dataset.year);
  });
}
picker.addEventListener('change', () => select(picker.value));
window.addEventListener('hashchange', () => show(choiceFromHash()));
for (const button of scales.querySelectorAll('button')) {
  button.addEventListener('click', () => {
    plot.dataset.scale = button.dataset.scale;
    for (const other of scales.querySelectorAll('button')) {
      other.setAttribute('aria-pressed', String(other === button));
    }
    for (const label of plot.querySelectorAll('[data-units]')) {
      label.hidden = label.dataset.units !== button.dataset.scale;
    }
  });
}
scales.hidden = false;
picker.parentElement.hidden = false;
show(choiceFromHash());
