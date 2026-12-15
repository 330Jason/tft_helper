import { buildIndex, scoreComps, traitCounts, craftable, compTitle } from './engine.js';

const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const KEY = 'tft-helper-state-v1';
const MAX_AUGS = 4;
const STARS = ['', '★', '★★', '★★★'];
const ROLE = { carry: '主C', tank: '坦克', core: '' };
const STATUS = { have: '已有', build: '可合成', half: '差1件', missing: '缺' };

let idx, meta, comps;
let ui = { tab: 'units', q: '', cost: 0, trait: null, iq: '', aq: '', showAll: false, open: new Set() };
let state = { units: {}, items: {}, augs: [], stage: 3 };

// ---------------------------------------------------------------- boot
async function load() {
  try {
    meta = await (await fetch('data/meta.json', { cache: 'no-store' })).json();
    const v = encodeURIComponent(meta.builtAt || Date.now());
    const [game, compsData] = await Promise.all([
      fetch('data/game.json?v=' + v).then(r => r.json()),
      fetch('data/comps.json?v=' + v).then(r => r.json()),
    ]);
    comps = compsData;
    idx = buildIndex(game, compsData);
  } catch (e) {
    $('#view').innerHTML = '<p class="empty">資料載入失敗，請重新整理頁面。</p>';
    $('#dataline').textContent = '資料載入失敗';
    return;
  }
  restore();
  const d = (meta.builtAt || '').slice(5, 10).replace('-', '/');
  $('#dataline').textContent = `Set ${meta.set.number}・${meta.set.name}・資料 ${d} 更新`;
  bind();
  render();
}

function restore() {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) || 'null');
    if (s && s.set === meta.set.number) {
      state = { units: s.units || {}, items: s.items || {}, augs: s.augs || [], stage: s.stage || 3 };
      ui.tab = s.tab || 'units';
      // drop anything that no longer exists after a patch
      for (const id of Object.keys(state.units)) if (!idx.unit.has(id)) delete state.units[id];
      for (const id of Object.keys(state.items)) if (!idx.item.has(id)) delete state.items[id];
      state.augs = state.augs.filter(id => idx.aug.has(id));
    }
  } catch { /* private mode etc. */ }
}

function save() {
  try { localStorage.setItem(KEY, JSON.stringify({ ...state, tab: ui.tab, set: meta.set.number })); } catch { }
}

// ---------------------------------------------------------------- small views
function pic(src, label, cls = '') {
  const fb = esc((label || '?').slice(0, 1));
  return `<span class="pic ${cls}">${src ? `<img src="${esc(src)}" alt="" loading="lazy" onerror="this.parentNode.classList.add('broken');this.remove()">` : ''}<span class="fb">${fb}</span></span>`;
}
const unitPic = (u, extra = '') => pic(u.icon, u.name, 'c' + u.cost + ' ' + extra);
const itemPic = it => pic(it?.icon, it?.name || '?');
const lvColor = (lv, n) => (lv >= n && n > 1 ? 'var(--c5)' : lv >= n - 1 && n > 2 ? 'var(--c4)' : lv >= 2 ? 'var(--c3)' : 'var(--c2)');

// ---------------------------------------------------------------- tab: units
function viewUnits() {
  const mine = Object.entries(state.units).map(([id, star]) => ({ u: idx.unit.get(id), star })).filter(x => x.u)
    .sort((a, b) => b.u.cost - a.u.cost);
  const tc = traitCounts(state, idx);
  const traitFilter = ui.trait ? idx.trait.get(ui.trait) : null;
  const costs = [...new Set(idx.game.units.map(u => Math.min(u.cost, 7)))].sort((a, b) => a - b);
  return `
  <h2>我的棋子 <small>${mine.length} 隻・點星星切換星級</small></h2>
  <div class="board">${mine.map(({ u, star }) => `
    <div class="mine">${unitPic(u)}<div class="nm">${esc(u.name)}</div>
      <button type="button" class="star" data-star="${esc(u.id)}" aria-label="${esc(u.name)} ${star} 星，點擊切換">${STARS[star]}</button>
      <button type="button" class="x" data-unit="${esc(u.id)}" aria-label="移除 ${esc(u.name)}">×</button></div>`).join('')}</div>
  ${tc.length ? `<h2>羈絆 <small>點羈絆可篩選棋子</small></h2>
  <div class="traits">${tc.map(t => `<button type="button" class="tr${t.active ? ' on' : ''}" style="--lv:${lvColor(t.level, t.levels)}" data-trait="${esc(t.trait.id)}" aria-pressed="${ui.trait === t.trait.id}">
    ${t.trait.icon ? `<img src="${esc(t.trait.icon)}" alt="" loading="lazy" onerror="this.remove()">` : ''}${esc(t.trait.name)} <b>${t.count}${t.next ? '/' + t.next : ''}</b></button>`).join('')}</div>` : ''}
  <h2>選棋子 ${traitFilter ? `<small>篩選：${esc(traitFilter.name)}</small>` : ''}</h2>
  <input class="search" id="q" type="search" placeholder="搜尋角色或羈絆" value="${esc(ui.q)}" autocomplete="off">
  <div class="chips">
    <button type="button" class="chip" data-cost="0" aria-pressed="${!ui.cost}">全部</button>
    ${costs.map(c => `<button type="button" class="chip" data-cost="${c}" aria-pressed="${ui.cost === c}">${c} 費</button>`).join('')}
    ${ui.trait ? `<button type="button" class="chip" data-clear-trait aria-pressed="true">${esc(traitFilter?.name)} ×</button>` : ''}
  </div>
  <div id="results">${unitsResults()}</div>`;
}
function unitsResults() {
  const q = ui.q.trim().toLowerCase();
  const list = idx.game.units.filter(u =>
    (!ui.cost || u.cost === ui.cost || (ui.cost === 7 && u.cost >= 6)) &&
    (!ui.trait || u.traits.includes(ui.trait)) &&
    (!q || u.name.toLowerCase().includes(q) || u.en.toLowerCase().includes(q) ||
      u.traits.some(t => idx.trait.get(t)?.name.toLowerCase().includes(q))));
  let lastCost = null;
  const cells = list.map(u => {
    let h = '';
    if (!ui.cost && u.cost !== lastCost) { lastCost = u.cost; h = `<div class="cost-h c${u.cost}">${u.cost} 費</div>`; }
    const s = state.units[u.id];
    return h + `<button type="button" class="cell${s ? ' sel' : ''}" data-unit="${esc(u.id)}" aria-pressed="${!!s}">
      ${s ? `<span class="badge">${s}★</span>` : ''}${unitPic(u)}<div class="nm">${esc(u.name)}</div></button>`;
  }).join('');
  return `<div class="grid">${cells || '<p class="empty">找不到符合的角色</p>'}</div>`;
}

// ---------------------------------------------------------------- tab: items
function itemCell(it) {
  const n = state.items[it.id] || 0;
  return `<div class="cell icell${n ? ' sel' : ''}">
    <button type="button" class="cell" style="padding:0;width:100%" data-add-item="${esc(it.id)}" aria-label="加入 ${esc(it.name)}">
      ${itemPic(it)}<div class="nm">${esc(it.name)}</div></button>
    ${n ? `<span class="badge">${n}</span><button type="button" class="minus" data-sub-item="${esc(it.id)}" aria-label="減少 ${esc(it.name)}">−</button>` : ''}
  </div>`;
}
function viewItems() {
  return `<input class="search" id="iq" type="search" placeholder="搜尋裝備" value="${esc(ui.iq)}" autocomplete="off">
  <div id="results">${itemsResults()}</div>`;
}
function itemsResults() {
  const q = ui.iq.trim().toLowerCase();
  const match = it => !q || it.name.toLowerCase().includes(q) || it.en.toLowerCase().includes(q);
  const of = kind => idx.game.items.filter(i => i.kind === kind && match(i));
  const cr = craftable(state, idx);
  const wantedBy = new Map();
  const top = scoreComps(state, idx).slice(0, 3);
  for (const r of top) for (const u of r.comp.units) for (const it of u.items || []) {
    if (!wantedBy.has(it)) wantedBy.set(it, idx.unit.get(u.id)?.name);
  }
  cr.sort((a, b) => wantedBy.has(b.id) - wantedBy.has(a.id));
  const section = (title, kind) => {
    const arr = of(kind);
    if (!arr.length) return '';
    return `<details class="more" data-sec="${kind}"${ui.open.has(kind) || q ? ' open' : ''}><summary>${title} <small>${arr.length}</small></summary><div class="grid">${arr.map(itemCell).join('')}</div></details>`;
  };
  return `
  <h2>散件 <small>點一下 +1</small></h2>
  <div class="grid">${of('component').map(itemCell).join('')}</div>
  ${cr.length ? `<h2>可以合成 <small>推薦陣容需要的排前面</small></h2>
  <div class="craft">${cr.slice(0, 12).map(it => `<div class="crow">${itemPic(it)}
    <div class="txt">${esc(it.name)}${wantedBy.has(it.id) ? `<small>適合給 ${esc(wantedBy.get(it.id))}</small>` : ''}</div>
    <div class="from">${it.recipe.map(c => itemPic(idx.item.get(c))).join('+')}</div>
    <button type="button" data-craft="${esc(it.id)}">合成</button></div>`).join('')}</div>` : ''}
  <h2>成裝</h2>
  <div class="grid">${of('completed').map(itemCell).join('')}</div>
  ${section('紋章', 'emblem')}
  ${section('聖光裝備', 'radiant')}
  ${section('神器（奧恩）', 'artifact')}
  ${section('其他道具', 'special')}`;
}

// ---------------------------------------------------------------- tab: augments
function viewAugs() {
  const q = ui.aq.trim().toLowerCase();
  const sel = state.augs.map(id => idx.aug.get(id)).filter(Boolean);
  const row = augRow;
  return `
  <h2>我選的增幅 <small>${sel.length}/${MAX_AUGS}・點一下取消</small></h2>
  <div class="alist">${sel.map(a => row(a, true)).join('') || '<p class="hint">還沒選。羈絆類增幅（紋章、之心、之冠）會直接影響推薦。</p>'}</div>
  <h2>全部增幅</h2>
  <input class="search" id="aq" type="search" placeholder="搜尋增幅名稱或效果" value="${esc(ui.aq)}" autocomplete="off">
  <div id="results">${augsResults()}</div>`;
}
function augRow(a, on) {
  const tags = (a.traits || []).map(t => idx.trait.get(t)?.name).filter(Boolean);
  return `<button type="button" class="arow${on ? ' sel' : ''}" data-aug="${esc(a.id)}" aria-pressed="${on}">
    ${pic(a.icon, a.name)}<span><b>${esc(a.name)}${tags.map(t => `<span class="tag">${esc(t)}</span>`).join('')}</b><p>${esc(a.desc)}</p></span></button>`;
}
function augsResults() {
  const q = ui.aq.trim().toLowerCase();
  const rest = idx.game.augments.filter(a => !state.augs.includes(a.id) &&
    (!q || a.name.toLowerCase().includes(q) || a.en.toLowerCase().includes(q) || (a.desc || '').toLowerCase().includes(q)));
  return `<div class="alist" style="margin-top:10px">${rest.slice(0, q ? 80 : 60).map(a => augRow(a, false)).join('') || '<p class="empty">找不到符合的增幅</p>'}</div>
  ${!q && rest.length > 60 ? `<p class="hint">還有 ${rest.length - 60} 個，用搜尋找找看。</p>` : ''}`;
}

// ---------------------------------------------------------------- tab: recommendations
function reasons(r) {
  const out = [];
  const nm = id => esc(idx.unit.get(id)?.name);
  const iname = id => esc(idx.item.get(id)?.name);
  const ownedKey = r.owned.filter(u => u.role !== 'core');
  if (ownedKey.length) out.push(`已有${ownedKey.map(u => `${ROLE[u.role]}${nm(u.id)}${state.units[u.id] > 1 ? `（${state.units[u.id]}★）` : ''}`).join('、')}`);
  const coreOwned = r.owned.filter(u => u.role === 'core').length;
  if (coreOwned) out.push(`另有 ${coreOwned} 隻陣容內的棋子`);
  if (r.missingKey.length) out.push(`<span class="warn">還缺：${r.missingKey.map(u => `${ROLE[u.role]}${nm(u.id)}（${idx.unit.get(u.id)?.cost}費）`).join('、')}</span>`);
  const w = r.plan.wanted;
  const have = w.filter(x => x.status === 'have').length, build = w.filter(x => x.status === 'build').length;
  if (have || build) out.push(`裝備：${have ? `已有 ${have} 件` : ''}${have && build ? '、' : ''}${build ? `可直接合成 ${build} 件` : ''}對得上`);
  const half = w.filter(x => x.status === 'half');
  if (half.length) out.push(`再拿 ${[...new Set(half.map(x => iname(x.need)))].join('、')} 就能做出 ${half.map(x => iname(x.item)).join('、')}`);
  if (r.plan.unusedCompleted.length) out.push(`<span class="warn">用不到的成裝：${r.plan.unusedCompleted.map(x => iname(x.id)).join('、')}</span>`);
  if (r.augHits.length) out.push(`增幅「${r.augHits.map(a => esc(a.name)).join('」「')}」跟這套很搭`);
  if (r.augMisses.length) out.push(`<span class="warn">增幅「${r.augMisses.map(a => esc(a.name)).join('」「')}」是其他羈絆的</span>`);
  const c = r.comp;
  if (c.avgPlace) out.push(`版本表現：平均第 ${c.avgPlace.toFixed(2)} 名${c.games ? `（${c.games} 場）` : ''}`);
  return out;
}

function card(r, i) {
  const c = r.comp, t = compTitle(c, idx);
  const bar = (label, v) => `<div class="bar${v === null ? ' na' : ''}">${label}${v === null ? '・—' : ''}<i style="--w:${Math.round((v || 0) * 100)}%"></i></div>`;
  const plans = c.units.filter(u => u.role !== 'core' && (u.items || []).length).map(u => {
    const un = idx.unit.get(u.id);
    const ws = r.plan.wanted.filter(w => w.unit === u.id);
    return `<div class="prow">${unitPic(un, state.units[u.id] ? '' : 'miss')}
      <div class="who">${esc(un.name)}<small>${ROLE[u.role]}</small></div>
      <div class="its">${ws.map(w => `<div class="it ${w.status}">${itemPic(idx.item.get(w.item))}<em>${STATUS[w.status]}</em></div>`).join('')}</div></div>`;
  }).join('');
  return `<article class="card${i === 0 ? ' first' : ''}">
    <div class="chead"><div class="tier t${esc(c.tier || '')}">${esc(c.tier || '–')}</div>
      <div class="ctitle"><b>${esc(t.trait)} ${esc(t.carries)}</b><small>${[c.style, (c.traits || []).slice(1).map(x => idx.trait.get(x)?.name).join('・')].filter(Boolean).map(esc).join('｜')}</small></div>
      <div class="score"><b>${r.score}</b><small>契合度</small></div></div>
    <div class="bars">${bar('棋子', r.parts.unit)}${bar('裝備', r.parts.item)}${bar('增幅', r.parts.aug)}${bar('強度', r.parts.strength)}</div>
    <div class="units">${c.units.map(u => { const un = idx.unit.get(u.id); return `<div class="unit${state.units[u.id] ? '' : ' miss'}">${unitPic(un)}<div class="nm">${esc(un.name)}</div><div class="role">${ROLE[u.role]}</div></div>`; }).join('')}</div>
    ${plans ? `<div class="plan">${plans}</div>` : ''}
    <ul class="why">${reasons(r).map(x => `<li>${x}</li>`).join('')}</ul>
  </article>`;
}

function viewRecs() {
  const res = scoreComps(state, idx);
  const nU = Object.keys(state.units).length;
  const nI = Object.values(state.items).reduce((a, b) => a + b, 0);
  const shown = ui.showAll ? res : res.slice(0, 6);
  const empty = !nU && !nI && !state.augs.length;
  const src = meta.compSource === 'riot'
    ? `陣容資料：Riot API 高分段對局自動統計（${esc(meta.compGames || '')} 個陣容樣本，遊戲版本 ${esc(meta.compPatch || '')}）`
    : `陣容資料：${esc(meta.compPatch || '')} 版本初始陣容庫（來源 ${esc(meta.compNote || '')}）。接上 Riot API 後會改成每天自動統計。`;
  return `
  <div class="summary">${empty ? '還沒輸入任何東西，下面先照版本強度排序。到「棋子」「裝備」「增幅」勾選你目前的狀況，推薦會跟著變。'
      : `依你的 <b>${nU}</b> 隻棋子、<b>${nI}</b> 件裝備、<b>${state.augs.length}</b> 個增幅，階段 <b>${state.stage === 5 ? '5+' : state.stage}</b> 計算。`}</div>
  ${shown.map(card).join('')}
  ${res.length > shown.length ? `<button type="button" class="more-btn" data-show-all>顯示全部 ${res.length} 套陣容</button>` : ''}
  <div class="foot">${src}<br>遊戲資料：CommunityDragon，每天自動更新（Set ${esc(meta.set.number)}，${esc(meta.builtAt)}）。<br>
  契合度 = 棋子重疊、裝備能否合成、增幅搭配、版本強度的加權分數；越前期越看裝備，越後期越看棋子。<br>
  聯盟戰棋小幫手 isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc.</div>`;
}

// ---------------------------------------------------------------- render
function render() {
  const views = { units: viewUnits, items: viewItems, augs: viewAugs, recs: viewRecs };
  $('#view').innerHTML = views[ui.tab]();
  for (const b of document.querySelectorAll('#tabs button')) b.setAttribute('aria-current', b.dataset.tab === ui.tab ? 'page' : 'false');
  for (const b of document.querySelectorAll('#stage button')) b.setAttribute('aria-pressed', String(+b.dataset.s === state.stage));
  const nI = Object.values(state.items).reduce((a, b) => a + b, 0);
  $('#n-units').textContent = Object.keys(state.units).length || '';
  $('#n-items').textContent = nI || '';
  $('#n-augs').textContent = state.augs.length || '';
  const peek = $('#peek');
  const hasInput = Object.keys(state.units).length || nI || state.augs.length;
  if (ui.tab !== 'recs' && hasInput) {
    const top = scoreComps(state, idx)[0];
    if (top) {
      const t = compTitle(top.comp, idx);
      peek.innerHTML = `<span>目前最適合：${esc(t.trait)} ${esc(t.carries)}</span><b>${top.score}</b>`;
      peek.hidden = false;
    }
  } else peek.hidden = true;
  save();
}

function setTab(t) { ui.tab = t; ui.showAll = false; render(); window.scrollTo(0, 0); }

function bind() {
  $('#tabs').addEventListener('click', e => { const b = e.target.closest('button[data-tab]'); if (b) setTab(b.dataset.tab); });
  $('#peek').addEventListener('click', () => setTab('recs'));
  $('#stage').addEventListener('click', e => { const b = e.target.closest('button[data-s]'); if (b) { state.stage = +b.dataset.s; render(); } });
  let armed = null;
  $('#reset').addEventListener('click', e => {
    const b = e.currentTarget;
    if (!armed) {
      b.textContent = '確定清空？'; b.classList.add('armed');
      armed = setTimeout(() => { armed = null; b.textContent = '新的一局'; b.classList.remove('armed'); }, 3000);
      return;
    }
    clearTimeout(armed); armed = null; b.textContent = '新的一局'; b.classList.remove('armed');
    state = { units: {}, items: {}, augs: [], stage: 2 };
    ui = { ...ui, q: '', iq: '', aq: '', trait: null, cost: 0, tab: 'units' };
    render();
  });

  const view = $('#view');
  view.addEventListener('input', e => {
    if (e.target.id === 'q') ui.q = e.target.value;
    else if (e.target.id === 'iq') ui.iq = e.target.value;
    else if (e.target.id === 'aq') ui.aq = e.target.value;
    else return;
    const fn = { units: unitsResults, items: itemsResults, augs: augsResults }[ui.tab];
    $('#results').innerHTML = fn();
  });
  view.addEventListener('toggle', e => {
    const s = e.target.dataset?.sec;
    if (s) e.target.open ? ui.open.add(s) : ui.open.delete(s);
  }, true);
  view.addEventListener('click', e => {
    const b = e.target.closest('button');
    if (!b) return;
    const d = b.dataset;
    if (d.unit) { state.units[d.unit] ? delete state.units[d.unit] : (state.units[d.unit] = 1); }
    else if (d.star) state.units[d.star] = (state.units[d.star] % 3) + 1;
    else if (d.trait) ui.trait = ui.trait === d.trait ? null : d.trait;
    else if ('clearTrait' in d) ui.trait = null;
    else if (d.cost !== undefined) ui.cost = +d.cost;
    else if (d.addItem) state.items[d.addItem] = (state.items[d.addItem] || 0) + 1;
    else if (d.subItem) { state.items[d.subItem]--; if (state.items[d.subItem] <= 0) delete state.items[d.subItem]; }
    else if (d.craft) {
      const it = idx.item.get(d.craft);
      for (const c of it.recipe) { state.items[c]--; if (state.items[c] <= 0) delete state.items[c]; }
      state.items[it.id] = (state.items[it.id] || 0) + 1;
    }
    else if (d.aug) {
      if (state.augs.includes(d.aug)) state.augs = state.augs.filter(x => x !== d.aug);
      else if (state.augs.length < MAX_AUGS) state.augs.push(d.aug);
    }
    else if ('showAll' in d) ui.showAll = true;
    else return;
    render();
  });
}

load();
