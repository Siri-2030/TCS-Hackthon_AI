/* Frontend for the contract endpoints only. Add ?mock=1 to run on /web/samples/*.json. */
const MOCK = new URLSearchParams(location.search).get('mock') === '1';
const LABEL = {vib:'Vibration (mm/s)',pm:'PM overdue (days)',cover:'Stock cover (h)',delay:'Supplier delay (h)',defect:'Defect (%)',att:'Attendance (%)',change:'Schedule change (%)',notes:'Issue notes'};
const SHORT = {vib:'Vib',pm:'PM overdue',cover:'Cover',delay:'Delay',defect:'Defect',att:'Attendance',change:'Change',notes:'Notes'};
const RANGE = {vib:[1.5,9,.1],pm:[0,30,1],cover:[2,48,1],delay:[0,24,1],defect:[0.5,8,.1],att:[65,100,1],change:[0,40,1],notes:[0,6,1]};
const MACHINE = ['vib','pm','defect'];
const STATUSES = ['open','acknowledged','closed'];
const S = {role:'manager', view:'queue', risks:null, metrics:null, esc:null, sel:null};
const $ = s => document.querySelector(s);
const esc = t => String(t ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const inr = n => n >= 1e7 ? '₹' + (n/1e7).toFixed(2) + ' Cr' : n >= 1e5 ? '₹' + (n/1e5).toFixed(1) + ' L' : '₹' + Math.round(n).toLocaleString('en-IN');
const pct = f => f == null ? '–' : Math.round(f * 100) + '%';
/* Colour comes from the API's `level` (ok | watch | critical), never from p. */
const LEVEL = {ok:['lo','OK'], watch:['mid','Watch'], critical:['hi','Critical']};
const tone = l => (LEVEL[l] || ['na'])[0];
const label = l => (LEVEL[l] || [0,'–'])[1];
/* Fallback ONLY for /api/simulate, whose contract response has no level: same cut-offs as the plan. */
const levelOf = p => p >= .6 ? 'critical' : p >= .3 ? 'watch' : 'ok';

/* ---- mock layer (only used with ?mock=1) ---- */
const EFFECTS = {machine_inspect:{vib:3.2,pm:0,notes:0},machine_slow:{vib:5.0},material_expedite:{delay:2,cover:24},material_resequence:{cover:18},quality_verify:{defect:2.0,notes:0},workforce_reassign:{att:94},demand_freeze:{change:8}};
const OWNERS = {machine_inspect:'Maintenance',machine_slow:'Supervisor',material_expedite:'Stores',material_resequence:'Supervisor',quality_verify:'Quality',workforce_reassign:'Supervisor',demand_freeze:'Plant manager'};
const mem = {esc: null};
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function sample(name){ const r = await fetch('samples/' + name + '.json'); if(!r.ok) throw new Error('sample ' + name + ' missing'); return r.json(); }
const machineScore = r => r.drivers.filter(d => MACHINE.includes(d.key)).reduce((a,d) => a + d.contribution, 0);
function rankFor(list, role){
  const f = role === 'manager' ? r => r.rupees_at_risk : role === 'supervisor' ? r => r.p : machineScore;
  return [...list].sort((a,b) => f(b) - f(a));
}
async function mockApi(path, opt){
  await sleep(350);
  const u = new URL(path, location.origin), method = (opt && opt.method) || 'GET';
  if(u.pathname === '/health') return sample('health');
  if(u.pathname === '/api/metrics') return sample('metrics');
  if(u.pathname === '/api/risks') return rankFor(await sample('risks'), u.searchParams.get('role'));
  if(u.pathname.startsWith('/api/risks/')) return (await sample('risks')).find(r => r.id === u.pathname.split('/').pop());
  if(u.pathname === '/api/simulate'){
    const b = JSON.parse(opt.body);
    if((b.action_id && b.values) || (!b.action_id && !b.values)) throw new Error('send action_id OR values');
    const r = (await sample('risks')).find(x => x.id === b.line_id);
    let values = {...r.values};
    if(b.action_id){
      const eff = EFFECTS[b.action_id] || {};
      for(const k in eff) values[k] = (k === 'cover' || k === 'att') ? Math.max(values[k], eff[k]) : Math.min(values[k], eff[k]);
    } else values = {...values, ...b.values};
    const w = {vib:.35,pm:.03,cover:-.03,delay:.25,defect:.3,att:-.05,change:.1,notes:.1};
    let z = Math.log(r.p/(1-r.p));
    for(const k in w) z += w[k] * (values[k] - r.values[k]);
    const p = 1/(1+Math.exp(-z));
    return {p, rupees_at_risk:Math.round(p*r.penalty), drivers:r.drivers, values};
  }
  if(u.pathname === '/api/escalations'){
    mem.esc = mem.esc || await sample('escalations');
    if(method === 'POST'){ const b = JSON.parse(opt.body); const e = {id:mem.esc.length+1, line_id:b.line_id, action_id:b.action_id, owner:OWNERS[b.action_id] || '', status:'open', created_at:new Date().toISOString()}; mem.esc.push(e); return e; }
    return mem.esc;
  }
  if(u.pathname.startsWith('/api/escalations/')){
    mem.esc = mem.esc || await sample('escalations');
    const e = mem.esc.find(x => String(x.id) === u.pathname.split('/').pop()); e.status = JSON.parse(opt.body).status; return e;
  }
  throw new Error('No mock for ' + path);
}
async function api(path, opt){
  if(MOCK) return mockApi(path, opt);
  const r = await fetch(path, opt && opt.body ? {...opt, headers:{'Content-Type':'application/json'}} : opt);
  if(!r.ok) throw new Error(path + ' returned ' + r.status);
  return r.json();
}

/* ---- rendering ---- */
const loading = t => `<div class="state"><span class="spin"></span>${esc(t)}</div>`;
const errBox = (m, retry) => `<div class="state err">Something went wrong: ${esc(m)}<br><br><button class="primary" onclick="${retry}">Retry</button></div>`;

async function loadAll(){
  $('#main').innerHTML = loading('Loading risks…');
  $('#metrics').innerHTML = '';
  try{
    const [risks, metrics] = await Promise.all([api('/api/risks?role=' + S.role), api('/api/metrics')]);
    S.risks = risks; S.metrics = metrics;
    renderMetrics(); renderMain();
  }catch(e){ $('#main').innerHTML = errBox(e.message, 'loadAll()'); }
}
function renderMetrics(){
  const m = S.metrics || {};
  const items = [
    ['Lines', m.lines], ['High risk (p ≥ 0.6)', m.high_risk],
    ['₹ at risk', m.rupees_at_risk != null ? inr(m.rupees_at_risk) : null],
    ['Precision: model / limit alarms', m.model_precision != null ? pct(m.model_precision) + ' / ' + pct(m.limit_precision) : null],
    ['Recall: model / limit alarms', m.model_recall != null ? pct(m.model_recall) + ' / ' + pct(m.limit_recall) : null]];
  $('#metrics').innerHTML = items.filter(i => i[1] != null).map(i => `<div class="metric"><b>${esc(i[1])}</b><span>${i[0]}</span></div>`).join('');
}
function headline(r){
  if(S.role === 'supervisor') return `<b>${Math.round(r.p*100)}%</b><small>${inr(r.rupees_at_risk)}</small>`;
  if(S.role === 'maintenance') return `<b>${esc(r.values.vib)} mm/s</b><small>${r.values.pm} d overdue</small>`;
  return `<b>${inr(r.rupees_at_risk)}</b><small>${Math.round(r.p*100)}% risk</small>`;
}
function signals(r){
  if(S.role !== 'maintenance') return '';
  return `<div class="sig">${MACHINE.map(k => `<span>${SHORT[k]} ${esc(r.values[k])}</span>`).join('')}<span>Notes ${esc(r.values.notes)}</span></div>`;
}
function renderMain(){
  if(S.view === 'log') return renderLog();
  const how = {manager:'Ranked by rupees at risk', supervisor:'Ranked by failure probability', maintenance:'Ranked by machine signals'}[S.role];
  if(!S.risks.length){ $('#main').innerHTML = '<div class="state">No lines to show.</div>'; return; }
  $('#main').innerHTML = `<p class="state" style="padding:0 0 8px;text-align:left">${how}</p>` + S.risks.map((r,i) => `
    <button class="row ${S.sel === r.id ? 'sel' : ''}" onclick="openLine('${esc(r.id)}')">
      <span class="rank">${i+1}</span>
      <span class="grow"><b>${esc(r.name)}</b> · ${esc(r.asset)}<small>${esc(r.order)}</small>${signals(r)}</span>
      <span class="pill ${tone(r.level)}" title="${label(r.level)}">${label(r.level)} ${Math.round(r.p*100)}%</span>
      <span class="num">${headline(r)}</span>
    </button>`).join('');
}

async function openLine(id){
  S.sel = id; renderMain();
  const d = $('#detail'); d.hidden = false; d.innerHTML = loading('Loading line…');
  try{ renderDetail(await api('/api/risks/' + encodeURIComponent(id) + '?role=' + S.role)); }
  catch(e){ d.innerHTML = errBox(e.message, `openLine('${esc(id)}')`); }
}
function closeDetail(){ S.sel = null; $('#detail').hidden = true; if(S.risks) renderMain(); }
function renderDetail(r){
  const maxC = Math.max(...r.drivers.map(d => Math.abs(d.contribution)), 1);
  const bars = r.drivers.map(d => `<div class="bar"><em>${esc(SHORT[d.key] || d.key)} ${esc(d.value)}</em><span class="track"><i class="${d.contribution < 0 ? 'neg' : ''}" style="width:${Math.abs(d.contribution)/maxC*100}%"></i></span></div>`).join('');
  const sliders = Object.keys(RANGE).map(k => `<label class="slider">${SHORT[k]}<input type="range" min="${RANGE[k][0]}" max="${RANGE[k][1]}" step="${RANGE[k][2]}" value="${r.values[k]}" data-k="${k}" title="${esc(LABEL[k])}"><output>${r.values[k]}</output></label>`).join('');
  $('#detail').innerHTML = `
    <div class="card">
      <button class="close" onclick="closeDetail()">Close</button>
      <h2>${esc(r.name)} <span class="pill ${tone(r.level)}">${label(r.level)} ${Math.round(r.p*100)}%</span></h2>
      <div>${esc(r.asset)} · ${esc(r.order)}</div>
      <div><b>${inr(r.rupees_at_risk)}</b> at risk · penalty ${inr(r.penalty)}</div>
      <h3>Why</h3><div>${esc(r.explanation || '')}</div>
      <h3>Drivers</h3>${bars}
      <h3>Notes</h3>${(r.note_log || []).map(n => `<div>${esc(n)}</div>`).join('') || '<div class="state" style="padding:4px;text-align:left">No notes.</div>'}
      <h3>Actions</h3>
      ${(r.actions || []).map(a => `<div class="action"><span>${esc(a.label)}<small style="color:var(--mute);display:block">Owner: ${esc(a.owner)} · ${inr(a.cost)}</small></span>
        <span><button class="close" style="float:none" onclick="previewAction('${esc(r.id)}','${esc(a.id)}',${r.p})">Preview</button>
        <button class="act" onclick="escalate('${esc(r.id)}','${esc(a.id)}',this)">Escalate</button></span></div>`).join('')}
      <h3>What if</h3>${sliders}
      <div id="simOut" class="state" style="text-align:left;padding:8px 0">Preview an action or move a slider.</div>
    </div>`;
  let t;
  document.querySelectorAll('#detail input[type=range]').forEach(inp => inp.addEventListener('input', () => {
    inp.nextElementSibling.textContent = inp.value;
    clearTimeout(t); t = setTimeout(() => simulateValues(r), 300);
  }));
}
async function runSim(body, p0){
  const out = $('#simOut'); if(!out) return;
  out.innerHTML = '<span class="spin"></span>Simulating…';
  try{
    const s = await api('/api/simulate', {method:'POST', body:JSON.stringify(body)});
    const lv = s.level || levelOf(s.p);
    out.innerHTML = `Simulated: <span class="pill ${tone(lv)}">${label(lv)} ${Math.round(s.p*100)}%</span> · <b>${inr(s.rupees_at_risk)}</b> at risk (was ${Math.round(p0*100)}%)`;
    if(body.action_id && s.values) document.querySelectorAll('#detail input[type=range]').forEach(i => { if(s.values[i.dataset.k] != null){ i.value = s.values[i.dataset.k]; i.nextElementSibling.textContent = i.value; } });
  }catch(e){ out.innerHTML = `<span style="color:var(--hi)">Simulation failed: ${esc(e.message)}</span>`; }
}
function simulateValues(r){
  const values = {}; document.querySelectorAll('#detail input[type=range]').forEach(i => values[i.dataset.k] = Number(i.value));
  runSim({line_id:r.id, values}, r.p);
}
const previewAction = (line_id, action_id, p0) => runSim({line_id, action_id}, p0);
async function escalate(line_id, action_id, btn){
  btn.disabled = true; btn.textContent = 'Sending…';
  try{ const e = await api('/api/escalations', {method:'POST', body:JSON.stringify({line_id, action_id})}); btn.textContent = 'Sent to ' + e.owner + ' ✓'; S.esc = null; }
  catch(e){ btn.disabled = false; btn.textContent = 'Retry'; alert('Escalation failed: ' + e.message); }
}

async function renderLog(){
  const m = $('#main'); m.innerHTML = loading('Loading escalations…');
  try{
    S.esc = await api('/api/escalations');
    const name = id => (S.risks.find(r => r.id === id) || {}).name || id;
    if(!S.esc.length){ m.innerHTML = '<div class="state">No escalations yet.</div>'; return; }
    m.innerHTML = `<div class="card" style="overflow-x:auto"><table><tr><th>#</th><th>Line</th><th>Action</th><th>Owner</th><th>Status</th></tr>${S.esc.map(e => `
      <tr><td>${esc(e.id)}</td><td>${esc(name(e.line_id))}</td><td>${esc(e.action_id)}</td><td>${esc(e.owner)}</td>
      <td><select onchange="setStatus(${Number(e.id)}, this.value, this)">${STATUSES.map(s => `<option ${s === e.status ? 'selected' : ''}>${s}</option>`).join('')}</select></td></tr>`).join('')}</table></div>`;
  }catch(e){ m.innerHTML = errBox(e.message, 'renderLog()'); }
}
async function setStatus(id, status, sel){
  sel.disabled = true;
  try{ await api('/api/escalations/' + id, {method:'PATCH', body:JSON.stringify({status})}); }
  catch(e){ alert('Update failed: ' + e.message); renderLog(); return; }
  sel.disabled = false;
}

/* ---- wiring ---- */
document.querySelectorAll('#roles button').forEach(b => b.onclick = () => {
  document.querySelectorAll('#roles button').forEach(x => x.classList.toggle('on', x === b));
  S.role = b.dataset.role; S.view = 'queue'; syncViews(); $('#detail').hidden = true; S.sel = null; loadAll();
});
document.querySelectorAll('#views button').forEach(b => b.onclick = () => { S.view = b.dataset.view; syncViews(); renderMain(); });
function syncViews(){ document.querySelectorAll('#views button').forEach(x => x.classList.toggle('on', x.dataset.view === S.view)); }
if(MOCK) $('#mockBadge').hidden = false;
loadAll();
