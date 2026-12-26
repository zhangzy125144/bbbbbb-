// BotArena self-tests. Run: node test.mjs   (Node 22+, no dependencies)
// Extracts the pure engine script from game/index.html and verifies the duel
// rules, determinism and league bookkeeping. Exits non-zero on any failure.
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const html = readFileSync(new URL('./game/index.html', import.meta.url), 'utf8');
const m = html.match(/<script id="botarena-engine">([\s\S]*?)<\/script>/);
if (!m) { console.error('FAIL engine script not found in game/index.html'); process.exit(1); }
const sandbox = { module: { exports: {} }, console };
vm.runInNewContext(m[1], sandbox);
const E = sandbox.module.exports;

let passed = 0, failed = 0;
const check = (name, cond, extra = '') => {
  if (cond) { passed++; console.log('PASS ' + name + (extra ? ' — ' + extra : '')); }
  else { failed++; console.log('FAIL ' + name + (extra ? ' — ' + extra : '')); }
};
const bots = E.BOTS;
check('at least 5 built-in bots incl. Learner',
  bots.length >= 5 && ['sprint', 'marge', 'taktik', 'zufall-fix', 'learner']
    .every(id => E.botById(id)), bots.map(b => b.name).join(', '));

// --- order generation ---
for (const seed of ['arena-42', 'x', 'league-3', '42', '']) {
  const orders = E.ordersForSeed(seed);
  check(`seed "${seed}": exactly 30 orders, size 1-5, ceiling 8-28, cost=3*size`,
    orders.length === 30 && orders.every(o =>
      o.size >= 1 && o.size <= 5 && o.ceiling >= 8 && o.ceiling <= 28 && o.cost === 3 * o.size));
}

// --- duel invariants over many seeds and every bot pair ---
let invariantError = '';
outer:
for (const a of bots) for (const b of bots) {
  if (a.id === b.id) continue;
  for (const seed of ['arena-42', 'cmp-1', 'league-2', 'stress-7']) {
    const d = E.runDuel(a, b, seed);
    const fail = msg => { invariantError = `${a.id} vs ${b.id} seed ${seed}: ${msg}`; };
    if (d.entries.length !== 60) { fail('not 60 entries'); break outer; }
    // same 30 orders twice, seats swapped
    for (let i = 0; i < 30; i++) {
      const e1 = d.entries[i], e2 = d.entries[i + 30];
      if (e1.size !== e2.size || e1.ceiling !== e2.ceiling) { fail('order sequence differs between playings'); break outer; }
      if (e1.seatBots[0] !== a.id || e1.seatBots[1] !== b.id ||
          e2.seatBots[0] !== b.id || e2.seatBots[1] !== a.id) { fail('seats not swapped'); break outer; }
    }
    // replay the log by hand: capacity, validity, winner, points, totals
    const totals = [0, 0];
    for (let playing = 1; playing <= 2; playing++) {
      const cap = [24, 24], score = [0, 0];
      for (const e of d.entries.filter(en => en.playing === playing)) {
        for (let seat = 0; seat < 2; seat++) {
          const expectValid = Number.isInteger(e.bids[seat]) && cap[seat] >= e.size &&
            e.bids[seat] > e.cost && e.bids[seat] <= e.ceiling;
          if (e.valid[seat] !== expectValid) { fail(`validity flag wrong at step ${e.step}`); break outer; }
        }
        let winner = null;
        if (e.valid[0] && e.valid[1]) winner = e.bids[0] <= e.bids[1] ? 0 : 1; // tie -> seat 0
        else if (e.valid[0]) winner = 0; else if (e.valid[1]) winner = 1;
        if (e.winnerSeat !== winner) { fail(`winner wrong at step ${e.step}`); break outer; }
        let points = 0;
        if (winner !== null) {
          points = e.bids[winner] - e.cost;
          cap[winner] -= e.size; score[winner] += points;
          totals[e.winner === a.id ? 0 : 1] += points;
        }
        if (e.points !== points) { fail(`points wrong at step ${e.step}`); break outer; }
        if (cap.some(c => c < 0)) { fail('capacity went negative'); break outer; }
        if (e.capacityAfter.join() !== cap.join() || e.scoreAfter.join() !== score.join() ||
            e.totalsAfter.join() !== totals.join()) { fail(`bookkeeping wrong at step ${e.step}`); break outer; }
      }
    }
    if (d.totals.join() !== totals.join()) { fail('final totals wrong'); break outer; }
    const expectResult = totals[0] > totals[1] ? a.id : totals[1] > totals[0] ? b.id : 'draw';
    if (d.result !== expectResult) { fail('result wrong'); break outer; }
    const { hash, ...rest } = d;
    if (E.logHash(rest) !== hash) { fail('hash does not recompute'); break outer; }
  }
}
check('duel invariants: 60 entries, swapped seats, capacity>=0, bid validity, ' +
  'lowest-valid/tie-seat-0 winner, points & totals bookkeeping, hash recomputes',
  invariantError === '', invariantError || `${bots.length * (bots.length - 1) * 4} duels checked`);

// --- determinism ---
{
  const d1 = E.runDuel(E.botById('learner'), E.botById('zufall-fix'), 'arena-42');
  const d2 = E.runDuel(E.botById('learner'), E.botById('zufall-fix'), 'arena-42');
  const d3 = E.runDuel(E.botById('learner'), E.botById('zufall-fix'), 'arena-43');
  check('determinism: same seed+bots -> identical log & hash',
    JSON.stringify(d1) === JSON.stringify(d2) && d1.hash === d2.hash, 'hash ' + d1.hash);
  check('different seed -> different hash', d1.hash !== d3.hash, d3.hash);
}

// --- Learner actually adapts ---
{
  const learner = E.botById('learner');
  const base = { seed: 't', playing: 1, orderIndex: 10, ordersLeft: 20, size: 2, ceiling: 24,
    cost: 6, capacityLeft: 20, opponentCapacityLeft: 20, myScore: 0, opponentScore: 0,
    myTotal: 0, opponentTotal: 0, seat: 1, rng: E.rngFor('t', 'learner') };
  const vsPricey = learner.bid({ ...base, history: [0, 1, 2].map(i => ({
    order: i + 1, size: 2, ceiling: 24, cost: 6, myBid: 18, oppBid: 20,
    myValid: true, oppValid: true, winner: 'me' })) });
  const vsFloorSeat1 = learner.bid({ ...base, history: [0, 1, 2].map(i => ({
    order: i + 1, size: 2, ceiling: 24, cost: 6, myBid: 10, oppBid: 7,
    myValid: true, oppValid: true, winner: 'opp' })) });
  const vsFloorSeat0 = learner.bid({ ...base, seat: 0, history: [0, 1, 2].map(i => ({
    order: i + 1, size: 2, ceiling: 24, cost: 6, myBid: 10, oppBid: 7,
    myValid: true, oppValid: true, winner: 'opp' })) });
  check('Learner undercuts a pricey opponent (bid 19 vs usual 20)', vsPricey === 19, 'bid=' + vsPricey);
  check('Learner saves capacity vs floor bidder from seat 1 (pass)', vsFloorSeat1 === null);
  check('Learner ties at cost+1 from seat 0 vs floor bidder', vsFloorSeat0 === 7, 'bid=' + vsFloorSeat0);
}

// --- league bookkeeping / points conservation ---
{
  const seeds = ['league-1', 'league-2', 'league-3', 'league-4', 'league-5'];
  const { rows, duels } = E.runLeague(bots, seeds);
  const pairs = bots.length * (bots.length - 1) / 2;
  check('league plays every pair, both seat orders, 5 seeds',
    duels === pairs * 2 * seeds.length, duels + ' duels');
  const sum = k => rows.reduce((s, r) => s + r[k], 0);
  check('league W total == L total, draws counted twice',
    sum('won') === sum('lost') && sum('drawn') % 2 === 0,
    `W=${sum('won')} D=${sum('drawn')} L=${sum('lost')}`);
  check('league points conserved: 3 per decisive duel + 2 per drawn duel',
    sum('points') === 3 * sum('won') + sum('drawn'),
    `points=${sum('points')}`);
  check('league scoreFor total == scoreAgainst total',
    sum('scoreFor') === sum('scoreAgainst'), String(sum('scoreFor')));
  check('league rows sorted by points desc, avgScore present',
    rows.every((r, i) => i === 0 || rows[i - 1].points >= r.points) &&
    rows.every(r => Number.isFinite(r.avgScore)));
  console.log('     league table: ' + rows.map(r => `${r.name} ${r.points}pts`).join(' · '));
}

// --- no network surface in the page ---
check('page has no external URLs / fetch / XHR',
  !/https?:\/\//.test(html.replace(/<!--[\s\S]*?-->/g, '')) &&
  !/\bfetch\s*\(|XMLHttpRequest|WebSocket/.test(html));

console.log(`\n${passed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
