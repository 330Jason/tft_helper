// Recommendation engine: pure functions, no DOM. Tested with node (tests/engine.test.mjs).

export function buildIndex(game, compsData) {
  const unit = new Map(game.units.map(u => [u.id, u]));
  const trait = new Map(game.traits.map(t => [t.id, t]));
  const item = new Map(game.items.map(i => [i.id, i]));
  const aug = new Map(game.augments.map(a => [a.id, a]));
  const comps = (compsData?.comps || []).map(c => ({
    ...c,
    units: c.units.filter(u => unit.has(u.id)),
  })).filter(c => c.units.length >= 4);
  return { unit, trait, item, aug, comps, game };
}

const ROLE_W = { carry: 3, tank: 2, core: 1 };
const STAGE_W = {
  2: { unit: 0.25, item: 0.45, aug: 0.15, strength: 0.15 },
  3: { unit: 0.35, item: 0.35, aug: 0.15, strength: 0.15 },
  4: { unit: 0.5, item: 0.25, aug: 0.1, strength: 0.15 },
  5: { unit: 0.6, item: 0.2, aug: 0.05, strength: 0.15 },
};
const TIER_STRENGTH = { 'S+': 1, S: 0.9, A: 0.75, B: 0.55, C: 0.35, D: 0.2 };

// ---------------------------------------------------------------- traits
export function traitCounts(state, idx) {
  const counts = new Map();
  for (const id of Object.keys(state.units)) {
    const u = idx.unit.get(id);
    if (!u) continue;
    for (const t of u.traits) counts.set(t, (counts.get(t) || 0) + 1);
  }
  for (const [id, n] of Object.entries(state.items)) {
    const it = idx.item.get(id);
    if (it?.kind === 'emblem' && it.trait) counts.set(it.trait, (counts.get(it.trait) || 0) + n);
  }
  const out = [];
  for (const [tid, count] of counts) {
    const t = idx.trait.get(tid);
    if (!t) continue;
    const bps = t.breakpoints.length ? t.breakpoints : [1];
    let level = 0;
    bps.forEach((b, i) => { if (count >= b) level = i + 1; });
    const next = bps.find(b => b > count) ?? null;
    out.push({ trait: t, count, level, levels: bps.length, next, active: level > 0 });
  }
  out.sort((a, b) => (b.active - a.active) || (b.level / b.levels - a.level / a.levels) || (b.count - a.count));
  return out;
}

// ---------------------------------------------------------------- items
export function inventory(state, idx) {
  const comps = {}, completed = {}, other = {};
  for (const [id, n] of Object.entries(state.items)) {
    const it = idx.item.get(id);
    if (!it || n <= 0) continue;
    if (it.kind === 'component') comps[id] = n;
    else if (it.kind === 'completed' || it.kind === 'radiant') completed[id] = n;
    else other[id] = n;
  }
  return { comps, completed, other };
}

// every completed item that can be made from two of the held components
export function craftable(state, idx) {
  const { comps } = inventory(state, idx);
  const out = [];
  for (const it of idx.game.items) {
    if (it.kind !== 'completed' || !it.recipe) continue;
    const [a, b] = it.recipe;
    const ok = a === b ? (comps[a] || 0) >= 2 : (comps[a] || 0) >= 1 && (comps[b] || 0) >= 1;
    if (ok) out.push(it);
  }
  return out;
}

function baseOf(id, idx) {
  const it = idx.item.get(id);
  return it?.kind === 'radiant' && it.base ? it.base : id;
}

// assign the player's items to a comp's wanted items
export function itemPlan(comp, state, idx) {
  const inv = inventory(state, idx);
  const have = {};
  for (const [id, n] of Object.entries(inv.completed)) {
    const b = baseOf(id, idx);
    have[b] = (have[b] || 0) + n;
  }
  const comps = { ...inv.comps };
  const wanted = [];
  for (const role of ['carry', 'tank']) {
    for (const u of comp.units) {
      if (u.role !== role) continue;
      for (const itemId of u.items || []) wanted.push({ unit: u.id, item: itemId, role, status: 'missing' });
    }
  }
  // 1) completed items already held
  for (const w of wanted) {
    if ((have[w.item] || 0) > 0) { have[w.item]--; w.status = 'have'; }
  }
  // 2) build from two components
  for (const w of wanted) {
    if (w.status !== 'missing') continue;
    const r = idx.item.get(w.item)?.recipe;
    if (!r) continue;
    const [a, b] = r;
    const ok = a === b ? (comps[a] || 0) >= 2 : (comps[a] || 0) >= 1 && (comps[b] || 0) >= 1;
    if (ok) { comps[a]--; comps[b]--; w.status = 'build'; w.from = [a, b]; }
  }
  // 3) half-way there (one component)
  for (const w of wanted) {
    if (w.status !== 'missing') continue;
    const r = idx.item.get(w.item)?.recipe;
    if (!r) continue;
    const got = r.find(c => (comps[c] || 0) > 0);
    if (got) { comps[got]--; w.status = 'half'; w.from = [got]; w.need = r[0] === got ? r[1] : r[0]; }
  }
  const unusedCompleted = Object.entries(have).filter(([, n]) => n > 0).map(([id, n]) => ({ id, n }));
  const unusedComps = Object.entries(comps).filter(([, n]) => n > 0).map(([id, n]) => ({ id, n }));
  return { wanted, unusedCompleted, unusedComps };
}

function itemFit(plan, state, idx) {
  const inv = inventory(state, idx);
  const nCompleted = Object.values(inv.completed).reduce((a, b) => a + b, 0);
  const nComps = Object.values(inv.comps).reduce((a, b) => a + b, 0);
  const capacity = nCompleted + nComps / 2;
  let emblemBonus = 0;
  for (const [id, n] of Object.entries(inv.other)) {
    const it = idx.item.get(id);
    if (it?.kind === 'emblem' && it.trait) emblemBonus += (plan.comp.traits || []).includes(it.trait) ? 0.12 * n : 0;
  }
  if (capacity < 0.5 && !emblemBonus) return null;
  const val = { have: 1, build: 0.85, half: 0.3, missing: 0 };
  let v = 0;
  for (const w of plan.wanted) v += val[w.status] * (w.role === 'carry' ? 1 : 0.8);
  let fit = capacity >= 0.5 ? v / Math.max(1, Math.min(plan.wanted.length, capacity)) : 0.5;
  const unused = plan.unusedCompleted.reduce((a, b) => a + b.n, 0);
  if (nCompleted) fit *= 1 - 0.3 * (unused / nCompleted);
  return Math.max(0, Math.min(1, fit + emblemBonus));
}

// ---------------------------------------------------------------- units
function unitFit(comp, state, idx) {
  const owned = state.units;
  const ids = Object.keys(owned);
  if (!ids.length) return null;
  let total = 0, got = 0;
  const inComp = new Set(comp.units.map(u => u.id));
  for (const u of comp.units) {
    const w = ROLE_W[u.role] || 1;
    total += w;
    if (owned[u.id]) got += w * (1 + 0.15 * ((owned[u.id] || 1) - 1));
  }
  // units outside the comp that still share its main traits are half useful (transition pieces)
  const mainTraits = new Set(comp.traits || []);
  for (const id of ids) {
    if (inComp.has(id)) continue;
    const u = idx.unit.get(id);
    if (u && u.traits.some(t => mainTraits.has(t))) got += 0.3;
  }
  return Math.min(1, got / Math.max(total, 1));
}

// ---------------------------------------------------------------- augments
function augFit(comp, state, idx) {
  const augs = state.augs.map(id => idx.aug.get(id)).filter(Boolean);
  if (!augs.length) return { fit: null, hits: [], misses: [] };
  const traits = new Set(comp.traits || []);
  const tagged = new Set(comp.augments || []);
  let sum = 0, informative = false;
  const hits = [], misses = [];
  for (const a of augs) {
    if (tagged.has(a.id) || (a.traits || []).some(t => traits.has(t))) { sum += 1; hits.push(a); informative = true; }
    else if ((a.traits || []).length) { sum -= 0.5; misses.push(a); informative = true; }
  }
  if (!informative) return { fit: null, hits, misses };
  const raw = sum / augs.length;
  return { fit: Math.max(0, Math.min(1, (raw + 0.5) / 1.5)), hits, misses };
}

function strength(comp) {
  if (typeof comp.avgPlace === 'number') return Math.max(0, Math.min(1, (4.9 - comp.avgPlace) / 0.9));
  return TIER_STRENGTH[comp.tier] ?? 0.5;
}

// ---------------------------------------------------------------- scoring
export function scoreComps(state, idx) {
  const w = STAGE_W[Math.min(5, Math.max(2, state.stage || 3))];
  return idx.comps.map(comp => {
    const plan = itemPlan(comp, state, idx);
    plan.comp = comp;
    const a = augFit(comp, state, idx);
    const parts = { unit: unitFit(comp, state, idx), item: itemFit(plan, state, idx), aug: a.fit, strength: strength(comp) };
    let num = 0, den = 0;
    for (const k of Object.keys(parts)) if (parts[k] !== null) { num += w[k] * parts[k]; den += w[k]; }
    const owned = comp.units.filter(u => state.units[u.id]);
    const missingKey = comp.units.filter(u => !state.units[u.id] && u.role !== 'core');
    return { comp, score: Math.round((num / den) * 100), parts, plan, augHits: a.hits, augMisses: a.misses, owned, missingKey };
  }).sort((x, y) => y.score - x.score || strength(y.comp) - strength(x.comp));
}

export function compTitle(comp, idx) {
  const t = (comp.traits || []).slice(0, 1).map(id => idx.trait.get(id)?.name).filter(Boolean).join('');
  const carries = comp.units.filter(u => u.role === 'carry').slice(0, 2).map(u => idx.unit.get(u.id)?.name);
  return { trait: t, carries: carries.join(' & ') };
}
