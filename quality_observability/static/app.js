const fmt = n => new Intl.NumberFormat('en-US', { maximumFractionDigits: 1 }).format(n);
const refreshButton = document.querySelector('#refresh-data');
const statusElement = document.querySelector('#quality-status');

function setLoading(isLoading) {
  document.body.classList.toggle('is-loading', isLoading);
  refreshButton.disabled = isLoading;
  refreshButton.querySelector('span').textContent = isLoading ? '↻' : '↻';
  refreshButton.lastChild.textContent = isLoading ? ' Refreshing…' : ' Refresh data';
}

async function fetchJson(url) {
  const response = await fetch(url);
  if (!response.ok) throw Error(`${url}: ${response.status}`);
  return response.json();
}

function renderPareto(items) {
  const target = document.querySelector('#pareto');
  if (!items.length) {
    target.textContent = 'No failed inspections in the current data window.';
    return;
  }
  const max = Math.max(1, ...items.map(item => item.count));
  target.innerHTML = items.map(item => `<div class="bar-row"><span>${item.defect_type}</span><div class="bar"><i style="width:${100 * item.count / max}%"></i></div><strong>${item.count}</strong></div>`).join('');
}

function renderTrend(items) {
  const maxUnits = Math.max(1, ...items.map(item => item.planned_units));
  document.querySelector('#trends').innerHTML = items.map(item => `<div class="trend-group" title="${item.date}: actual ${item.actual_units} / planned ${item.planned_units}"><div class="trend-bars"><i class="planned" style="height:${100 * item.planned_units / maxUnits}%"></i><i class="actual" style="height:${100 * item.actual_units / maxUnits}%"></i></div><span>${item.date.slice(5)}</span></div>`).join('');
}

async function load() {
  setLoading(true);
  try {
    const [overview, pareto, trends, report] = await Promise.all([
      fetchJson('/analytics/overview'),
      fetchJson('/analytics/pareto'),
      fetchJson('/analytics/trends'),
      fetchJson('/reports/latest'),
    ]);
    statusElement.textContent = report.is_valid ? 'VALID' : 'INVALID';
    statusElement.classList.toggle('status-invalid', !report.is_valid);
    document.querySelector('#run-count').textContent = fmt(overview.run_count);
    document.querySelector('#batch-count').textContent = fmt(overview.batch_count);
    document.querySelector('#pass-rate').textContent = `${fmt(overview.inspection_pass_rate * 100)}%`;
    document.querySelector('#changeover').textContent = `${fmt(overview.mean_changeover_minutes)} min`;
    document.querySelector('#rows-checked').textContent = fmt(report.rows_checked);
    document.querySelector('#errors').textContent = fmt(report.errors.length);
    document.querySelector('#defect-quantity').textContent = fmt(overview.defect_quantity);
    document.querySelector('#aoi-flags').textContent = fmt(overview.aoi_flagged_signal_count);
    document.querySelector('#out-of-range-events').textContent = fmt(overview.out_of_range_event_count);
    document.querySelector('#drift').textContent = fmt(report.drift_score);
    document.querySelector('#report-id').textContent = report.report_id.slice(0, 8);
    renderPareto(pareto.items);
    renderTrend(trends.items);
  } catch (error) {
    statusElement.textContent = 'API ERROR';
    statusElement.classList.add('status-invalid');
    console.error(error);
  } finally {
    setLoading(false);
  }
}

refreshButton.addEventListener('click', load);
load();
