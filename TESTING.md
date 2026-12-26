# BotArena — testing

## Self-tests

```sh
node test.mjs
```

`test.mjs` extracts the pure engine script from `game/index.html` and checks
the duel rules, determinism and league bookkeeping. No dependencies; Node 22+.

Result on 2026-12-27 (Node v24): **18 passed, 0 failed**.

```
PASS at least 5 built-in bots incl. Learner — Sprint, Marge, Taktik, Taktik v2, Zufall-fix, Learner, Kapitän
PASS seed "arena-42": exactly 30 orders, size 1-5, ceiling 8-28, cost=3*size
PASS seed "x": exactly 30 orders, size 1-5, ceiling 8-28, cost=3*size
PASS seed "league-3": exactly 30 orders, size 1-5, ceiling 8-28, cost=3*size
PASS seed "42": exactly 30 orders, size 1-5, ceiling 8-28, cost=3*size
PASS seed "": exactly 30 orders, size 1-5, ceiling 8-28, cost=3*size
PASS duel invariants: 60 entries, swapped seats, capacity>=0, bid validity,
     lowest-valid/tie-seat-0 winner, points & totals bookkeeping, hash recomputes — 168 duels checked
PASS determinism: same seed+bots -> identical log & hash — hash abc14f786ea2c03a
PASS different seed -> different hash — 0f87fd51ffb6a1e8
PASS Learner undercuts a pricey opponent (bid 19 vs usual 20) — bid=19
PASS Learner saves capacity vs floor bidder from seat 1 (pass)
PASS Learner ties at cost+1 from seat 0 vs floor bidder — bid=7
PASS league plays every pair, both seat orders, 5 seeds — 210 duels
PASS league W total == L total, draws counted twice — W=205 D=10 L=205
PASS league points conserved: 3 per decisive duel + 2 per drawn duel — points=625
PASS league scoreFor total == scoreAgainst total — 29124
PASS league rows sorted by points desc, avgScore present
     league table: Marge 170pts · Taktik 141pts · Kapitän 114pts · Taktik v2 105pts · Learner 42pts · Zufall-fix 39pts · Sprint 14pts
PASS page has no external URLs / fetch / XHR

18 passed, 0 failed
```

What is covered:

- **Order generation**: exactly 30 orders; size 1–5; ceiling 8–28; cost = 3 × size.
- **Duel invariants** (every ordered bot pair × 4 seeds = 168 duels, log
  replayed by hand): 60 entries; identical order sequence in both playings;
  seats swapped in playing 2; capacity never negative and deducted exactly;
  bid-validity flags match `cost < bid ≤ ceiling` + capacity + integer;
  winner is the lowest valid bid with ties to seat 0; points = bid − cost;
  per-playing scores and running totals bookkeep exactly; result/draw correct;
  log hash recomputes.
- **Determinism**: same seed + bots → byte-identical log and hash; different
  seed → different hash.
- **Learner adaptation**: undercuts a pricey opponent's usual bid; passes
  (saves capacity) against a floor bidder from seat 1; ties at cost+1 from
  seat 0 where the tie wins.
- **Leaderboard**: every pair, both seat orders, 5 seeds = 210 duels;
  W total = L total; points conserved (3 per decisive duel, 2 per draw);
  score-for total = score-against total.
- **No network surface**: the page contains no external URLs, `fetch`, XHR or
  WebSocket.

## Entry-point check

```sh
MAKEFUN_OUTPUT_DIR=/tmp/botarena-out node main.ts
# main.ts: wrote game/, screenshots/ and dossier.json to /tmp/botarena-out
```

Verified: `game/index.html`, 4 screenshots (each < 256 KiB) and a generated
`dossier.json` are written; exit code 0. Without `MAKEFUN_OUTPUT_DIR`,
`main.ts` writes to `/output`, falling back to `./output` (with a printed
notice) when `/output` is not writable. Both inline scripts also pass
`node --check`.

## Screenshots — method (honest note)

The build machine's Chromium refuses headless startup
(`Hatch WebGL domain policy is required for browser startup`), so
`screenshots/*.png` are faithful PIL renders produced by
`tools/make-screenshots.py`, fed with **real engine data** (the script runs
the engine from `game/index.html` via node; the seed `arena-42` and log hash
`f2439effcb8e1dfc` shown in shots 1–2 are the true values for
Taktik vs Learner, and the league/compare numbers are the true computed ones).

To re-shoot in a real browser, open these and capture at 1280×800:

```
game/index.html?screen=arena&step=11&seed=arena-42&a=taktik&b=learner
game/index.html?screen=replay&step=41&seed=arena-42&a=taktik&b=learner
game/index.html?screen=league
game/index.html?screen=compare&x=taktik&y=taktik-v2
```

Not verified visually in a real browser on this machine: exact emoji
rendering and mobile layout (CSS includes a ≤860px single-column layout).
