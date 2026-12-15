// node tests/engine.test.mjs  (after building data from the fixture)
import { readFileSync } from 'node:fs';
import assert from 'node:assert/strict';
import { buildIndex, scoreComps, traitCounts, craftable, itemPlan } from '../site/engine.js';

const game = JSON.parse(readFileSync(new URL('../site/data/game.json', import.meta.url)));
const comps = JSON.parse(readFileSync(new URL('../site/data/comps.json', import.meta.url)));
const idx = buildIndex(game, comps);
const byEn = n => game.units.find(u => u.en === n).id;
const item = n => game.items.find(i => i.en === n).id;

// 1. Empty board -> pure tier list order (best avg place first)
let r = scoreComps({ units: {}, items: {}, augs: [], stage: 3 }, idx);
assert.equal(r[0].comp.id, 'classical-jhin-vlad');

// 2. Jazz units + Jinx items -> Jazz Jinx on top
const jazz = { units: { [byEn('Jinx')]: 2, [byEn('Galio')]: 2, [byEn('Lucian')]: 2, [byEn('Annie')]: 1, [byEn('Braum')]: 1 },
  items: { [item('Recurve Bow')]: 2, [item('Needlessly Large Rod')]: 1, [item('Sparring Gloves')]: 2, [item('B.F. Sword')]: 1 }, augs: [], stage: 4 };
r = scoreComps(jazz, idx);
assert.equal(r[0].comp.id, 'jazz-jinx', 'jazz first, got ' + r[0].comp.id);
const plan = r[0].plan.wanted.filter(w => w.unit === byEn('Jinx'));
assert.deepEqual(plan.map(w => w.status), ['build', 'build', 'build'], JSON.stringify(plan));

// 3. Beach Pop heart augment pushes Beach Pop comps up for an item-only early board
const early = { units: {}, items: { [item('B.F. Sword')]: 2, [item('Sparring Gloves')]: 1 }, augs: [game.augments.find(a => a.en === 'Beach Pop Heart').id], stage: 2 };
r = scoreComps(early, idx);
assert.ok(r[0].comp.id.startsWith('beachpop'), 'beach pop first, got ' + r[0].comp.id);

// 4. Traits + emblem
const tc = traitCounts({ units: jazz.units, items: { [game.items.find(i => i.kind === 'emblem' && i.en.startsWith('Jazz')).id]: 1 } }, idx);
const jz = tc.find(t => t.trait.en === 'Jazz');
assert.equal(jz.count, 6); assert.equal(jz.level, 3);

// 5. Craftable
const cr = craftable({ items: { [item('B.F. Sword')]: 2 } }, idx).map(i => i.en);
assert.ok(cr.includes('Deathblade') && !cr.includes('Infinity Edge'));

// 6. Radiant counts as its base item
const rad = game.items.find(i => i.kind === 'radiant' && i.en.includes('Infinity'));
const p = itemPlan(idx.comps.find(c => c.id === 'classical-jhin-vlad'), { units: {}, items: { [rad.id]: 1 }, augs: [] }, idx);
assert.equal(p.wanted.find(w => w.item === item('Infinity Edge')).status, 'have');

console.log('engine tests passed');
