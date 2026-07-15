const fmt=n=>new Intl.NumberFormat('en-US',{maximumFractionDigits:1}).format(n);
async function load(){
  const [o,p,t,r]=await Promise.all(['/analytics/overview','/analytics/pareto','/analytics/trends','/reports/latest'].map(u=>fetch(u).then(x=>{if(!x.ok)throw Error(`${u}: ${x.status}`);return x.json()})));
  document.querySelector('#quality-status').textContent=r.is_valid?'VALID':'INVALID';
  document.querySelector('#run-count').textContent=fmt(o.run_count);
  document.querySelector('#batch-count').textContent=fmt(o.batch_count);
  document.querySelector('#pass-rate').textContent=`${fmt(o.inspection_pass_rate*100)}%`;
  document.querySelector('#changeover').textContent=`${fmt(o.mean_changeover_minutes)} min`;
  document.querySelector('#rows-checked').textContent=fmt(r.rows_checked);
  document.querySelector('#errors').textContent=fmt(r.errors.length);
  document.querySelector('#defect-quantity').textContent=fmt(o.defect_quantity);
  document.querySelector('#aoi-flags').textContent=fmt(o.aoi_flagged_signal_count);
  document.querySelector('#out-of-range-events').textContent=fmt(o.out_of_range_event_count);
  document.querySelector('#drift').textContent=fmt(r.drift_score);
  document.querySelector('#report-id').textContent=r.report_id.slice(0,8);
  const max=Math.max(1,...p.items.map(x=>x.count));
  document.querySelector('#pareto').innerHTML=p.items.length?p.items.map(x=>`<div class="bar-row"><span>${x.defect_type}</span><div class="bar"><i style="width:${100*x.count/max}%"></i></div><strong>${x.count}</strong></div>`).join(''):'<span>No failed inspections</span>';
  const maxUnits=Math.max(1,...t.items.map(x=>x.planned_units));
  document.querySelector('#trends').innerHTML=t.items.map(x=>`<div class="trend-group" title="${x.date}: actual ${x.actual_units} / planned ${x.planned_units}"><div class="trend-bars"><i class="planned" style="height:${100*x.planned_units/maxUnits}%"></i><i class="actual" style="height:${100*x.actual_units/maxUnits}%"></i></div><span>${x.date.slice(5)}</span></div>`).join('');
}
load().catch(err=>{document.querySelector('#quality-status').textContent='API ERROR';console.error(err)});
