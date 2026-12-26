# BotArena — a replayable duel arena for autonomous bots

Two bot strategies bid on delivery orders in sealed-bid duels. Watch a duel
live, re-open any finished duel from its seed, run a round-robin league,
compare two versions of a bot order by order, or write your own bot.
**One static file, no build step, no network requests** — it works offline
from `file://` on desktop and mobile.

## Open the app

Open **`game/index.html`** in a browser (double-click it), or serve the folder:

```sh
node serve.ts        # then open http://localhost:8080
```

Deep links pre-stage a screen (handy for screenshots and sharing a duel):

```
game/index.html?screen=arena&step=11&seed=arena-42&a=taktik&b=learner
game/index.html?screen=replay&step=41&seed=arena-42&a=taktik&b=learner
game/index.html?screen=league
game/index.html?screen=compare&x=taktik&y=taktik-v2
```

## The duel

- Exactly **30 delivery orders** per playing. Each order needs **1–5 capacity
  units** and has a price ceiling of **8–28 points**.
- Each bot starts each playing with **24 capacity units**. Cost is
  **3 points per capacity unit** — capacity, not orders, is the scarce resource.
- On every order both bots see the order size, the ceiling and their own
  remaining capacity, then submit one hidden **integer bid, or pass**.
- A bid is valid only if it is **above cost**, **not above the ceiling**, and
  the bot has **enough capacity** left. Invalid bids and passes win nothing.
- The **lowest valid bid wins**; on equal bids **seat 0** has fixed priority
  (shown on the stage). If no bid is valid, the order goes to nobody.
- The winner spends the capacity and earns `bid − cost`.
- The same 30 orders are **played twice with seats swapped** (60 orders in
  all); the higher total score wins the duel, equal totals are a **draw**.

**Determinism:** the same seed and the same two bots always produce exactly
the same duel log. The seed and a short FNV-1a hash of the log are shown on
the Arena and Replay screens, so any duel can be re-opened and verified.

## Screens

1. **Arena (live duel)** — pick bot A, bot B and a seed; play / pause / step
   forward / step back / scrub through all 60 orders (both playings clearly
   labelled, seats visibly swap). Bids, winner, remaining capacity (24 pips),
   running score, an order strip for both playings and the full log are visible.
2. **Replay** — open any finished duel from its seed (or the arena duel, or an
   imported log) and step order by order; each order explains *why* it was won
   or lost. Seed and log hash are shown throughout.
3. **Leaderboard** — round-robin of all built-in bots: every pair, both seat
   orders, five seeds (210 duels). Wins/draws/losses, league points
   (win 3, draw 1), average score and average margin.
4. **Version comparison** — version X vs version Y (default Taktik vs
   Taktik v2) against the **same three opponents** on the **same seeds**:
   score difference per duel and in total, plus every order whose outcome
   changed between the versions.
5. **Developer** — the bot interface, a paste-in custom bot, and full duel-log
   JSON export / download / import. Import recomputes the log hash and, for
   built-in bots, re-simulates the duel from the seed to verify it before
   opening it in Replay.

## Built-in bots (all deterministic)

| Bot | Behaviour |
| --- | --- |
| Sprint | Bids cost+1, grabs small orders fast, skips fat ones early |
| Marge | Bids near the ceiling, passes thin orders — profit over volume |
| Taktik | Paces capacity: margin-per-unit threshold adapts to capacity left vs orders left |
| Taktik v2 | Taktik tuned: watches the score gap, skips fat thin orders, dumps late |
| Zufall-fix | Seeded pseudo-random bids — same seed, same “randomness” |
| Learner | Learns the opponent's markup from revealed orders, undercuts the prediction; vs a floor bidder it ties at cost+1 from seat 0 or saves capacity from seat 1 |
| Kapitän | Banks capacity for small, rich orders; dumps what is left late |

## Bot interface

A bot is a JavaScript object with a `bid(state)` function that receives the
visible state and returns an integer bid, or `null` to pass:

```js
const myBot = {
  id: 'my-bot', name: 'My Bot', face: '🤖', desc: 'What it does.',
  bid(state) {
    // state = { seed, playing (1|2), orderIndex (0..29), ordersLeft,
    //           size, ceiling, cost,                 // this order
    //           capacityLeft, opponentCapacityLeft,
    //           myScore, opponentScore, myTotal, opponentTotal,
    //           seat,                                // 0 wins ties
    //           history,   // revealed orders: {order,size,ceiling,cost,
    //                      //   myBid,oppBid,myValid,oppValid,winner}
    //           rng }      // seeded () => [0,1)
    if (state.capacityLeft < state.size) return null;  // pass
    return state.cost + 2;                             // valid: cost < bid <= ceiling
  },
};
```

Use `state.rng()` (seeded per bot + seed + playing) instead of
`Math.random()` so replays stay deterministic. A bot that throws simply
passes that order.

### Add a bot

Append your bot object to `BOTS` in the engine script inside
`game/index.html`. It immediately appears in every picker, the league and the
version comparison. For a quick experiment, paste a bid function body into the
Developer screen instead — it becomes the “Custom” bot without touching files.

## Repository layout

```
game/index.html     the whole app: inline CSS + engine + UI (open this)
screenshots/        1-arena.png 2-replay.png 3-leaderboard.png 4-compare.png
main.ts             Node 22 entry: copies game/ + screenshots/ to /output and
                    generates dossier.json there with the vendored make.fun
                    library; if /output is not writable it falls back to
                    ./output and says so (MAKEFUN_OUTPUT_DIR overrides)
vendor/             vendored make.fun dossier library (unmodified)
dossier.json        human-readable summary of this entry (title, features,
                    screenshots). NOTE: the dossier.json that main.ts writes
                    to /output is generated by vendor/makefun-game.ts and
                    must equal its output byte for byte — do not hand-edit
                    that one.
serve.ts            optional local static server
test.mjs            self-tests (node test.mjs) — see TESTING.md
tools/              screenshot renderer (see TESTING.md for why)
LICENSE             MIT
```

## Tests

```sh
node test.mjs
```

18 checks, all passing — rules invariants over 168 duels, determinism,
Learner adaptation, league points conservation. Details in `TESTING.md`.

## License

MIT — see `LICENSE`.
