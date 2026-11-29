'use strict';
const $ = selector => document.querySelector(selector);
const icons = {
  home:'<path d="m3 10 9-7 9 7v10H3z"/><path d="M9 20v-6h6v6"/>',
  projects:'<path d="M3 7h7l2 2h9v11H3z"/><path d="M3 7V5h7l2 2h7"/>',
  layout:'<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 12h10V3m0 18v-5h8"/>',
  diagnostics:'<path d="M9 3h6m-5 0v7l-5 8a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-8V3M8 15h8"/>',
  settings:'<circle cx="12" cy="12" r="3"/><path d="M12 2v3m0 14v3M2 12h3m14 0h3M5 5l2 2m10 10 2 2M19 5l-2 2M7 17l-2 2"/><circle cx="12" cy="12" r="7"/>',
  plus:'<path d="M12 5v14M5 12h14"/>', arrow:'<path d="M4 12h15m-6-6 6 6-6 6"/>',
  back:'<path d="M20 12H5m6-6-6 6 6 6"/>', clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  alert:'<path d="M12 3 2 20h20L12 3zm0 6v5m0 2v1"/>',
  file:'<path d="M5 3h9l5 5v13H5zM14 3v6h5M8 13h8m-8 4h8"/>',
  zoom:'<circle cx="10" cy="10" r="6"/><path d="m14 14 6 6M7 10h6m-3-3v6"/>',
  minus:'<path d="M5 12h14"/>', fit:'<path d="M3 8V3h5m8 0h5v5m0 8v5h-5M8 21H3v-5"/>',
  rotate:'<path d="M4 11a8 8 0 1 1 2 7M4 5v6h6"/>',
  check:'<path d="m5 12 4 4L19 6"/>',
};
const icon = name => `<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.55" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${icons[name] || icons.file}</svg>`;
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const selected = (value, target) => value === target ? ' selected' : '';
const state = {
  projects: [], project: null, route:'home', key:'cedar', doc:0, page:1, step:0,
  zoom:1, rotation:0, draftStep:0, mode:'drawing', online:true, hideComplete:false, request:0, panel:'',
  language:localStorage.getItem('workbench-language') || 'en', theme:localStorage.getItem('workbench-theme') || 'system',
};
const nav = [['home','Home'],['projects','Projects'],['layout','Layout'],['diagnostics','Inspection'],['settings','Settings']];
const asset = (project, doc, page, size) => `/api/projects/${project}/documents/${doc}/${page}/render?size=${size}`;
const path = key => `/api/projects/${key}`;
const layoutURL = key => `#layout/${key}`;
let noticeTimer;
let jobTimer;
function notify(message){
  $('#notice').textContent = message;
  clearTimeout(noticeTimer);
  noticeTimer = setTimeout(() => { $('#notice').textContent = ''; }, 5000);
}
async function api(url, options){
  const response = await fetch(url, options);
  if (!response.ok) {
    const json = await response.json().catch(() => ({}));
    throw new Error(typeof json.detail === 'string' ? json.detail : `Request failed (${response.status})`);
  }
  return response.json();
}
const post = (url, data) => api(url,{method:'POST', ...(data ? {headers:{'Content-Type':'application/json'},body:JSON.stringify(data)} : {})});
const button = (label, action, glyph, klass='') => `<button class="btn ${klass}" type="button" data-action="${action}">${glyph ? icon(glyph) : ''}${label}</button>`;
const field = (name,label,extra='') => `<label class="field">${label}<input class="input" name="${name}" ${extra}></label>`;
const label = project => project.demo ? 'Practice project' : ({superseded:'Revision changed',running:'Analyzing',paused:'Paused'}[project.analysis] || 'Field release locked');
function setTheme(){
  document.documentElement.dataset.theme = state.theme;
}
function localSnapshot(){
  try { return JSON.parse(localStorage.getItem('workbench-practice') || 'null'); }
  catch { return null; }
}
async function navigate(){
  clearTimeout(jobTimer);
  const request = ++state.request;
  const [route,key] = location.hash.slice(1).split('/');
  state.route = nav.some(([name])=>name===route) ? route : 'home';
  const target = key && /^[a-f0-9]{32}$/.test(key) ? key : (key === 'cedar' ? key : localStorage.getItem('workbench-current') || 'cedar');
  if (target !== state.key){ Object.assign(state,{doc:0,page:1,step:0,draftStep:0,zoom:1,rotation:0,panel:''}); }
  state.key = target;
  try {
    const [projects,project] = await Promise.all([api('/api/projects'),api(path(target))]);
    if(request !== state.request) return;
    Object.assign(state,{projects,project,online:true});
    if(project.demo){
      localStorage.setItem('workbench-practice',JSON.stringify(project));
      if ('serviceWorker' in navigator) {
        navigator.serviceWorker.ready.then(async () => {
          const cache = await caches.open('workbench-practice-v1');
          const doc = project.documents[0];
          await Promise.all([300,1400,2600].map(size => {
            const url=asset(project.id,doc.id,1,size);
            return cache.match(url).then(hit=>hit || cache.add(url));
          }));
        }).catch(()=>{});
      }
    }
  } catch (error) {
    if(request !== state.request) return;
    if(error.message === 'Project not found' && target !== 'cedar'){
      localStorage.removeItem('workbench-current');
      if(location.hash !== '#layout/cedar') location.hash = '#layout/cedar';
      return;
    }
    const offline = localSnapshot();
    Object.assign(state,{projects:offline ? [offline] : [],project:offline,online:false,key:'cedar'});
  }
  if(state.project){
    const stepCount=state.project.proposal?.steps.length || 0;
    const next=state.project.proposal?.steps.findIndex(item=>!state.project.progress.some(log=>log.step===item.id));
    if(state.route==='layout' && !state.step && next>0 && next<stepCount) state.step=next;
  }
  render();
  if (state.online && state.route==='diagnostics' && state.project?.job?.state==='running'){
    jobTimer=setTimeout(navigate,700);
  }
}
function frame(contents){
  const active=nav.find(([id])=>id===state.route)?.[1] || 'Home';
  return `<div class="shell"><aside class="sidebar"><a class="brand" href="#home"><img src="/static/mark.svg" alt=""><span><b>Framing Layout Workbench</b><small>Local workspace</small></span></a>
    <div><div class="side-label">Workspace</div><nav class="side-nav" aria-label="Main navigation">${nav.map(([id,title])=>`<a class="nav-link nav-${id} ${id===state.route?'active':''}" href="#${id}${['layout','diagnostics'].includes(id)?'/'+state.key:''}" aria-label="${title}" ${id===state.route?'aria-current="page"':''}>${icon(id)}<span>${title}</span></a>`).join('')}</nav></div>
    <div class="side-bottom"><hr class="line"><div class="local"><span class="dot ${state.online?'':'off'}"></span><small>${state.online?'Local workspace':'Offline practice'}</small></div></div></aside>
    <div><header class="topbar"><div class="crumb"><span>Workspace</span><span aria-hidden="true">/</span><strong>${active}</strong></div><div class="top-actions"><span class="meta">${state.online?'On this device':'Offline'}</span><a href="#settings" class="avatar" aria-label="Settings">FW</a></div></header><main id="main" class="wrap">${contents}</main></div></div>`;
}
function heading(tag,title,description,actions=''){
  return `<div class="page-head"><div><div class="eyebrow">${tag}</div><h1>${title}</h1>${description?`<p>${description}</p>`:''}</div><div class="row">${actions}</div></div>`;
}
function rows(list){
  if(!list.length) return '<div class="empty muted">No projects found.</div>';
  return list.map(p=>`<div class="project-row"><div class="row">${icon('projects')}<div><a href="${layoutURL(p.id)}">${esc(p.name)}</a><p class="meta">${esc([p.building,p.level,p.job].filter(Boolean).join(' · ') || 'Project scope pending')}</p></div></div><span class="chip ${p.demo?'':'warning'}">${p.archived?'Archived':label(p)}</span></div>`).join('');
}
function home(){
  const p=state.project;
  const doc=p?.documents[0];
  return heading('Local workspace','Field layout workspace','Review drawings and work through control-first framing sequences.',button('New project','new','plus','primary')+`<a class="btn quiet" href="#projects">All projects</a>`) +
    (!p ? '<div class="card empty">Start the local server to open your workspace.</div>' : `<div class="grid-split">
    <section class="card hero">${doc?`<a href="${layoutURL(p.id)}" class="hero-preview"><img src="${asset(p.id,doc.id,1,1400)}" alt="${p.demo?'Fictional Cedar Studio floor plan':'Project drawing preview'}"><span class="chip">${icon('layout')} ${esc(doc.sheet || 'PAGE 01')}</span></a>`:''}
    <div class="hero-copy"><div><div class="eyebrow">Current project</div><h2>${esc(p.name)}</h2><p class="meta">${esc([p.building,p.level,label(p)].filter(Boolean).join(' · '))}</p></div><a class="btn primary" href="${layoutURL(p.id)}">Continue layout ${icon('arrow')}</a></div></section>
    <section class="card panel"><div class="row spread"><h2 class="section-title">Recent activity</h2>${icon('clock')}</div><div>${p.events.slice(0,5).map(e=>`<div class="activity"><b>${esc(e.event)}</b><span class="meta">${esc(e.created)} UTC</span></div>`).join('')}</div></section></div>
    <section class="stack" style="margin-top:22px"><div class="row spread"><h2 class="section-title">Project library</h2><a class="meta" href="#projects">View all ${icon('arrow')}</a></div><div class="card">${rows(state.projects.filter(p=>!p.archived).slice(0,5))}</div></section>`);
}
function projects(){
  return heading('Workspace','Projects','Drawings, revisions and practice work.',button('New project','new','plus','primary'))+
    `<div class="stack"><label class="field">Search projects<input id="project-search" class="input" type="search" placeholder="Project, building, level or job"></label><div class="card" id="project-list">${rows(state.projects)}</div></div>`;
}
function overlay(steps, index, completed, w, h){
  return `<svg class="overlay" viewBox="0 0 ${w} ${h}" aria-label="Fictional practice overlay">${steps.map((item,i)=>{
    const active=index===i, done=completed.has(item.id);
    if(done && state.hideComplete && !active) return '';
    const [x1,y1,x2,y2]=item.overlay.map((value,k)=>value*(k%2?h:w));
    let result=`<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" class="${active?'active':done?'completed':'upcoming'}" role="button" tabindex="0" aria-label="${esc(item.en)}" data-action="step:${i}"/>`;
    if(active){
      const angle=Math.atan2(y2-y1,x2-x1)*180/Math.PI;
      const x=(x1+x2)/2, y=(y1+y2)/2;
      result+=`<path d="M -8 -5 L 1 0 L -8 5" transform="translate(${x} ${y}) rotate(${angle})" fill="none" stroke="#127c76" stroke-width="2.6"/>`;
    }
    if(active) for(const [x,y,text] of [[x1,y1,item.hook],[x2,y2,item.destination]]){
      result+=`<circle cx="${x}" cy="${y}" r="5"/><rect x="${x-13}" y="${y+10}" width="26" height="20" rx="4"/><text x="${x}" y="${y+24}" text-anchor="middle">${esc(text)}</text>`;
    }
    return result;
  }).join('')}</svg>`;
}
function viewer(p,steps,done){
  const doc=p.documents[state.doc];
  if(!doc) return `<section class="card empty"><h2 class="section-title">No drawings yet</h2><p class="muted">Upload an architectural or structural PDF to inspect its pages.</p></section>`;
  const page=doc.inventory[state.page-1] || doc.inventory[0];
  const base=path(p.id)+'/documents/'+doc.id;
  const effectiveSize=state.zoom>1.5?2600:1400;
  const focused=p.demo && state.mode==='instruction';
  const active=steps[state.step]?.overlay;
  const cropped=Boolean(focused && state.online && active);
  const bounds=cropped ? [Math.min(active[0],active[2])-.12,Math.min(active[1],active[3])-.16,
                           Math.max(active[0],active[2])+.12,Math.max(active[1],active[3])+.16]
                           .map(value=>Math.max(0,Math.min(1,value))) : [0,0,1,1];
  const [left,top,right,bottom]=bounds;
  const crop=cropped ? '&crop='+bounds.map(value=>value.toFixed(6)).join(',') : '';
  const cropWidth=right-left, cropHeight=bottom-top;
  const source=asset(p.id,doc.id,page.page,effectiveSize)+(state.online?crop:'');
  const w=page.width, h=page.height;
  const ratio=w*cropWidth/(h*cropHeight);
  const fit=state.rotation%180 ? 'min(100cqh,100cqw * var(--sheet-ratio))' : 'min(100cqw,100cqh * var(--sheet-ratio))';
  const draft=p.draft?.steps[state.draftStep];
  const evidence=draft?.evidence.map(id=>p.draft.evidence.find(item=>item.id===id));
  const drawDraft=evidence?.length && evidence.every(item=>item?.document===doc.id && item.page===page.page && item.revision===doc.revision)
    && draft.overlay.every(value=>Number.isFinite(value)&&value>=0&&value<=1);
  let artwork=p.demo ? overlay(steps,state.step,done,w,h) : '';
  if(drawDraft){
    const [x1,y1,x2,y2]=draft.overlay.map((value,i)=>value*(i%2?h:w));
    artwork=`<svg class="overlay" viewBox="0 0 ${w} ${h}" aria-label="Unapproved layout draft"><line class="draft-line" x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}"/></svg>`;
  }
  const tools=[['minus','Zoom out','minus'],['plus','Zoom in','zoom'],['fit','Fit to page','fit'],['rotate','Rotate clockwise','rotate']];
  return `<section class="card viewer-card" aria-label="Drawing viewer"><div class="view-head"><div><h2>${esc(doc.sheet || page.printed_label || doc.name)} <span class="meta">/ ${esc(doc.revision)}</span></h2><span class="meta">${esc(doc.name)}</span></div><div class="row">${tools.map(([action,title,glyph])=>`<button class="icon-btn" data-action="${action}" aria-label="${title}" title="${title}">${icon(glyph)}</button>`).join('')}</div></div>
    <div class="viewport" id="viewport" tabindex="0" aria-label="Pan drawing with arrow keys or drag"><div class="plan" style="aspect-ratio:${w*cropWidth}/${h*cropHeight};--sheet-ratio:${ratio};--fit:${fit};--zoom:${state.zoom};--rotation:${state.rotation}deg"><img src="${source}" alt="${esc(doc.name)} page ${page.page}" draggable="false">${cropped?`<div style="position:absolute;left:${-left/cropWidth*100}%;top:${-top/cropHeight*100}%;width:${100/cropWidth}%;height:${100/cropHeight}%;pointer-events:none">${artwork}</div>`:artwork}</div></div>
    ${doc.pages>1?`<div class="thumbs">${doc.inventory.slice(Math.max(0,page.page-6),page.page+5).map(pg=>`<button class="thumb" aria-current="${pg.page===page.page}" data-action="page:${pg.page}"><img loading="lazy" src="${asset(p.id,doc.id,pg.page,120)}" alt=""><span>${pg.page}</span></button>`).join('')}</div>`:''}
    <div class="viewer-foot"><div class="row">${p.documents.length>1?`<select id="document-pick" class="input" aria-label="Drawing document">${p.documents.map((d,i)=>`<option value="${i}"${selected(i,state.doc)}>${esc(d.name)} · ${esc(d.revision)}</option>`).join('')}</select>`:''}
    ${doc.pages>1?`<label class="meta">Page <input aria-label="Page number" id="page-pick" class="input" type="number" min="1" max="${doc.pages}" value="${page.page}" style="width:65px"> / ${doc.pages}</label>`:`<span class="meta">Page ${page.page} / ${doc.pages}</span>`}</div>
    <div class="row"><span class="meta">${Math.round(state.zoom*100)}%</span>${state.online?button('Search','search','file','quiet'):''}${state.online?`<a class="btn quiet" href="${asset(p.id,doc.id,page.page,2600)}" download="blueprint-page-${page.page}.png">Save page image</a><a class="btn quiet" href="${base}/original">Original PDF</a>`:''}</div></div></section>`;
}
function stepPanel(p,steps,done){
  const s=steps[state.step];
  if(!s){
    const draft=p.draft?.steps[state.draftStep];
    const es=state.language==='es';
    return `<aside class="card panel stack"><h2 class="section-title">Field release locked</h2><p class="muted">A qualified reviewer must verify the source evidence and field control before release.</p>
      ${draft?`<div class="alert">${icon('alert')} Unapproved draft · Do not use for layout</div>
        <label class="field">Draft step<select id="draft-step" class="input">${p.draft.steps.map((item,i)=>`<option value="${i}"${selected(i,state.draftStep)}>${esc(item.id)} · ${esc(item[es?'es':'en'])}</option>`).join('')}</select></label>
        <p>${esc(draft[es?'es':'en'])}</p><p class="meta">${esc(draft.hook)} → ${esc(draft.destination)} · ${esc(draft.distance)} in · ${esc(draft.face)}</p>
        ${button(es?'English':'Español','language')}`:''}
      <a class="btn" href="#diagnostics/${p.id}">Inspect source evidence</a></aside>`;
  }
  const es=state.language==='es', blocked=!s.prerequisites.every(id=>done.has(id));
  const note=p.progress.find(x=>x.step===s.id);
  const checks=s[es?'check_es':'check_en'];
  return `<aside class="card panel stack step-card" lang="${es?'es':'en'}"><div class="row spread"><span class="eyebrow" style="margin:0">${es?'Paso':'Step'} ${String(state.step+1).padStart(2,'0')} / ${String(steps.length).padStart(2,'0')}</span><span class="chip">${es?'Práctica':'Practice'}</span></div>
    <div><h2>${esc(s[es?'es':'en'])}</h2><p class="meta">${esc(s.scope)} · A-101 / Rev 01</p></div>
    <p>${es?`Engancha la cinta en <b>${esc(s.hook)}</b>. Mide <b>${esc(s.formatted)}</b> en la dirección <b>${esc(s.direction)}</b> y marca <b>${esc(s.destination)}</b>.`:`Hook your tape at <b>${esc(s.hook)}</b>. Measure <b>${esc(s.formatted)}</b> in the <b>${esc(s.direction)}</b> direction and mark <b>${esc(s.destination)}</b>.`}</p>
    <div class="dimensions"><div><span class="meta">${es?'Enganche':'Hook point'}</span><b>${esc(s.hook)}</b></div><div><span class="meta">${es?'Distancia':'Distance'}</span><b>${esc(s.formatted)}</b></div></div>
    ${s.opposite_formatted?`<p>${es?'Traza la cara interior entre los puntos marcados.':'Snap the inside framing face between the marked endpoints.'}</p><p class="meta">${es?'Cara opuesta':'Opposite face'} · ${esc(s.opposite_formatted)}</p>`:''}
    ${s.kind==='control' && s.id==='S03'?`<p>${es?'Repite en diagonal de B a C. Ambas diagonales teóricas miden':'Repeat across B to C. Each theoretical diagonal measures'} <b>${esc(s.formatted)}</b>.</p>`:''}
    <details><summary>${es?'Verificación y evidencia':'Check and evidence'}</summary><p>${esc(checks)}</p><p><a href="#diagnostics/${p.id}">E1 · A-101</a></p></details>
    ${blocked?`<div class="alert">${icon('alert')} ${es?'Completa primero el paso anterior.':'Complete the preceding practice step first.'}</div>`:''}
    ${note?.note?`<p class="meta">${esc(note.note)}</p>`:''}
    ${note?.difference?`<p class="meta">${es?'Diferencia observada':'Observed difference'} · ${esc(note.difference)}</p>`:''}
    <button class="btn primary" data-action="${done.has(s.id)?'undo':'complete'}" ${blocked||!state.online?'disabled':''}>${icon('check')} ${done.has(s.id)?(es?'Deshacer':'Undo completion'):(es?'Registrar práctica':'Record practice')}</button>
    <div class="row spread"><button class="icon-btn" data-action="step:${state.step-1}" aria-label="Previous step" ${state.step===0?'disabled':''}>${icon('back')}</button><span class="meta">${done.size} / ${steps.length} ${es?'completados':'complete'}</span><button class="icon-btn" data-action="step:${state.step+1}" aria-label="Next step" ${state.step===steps.length-1?'disabled':''}>${icon('arrow')}</button></div><div class="track" role="progressbar" aria-label="Practice completion" aria-valuenow="${done.size}" aria-valuemin="0" aria-valuemax="${steps.length}"><span style="width:${done.size/steps.length*100}%"></span></div></aside>`;
}
function layout(){
  const p=state.project;
  if(!p) return heading('Workspace','Layout','Start the local server to open your drawings.');
  const steps=p.proposal?.steps || [], done=new Set(p.progress.map(x=>x.step));
  const controls=p.demo?`<div class="segmented" aria-label="Layout view"><button data-action="drawing" aria-pressed="${state.mode==='drawing'}">Blueprint</button><button data-action="instruction" aria-pressed="${state.mode==='instruction'}">Instructions</button></div>${button(state.language==='en'?'Español':'English','language')}`:(state.online?button('Add drawings','upload','plus','primary'):'');
  return heading('Layout workspace',esc(p.name),esc([p.building,p.level,p.demo?'Fictional training plan':label(p)].filter(Boolean).join(' · ')),controls)
    + `<div class="stack"><div class="alert">${icon('alert')} <span>${p.demo?(state.language==='es'?'Solo para práctica. Este plano ficticio no está autorizado para obra.':'Practice only. This fictional drawing is not approved for field use.'):'Field work is locked. No reviewed geometry or verified field control is available.'}</span></div>
    <div class="layout-grid ${state.mode}">${viewer(p,steps,done)}${stepPanel(p,steps,done)}</div>
    ${p.demo?`<section class="card panel stack"><div class="row spread"><h2 class="section-title">Practice sequence</h2><label class="row meta"><input id="hide-completed" type="checkbox" ${state.hideComplete?'checked':''}> Hide completed lines</label></div><ol class="steps">${steps.map((s,i)=>`<li><button class="step-item ${state.step===i?'active':''}" data-action="step:${i}" ${state.step===i?'aria-current="step"':''}><span class="step-num">${done.has(s.id)?'✓':i+1}</span><span>${esc(s[state.language==='es'?'es':'en'])}</span><span class="meta" style="margin-left:auto">${esc(s.kind)}</span></button></li>`).join('')}</ol></section>
    <section class="card panel stack"><div class="row spread"><h2 class="section-title">Project assistant</h2><span class="chip">Practice guide</span></div><p class="meta">Use prepared answers for the current fictional step. Live conversation requires an authorized ChatGPT plan connection.</p><div class="row">${button('Where do I start?','assistant:hook')}${button('Which direction?','assistant:direction')}${button('Which drawing?','assistant:evidence')}</div><p id="practice-answer" role="status"></p></section>`:''}</div>`;
}
function inspection(){
  const p=state.project;
  if(!p) return heading('Source tools','Inspection','Open a local project first.');
  const doc=p.documents[state.doc] || p.documents[0];
  const stage=p.job?.stage || 0;
  const s=p.proposal?.steps[state.step];
  return heading('Source tools','Inspection',esc(p.name),`<a class="btn" href="${layoutURL(p.id)}">${icon('back')} Layout</a>${state.online?`<a class="btn" href="${path(p.id)}/audit">Export audit</a>`:''}`)
    + `<div class="grid-split"><div class="stack"><section class="card panel stack"><h2 class="section-title">Drawing evidence</h2>${doc?`<p class="meta">${esc(doc.name)} · Rev ${esc(doc.revision)} · Page ${state.page}</p><p class="mono meta" style="overflow-wrap:anywhere">${esc(doc.sha256)}</p><div class="row">${button('Positioned text','inspect:text')}${button('Vector paths','inspect:vectors')}${button('Annotations','inspect:annotations')}${button('Scan OCR','inspect:ocr')}</div><pre id="evidence-output" hidden></pre>`:'<p class="muted">No documents uploaded.</p>'}</section>
    ${s?`<section class="card panel stack"><h2 class="section-title">Physical geometry</h2><p class="meta">Exact rational inches in the fictional control frame.</p><pre>${esc(JSON.stringify({step:s.id,start:s.start,end:s.end,distance:s.distance,prerequisites:s.prerequisites,evidence:s.evidence},null,2))}</pre></section>`:''}</div>
    <section class="card panel stack"><div class="row spread"><h2 class="section-title">Analysis checkpoints</h2><span class="chip ${p.demo?'':'warning'}">${esc(p.job?.state || (p.demo?'Idle':'No draft'))}</span></div>
    ${p.demo?`<p class="meta">Ten bounded mock stages · zero external requests</p><ol>${p.stages.map((item,i)=>`<li class="activity">${i<stage?'✓ ':''}${esc(item)}</li>`).join('')}</ol>${p.job?.state==='failed'?`<pre>${esc(p.job.alerts)}</pre>`:''}${state.online?(p.job?.state==='running'?button('Pause practice run','analysis:pause'):button(p.job?.state==='paused'?'Resume practice run':'Run practice analysis','analysis','arrow','primary')):''}`:(p.draft?`<p class="meta">Unapproved analysis. Do not use these draft measurements for field layout.</p><pre>${esc(JSON.stringify(p.draft,null,2))}</pre><h3>Review findings</h3><pre>${esc(p.job.alerts)}</pre>`:'<p class="muted">Run an authorized local ChatGPT investigation to add a draft.</p>')}</section></div>`;
}
function settings(){
  const p=state.project;
  return heading('Preferences','Settings','Manage the local workspace and display preferences.')+
    `<div class="grid-split"><div class="stack"><section class="card panel stack"><div class="row spread"><h2 class="section-title">ChatGPT connection</h2><span class="chip">Local authorization</span></div><p class="muted">Connect and verify an eligible ChatGPT plan from the local command line. Credentials stay on the device.</p></section>
    <section class="card panel stack"><h2 class="section-title">Appearance and language</h2><label class="field">Appearance<select class="input" id="theme"><option value="system"${selected('system',state.theme)}>System</option><option value="light"${selected('light',state.theme)}>Light</option><option value="dark"${selected('dark',state.theme)}>Dark</option></select></label><label class="field">Crew language<select class="input" id="language"><option value="en"${selected('en',state.language)}>English</option><option value="es"${selected('es',state.language)}>Español</option></select></label></section></div>
    <section class="card panel stack"><h2 class="section-title">Local storage</h2><p class="muted">Original documents stay in the loopback workspace. Offline browser access is limited to cached fictional practice.</p>${p?`<p class="meta">Current project · ${esc(p.name)}</p><div class="row"><a class="btn" href="#diagnostics/${p.id}">Inspection</a>${state.online && !p.demo?button(p.archived?'Restore':'Archive','archive')+button('Delete project','delete'):''}</div>`:''}<p class="meta">Version 0.1.0</p></section></div>`;
}
function render(){
  const views={home,projects,layout,diagnostics:inspection,settings};
  const root=$('#app');
  const active=document.activeElement;
  const action=root.contains(active) ? active.dataset.action : null;
  root.innerHTML=frame(views[state.route]());
  root.setAttribute('aria-busy','false');
  if(action){
    [...root.querySelectorAll('button[data-action]')].find(button=>button.dataset.action===action && !button.disabled)?.focus({preventScroll:true});
  }
  const vp=$('#viewport');
  if(vp){
    vp.addEventListener('pointerdown',event=>{
      if(event.pointerType!=='mouse'||event.target.closest('[data-action]')) return;
      const {clientX:x,clientY:y,pointerId}=event;
      const {scrollLeft:left,scrollTop:top}=vp;
      vp.setPointerCapture(pointerId);
      vp.onpointermove=move=>{vp.scrollLeft=left+x-move.clientX;vp.scrollTop=top+y-move.clientY;};
      vp.onpointerup=vp.onpointercancel=()=>{vp.onpointermove=null;};
    });
    const touches=new Map();
    let initial=0;
    vp.addEventListener('pointerdown',event=>{
      if(event.pointerType!=='touch') return;
      touches.set(event.pointerId,[event.clientX,event.clientY]);
      if(touches.size===2){
        const [a,b]=[...touches.values()];
        initial=Math.hypot(a[0]-b[0],a[1]-b[1]);
      }
    });
    vp.addEventListener('pointermove',event=>{
      if(!touches.has(event.pointerId)) return;
      touches.set(event.pointerId,[event.clientX,event.clientY]);
      if(touches.size!==2||initial===0) return;
      const [a,b]=[...touches.values()];
      const ratio=Math.hypot(a[0]-b[0],a[1]-b[1])/initial;
      $('.plan').style.setProperty('--zoom',Math.min(4,Math.max(1,state.zoom*ratio)));
      vp.dataset.pinch=ratio;
    });
    const finish=event=>{
      touches.delete(event.pointerId);
      if(initial && vp.dataset.pinch){
        state.zoom=Math.min(4,Math.max(1,state.zoom*Number(vp.dataset.pinch)));
        render();
      }
      initial=0;
    };
    vp.addEventListener('pointerup',finish);
    vp.addEventListener('pointercancel',finish);
  }
}
function modal(title,body,submit,handler){
  const el=$('#modal');
  el.innerHTML=`<div class="dialog-content"><h2 id="dialog-title">${title}</h2><form class="fields">${body}<p class="meta" role="alert" hidden></p><div class="row"><button class="btn primary" type="submit">${submit}</button><button class="btn" type="button" data-action="close">Cancel</button></div></form></div>`;
  if(!el.open) el.showModal();
  el.querySelector('form').addEventListener('submit',async event=>{
    event.preventDefault();
    const form=event.currentTarget, submitter=event.submitter, error=form.querySelector('[role=alert]');
    const formData=new FormData(form);
    submitter.disabled=true;
    error.hidden=true;
    try { await handler(formData,form); }
    catch (failure) { error.textContent=failure.message; error.hidden=false; }
    finally { submitter.disabled=false; }
  });
}
function close(){ $('#modal').close(); }
function goProject(key){
  localStorage.setItem('workbench-current',key);
  const hash=layoutURL(key);
  if(location.hash===hash) return navigate();
  location.hash=hash;
}
async function act(action){
  const p=state.project, s=p?.proposal?.steps[state.step];
  if(action==='close') return close();
  if(action==='new'){
    if(!state.online) return notify('Open the local server to create a project.');
    return modal('New project',field('name','Project name','required maxlength="100"')+field('building','Building')+field('level','Level')+field('job','Job number')+field('location','Location'),'Create project',async data=>{
      const result=await post('/api/projects',Object.fromEntries(data));
      close();
      goProject(result.id);
    });
  }
  if(!p) return;
  if(action==='upload'){
    return modal('Add drawings','<label class="field">PDF files<input class="input" type="file" name="file" accept=".pdf,application/pdf" multiple required></label>'+field('revision','Revision or date','maxlength="80"')+field('discipline','Discipline','maxlength="80"')+field('sheet','Sheet ID, if one sheet','maxlength="80"'),'Import PDFs',async data=>{
      for(const file of data.getAll('file')){
        const upload=new FormData();
        upload.set('file',file);
        for(const key of ['revision','discipline','sheet']) if(data.get(key)) upload.set(key,data.get(key));
        await api(path(p.id)+'/documents',{method:'POST',body:upload});
      }
      close();
      await navigate();
      notify('Original PDFs saved locally.');
    });
  }
  if(action==='delete'){
    return modal('Delete project?','<p>This removes local originals and project history. Export the audit and save originals first if you need a copy.</p>'+field('confirm','Type the project name to confirm','required'),'Delete project',async data=>{
      if(data.get('confirm')!==p.name) throw new Error('Enter the project name exactly.');
      await api(path(p.id),{method:'DELETE'});
      close();
      goProject('cedar');
    });
  }
  if(action==='archive'){
    await post(path(p.id)+'/archive?archived='+!p.archived);
    return navigate();
  }
  if(action==='analysis' || action==='analysis:pause'){
    const command=action==='analysis:pause'?'pause':p.job?.state==='paused'?'resume':'start';
    await post(path(p.id)+'/analysis?action='+command);
    return navigate();
  }
  if(action.startsWith('step:')){
    const index=Number(action.split(':')[1]);
    if(p.proposal?.steps[index]){
      state.step=index;
      render();
      $('.step-item.active')?.focus({preventScroll:true});
    }
    return;
  }
  if(action.startsWith('page:')){
    state.page=Number(action.split(':')[1]);
    state.zoom=1;
    return render();
  }
  if(action==='undo' || action==='complete'){
    if(!s) return;
    const stepURL=path(p.id)+'/steps/'+s.id;
    if(action==='undo'){
      await post(stepURL,{complete:false});
      await navigate();
      return notify('Practice completion undone. Dependent steps were reset.');
    }
    return modal('Record practice',field('observed','Observed inches (optional)','placeholder="Example: 480 or 11/2"')+field('note','Practice note','maxlength="500"'),'Save practice step',async data=>{
      const observed=data.get('observed').trim();
      if(observed&&!/^\d{1,12}(\/[1-9]\d{0,8})?$/.test(observed)) throw new Error('Use whole inches or an exact fraction such as 11/2.');
      await post(stepURL,{complete:true,note:data.get('note'),observed:observed||null});
      close();
      if(state.step<p.proposal.steps.length-1) state.step+=1;
      await navigate();
    });
  }
  if(action.startsWith('assistant:') && s){
    const es=state.language==='es', topic=action.split(':')[1];
    $('#practice-answer').textContent={
      hook:es?`Para este paso de práctica, engancha en ${s.hook}.`:`For this practice step, hook onto ${s.hook}.`,
      direction:es?`Mide ${s.formatted} en la dirección ${s.direction} hacia ${s.destination}.`:`Measure ${s.formatted} in the ${s.direction} direction toward ${s.destination}.`,
      evidence:'E1 · A-101 / 01 · Cedar Studio',
    }[topic];
    return;
  }
  const doc=p.documents[state.doc];
  const url=doc ? path(p.id)+'/documents/'+doc.id+'/'+state.page : '';
  if(action.startsWith('inspect:') && doc){
    const out=$('#evidence-output');
    out.hidden=false;
    out.textContent='Extracting source evidence…';
    try { out.textContent=JSON.stringify(await api(url+'/'+action.split(':')[1]),null,2); }
    catch (error){out.textContent=error.message;}
    return;
  }
  if(action==='search' && doc){
    return modal('Search drawing text',field('query','Search native text on the first 50 pages','required maxlength="140"')+'<div id="search-results"></div>','Search',async data=>{
      const response=await api(url+'/search?q='+encodeURIComponent(data.get('query')));
      $('#search-results').innerHTML=response.result.length?response.result.map(result=>`<div class="activity">${button('Page '+result.page,'search-page:'+result.page)} <span class="meta">${esc(result.snippet)}</span></div>`).join(''):'<p class="muted">No native text matches found.</p>';
    });
  }
  if(action.startsWith('search-page:')){ close(); return act('page:'+action.split(':')[1]); }
  if(action==='language'){
    state.language=state.language==='en'?'es':'en';
    localStorage.setItem('workbench-language',state.language);
  }
  if(['drawing','instruction'].includes(action)) Object.assign(state,{mode:action,zoom:1,rotation:0});
  if(action==='plus') state.zoom=Math.min(4,state.zoom+.25);
  if(action==='minus') state.zoom=Math.max(1,state.zoom-.25);
  if(action==='fit') Object.assign(state,{zoom:1,rotation:0});
  if(action==='rotate') state.rotation=(state.rotation+90)%360;
  render();
}
document.addEventListener('click',event=>{
  const target=event.target.closest('[data-action]');
  if(target&&!target.disabled) act(target.dataset.action).catch(error=>notify(error.message));
  const link=event.target.closest('a[href^="#layout/"]');
  if(link) localStorage.setItem('workbench-current',link.hash.split('/')[1]);
});
document.addEventListener('keydown',event=>{
  if(event.target.matches('line[data-action]') && ['Enter',' '].includes(event.key)){
    event.preventDefault();
    act(event.target.dataset.action).catch(error=>notify(error.message));
  }
});
document.addEventListener('input',event=>{
  if(event.target.id!=='project-search') return;
  const query=event.target.value.trim().toLowerCase();
  $('#project-list').innerHTML=rows(state.projects.filter(p=>[p.name,p.building,p.level,p.job].some(value=>value.toLowerCase().includes(query))));
});
document.addEventListener('change',event=>{
  const {id,value,checked}=event.target;
  if(id==='theme'||id==='language'){
    state[id]=value;
    localStorage.setItem('workbench-'+id,value);
    setTheme();
  }
  if(id==='document-pick') Object.assign(state,{doc:Number(value),page:1,zoom:1,rotation:0});
  if(id==='page-pick') state.page=Math.max(1,Math.min(state.project.documents[state.doc].pages,Math.floor(Number(value)||1)));
  if(id==='hide-completed') state.hideComplete=checked;
  if(id==='draft-step'){
    state.draftStep=Number(value);
    const draft=state.project.draft;
    const source=draft.evidence.find(item=>draft.steps[state.draftStep].evidence.includes(item.id));
    const doc=state.project.documents.findIndex(item=>item.id===source?.document);
    if(doc>=0) Object.assign(state,{doc,page:source.page,zoom:1,rotation:0});
  }
  if(['document-pick','page-pick','hide-completed','draft-step'].includes(id)) render();
});
window.addEventListener('hashchange',navigate);
window.addEventListener('online',navigate);
window.addEventListener('offline',navigate);
setTheme();
if('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(()=>{});
navigate();
