#!/usr/bin/env python3
"""Render screenshots/*.png from real engine data.

The build machine's Chromium refuses headless startup (WebGL domain policy),
so these are faithful PIL renders of the app's screens fed with actual duel /
league / comparison data computed by the engine in game/index.html (via node).
Seed and log hash shown are the real values for those duels. To re-shoot in a
real browser instead, open e.g.
  game/index.html?screen=arena&step=11&seed=arena-42&a=taktik&b=learner
  game/index.html?screen=replay&step=41&seed=arena-42&a=taktik&b=learner
  game/index.html?screen=league
  game/index.html?screen=compare&x=taktik&y=taktik-v2
"""
import json, subprocess, textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
NODE_DUMP = r"""
const fs=require('fs'),vm=require('vm');
const html=fs.readFileSync(process.argv[1],'utf8');
const sb={module:{exports:{}}};
vm.runInNewContext(html.match(/<script id="botarena-engine">([\s\S]*?)<\/script>/)[1],sb);
const E=sb.module.exports;
const duel=E.runDuel(E.botById('taktik'),E.botById('learner'),'arena-42');
const league=E.runLeague(E.BOTS,['league-1','league-2','league-3','league-4','league-5']);
const x=E.botById('taktik'),y=E.botById('taktik-v2');
const opps=['sprint','marge','learner'].map(id=>E.botById(id));
let rows=[],changed=[],totX=0,totY=0;
for(const opp of opps)for(const seed of ['cmp-1','cmp-2','cmp-3','cmp-4','cmp-5']){
  const dx=E.runDuel(x,opp,seed),dy=E.runDuel(y,opp,seed);
  totX+=dx.totals[0];totY+=dy.totals[0];
  rows.push({opp:opp.name,seed,x:dx.totals,y:dy.totals,diff:dy.totals[0]-dx.totals[0]});
  dx.entries.forEach((ex,i)=>{const ey=dy.entries[i];
    const rel=(en,id)=>en.winner===null?'nobody':en.winner===id?'version':'opponent';
    if(rel(ex,x.id)!==rel(ey,y.id)||ex.points!==ey.points)
      changed.push({opp:opp.name,seed,playing:ex.playing,order:ex.order,size:ex.size,ceiling:ex.ceiling,
        xBid:ex.bids[ex.seatBots.indexOf(x.id)],yBid:ey.bids[ey.seatBots.indexOf(y.id)],
        xOut:rel(ex,x.id),yOut:rel(ey,y.id)});});
}
console.log(JSON.stringify({duel,league,compare:{rows,changed:changed.slice(0,7),changedTotal:changed.length,totX,totY}}));
"""
data = json.loads(subprocess.check_output(
    ["node", "-e", NODE_DUMP, str(ROOT / "game/index.html")], text=True))

W, H = 1280, 800
BG, PANEL, PANEL2, LINE = (7, 12, 26), (16, 27, 50), (11, 19, 36), (34, 52, 92)
INK, MUTED = (238, 243, 255), (147, 165, 204)
CYAN, ROSE, AMBER, GOOD = (56, 225, 255), (255, 107, 138), (255, 200, 87), (61, 220, 151)
F = "/usr/share/fonts/truetype/noto/NotoSans-%s.ttf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono%s.ttf"
def font(size, bold=False): return ImageFont.truetype(F % ("Bold" if bold else "Regular"), size)
def mono(size, bold=False): return ImageFont.truetype(MONO % ("-Bold" if bold else ""), size)

def canvas():
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im, "RGBA")
    for cx, cy, r, col in [(150, -80, 520, (56, 225, 255, 46)), (1150, -90, 540, (255, 107, 138, 40)),
                           (640, 880, 460, (255, 200, 87, 26))]:
        for i in range(r, 0, -14):
            d.ellipse([cx - i, cy - i, cx + i, cy + i], fill=col[:3] + (max(2, col[3] * i // r // 6),))
    return im, d

def rr(d, box, fill, outline=LINE, width=1, rad=16):
    d.rounded_rectangle(box, radius=rad, fill=fill, outline=outline, width=width)

def text(d, xy, s, size=16, color=INK, bold=False, anchor="la", fnt=None):
    d.text(xy, s, font=fnt or font(size, bold), fill=color, anchor=anchor)

def header(d, active):
    d.rectangle([0, 0, W, 76], fill=(6, 10, 21))
    d.line([0, 76, W, 76], fill=LINE, width=1)
    rr(d, [22, 15, 68, 61], (18, 48, 84), (46, 95, 138), 1, 13)
    text(d, (45, 38), "BA", 19, CYAN, True, "mm")
    text(d, (82, 16), "Bot", 27, INK, True)
    text(d, (82 + d.textlength("Bot", font=font(27, True)), 16), "Arena", 27, AMBER, True)
    text(d, (82, 50), "Sealed-bid delivery duels · deterministic replays · no network", 12.5, MUTED)
    tabs = ["Arena", "Replay", "Leaderboard", "Version compare", "Developer"]
    x = 560
    for t in tabs:
        w = d.textlength(t, font=font(15, True)) + 30
        if t == active:
            rr(d, [x, 20, x + w, 58], (18, 92, 168), CYAN, 1, 10)
            text(d, (x + w / 2, 39), t, 15, (255, 255, 255), True, "mm")
        else:
            rr(d, [x, 20, x + w, 58], (22, 35, 63), LINE, 1, 10)
            text(d, (x + w / 2, 39), t, 15, (200, 214, 245), True, "mm")
        x += w + 8

def controls(d, items, y=96):
    rr(d, [36, y, W - 36, y + 74], PANEL)
    x = 56
    for label, value in items:
        text(d, (x, y + 12), label.upper(), 11, MUTED, True)
        w = max(120, d.textlength(value, font=font(16)) + 36)
        rr(d, [x, y + 32, x + w, y + 64], (10, 19, 38), LINE, 1, 10)
        text(d, (x + 12, y + 48), value, 16, INK, False, "lm")
        x += w + 18
    return x

def button(d, box, label, primary=False):
    rr(d, box, (18, 92, 168) if primary else (22, 35, 63), CYAN if primary else LINE, 1, 10)
    text(d, ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), label, 15, (255, 255, 255), True, "mm")

def bot_card(d, box, seat, playing, name, desc, score, total, cap, bid_label, color, winner):
    rr(d, box, PANEL2, GOOD if winner else LINE, 3 if winner else 2, 18)
    d.rectangle([box[0] + 14, box[1], box[2] - 14, box[1] + 5], fill=color)
    cx = (box[0] + box[2]) / 2
    text(d, (cx, box[1] + 22), f"SEAT {seat}" + (" · TIE PRIORITY" if seat == 0 else "") +
         f" · PLAYING {playing} OF 2", 11.5, MUTED, True, "ma")
    d.ellipse([cx - 34, box[1] + 46, cx + 34, box[1] + 114], fill=(22, 35, 63), outline=color, width=2)
    text(d, (cx, box[1] + 80), name[:2].upper(), 26, color, True, "mm")
    text(d, (cx, box[1] + 126), name, 26, color, True, "ma")
    for i, line in enumerate(textwrap.wrap(desc, 34)[:2]):
        text(d, (cx, box[1] + 160 + i * 17), line, 12.5, MUTED, False, "ma")
    text(d, (cx, box[1] + 200), str(score), 46, INK, True, "ma")
    text(d, (cx, box[1] + 252), f"pts this playing · {total} total", 13, MUTED, False, "ma")
    px = cx - 24 * 11.5 / 2
    for i in range(24):
        rr(d, [px + i * 11.5, box[1] + 282, px + i * 11.5 + 9, box[1] + 298],
           color if i < cap else (28, 43, 77), LINE, 1, 3)
    text(d, (cx, box[1] + 308), f"Capacity left: {cap} / 24", 13.5, (200, 214, 245), False, "ma")
    w = d.textlength(bid_label, font=font(17, True)) + 38
    rr(d, [cx - w / 2, box[1] + 336, cx + w / 2, box[1] + 374],
       (18, 60, 44) if winner else (22, 35, 63), GOOD if winner else LINE, 1, 19)
    text(d, (cx, box[1] + 355), bid_label, 17, (143, 245, 198) if winner else MUTED, True, "mm")

def stage(d, duel, step, y=196):
    e = duel["entries"][step - 1]
    playing = e["playing"]
    names = {b["id"]: b["name"] for b in duel["bots"]}
    descs = {"taktik": "Adapts its margin to remaining capacity and orders left.",
             "learner": "Learns opponent habits, undercuts the prediction."}
    colors = {duel["bots"][0]["id"]: CYAN, duel["bots"][1]["id"]: ROSE}
    for seat in (0, 1):
        bid = e["bids"][seat]
        label = "PASS" if bid is None else f"bid {bid}" + (
            f" · +{e['points']} pts" if e["winnerSeat"] == seat else "")
        ident = 0 if e["seatBots"][seat] == duel["bots"][0]["id"] else 1
        box = [36, y, 396, y + 392] if seat == 0 else [884, y, 1244, y + 392]
        bot_card(d, box, seat, playing, names[e["seatBots"][seat]],
                 descs.get(e["seatBots"][seat], ""), e["scoreAfter"][seat],
                 e["totalsAfter"][ident], e["capacityAfter"][seat], label,
                 colors[e["seatBots"][seat]], e["winnerSeat"] == seat)
    box = [412, y, 868, y + 392]
    rr(d, box, (16, 32, 66), (53, 80, 127), 2, 18)
    cx = 640
    tag = f"PLAYING {playing} OF 2" + (" · SEATS SWAPPED" if playing == 2 else "")
    w = d.textlength(tag, font=font(12, True)) + 28
    rr(d, [cx - w / 2, y + 18, cx + w / 2, y + 44], AMBER, AMBER, 1, 13)
    text(d, (cx, y + 31), tag, 12, (11, 21, 41), True, "mm")
    rr(d, [cx - 30, y + 58, cx + 30, y + 112], (146, 96, 44), AMBER, 2, 8)
    d.line([cx, y + 58, cx, y + 112], fill=AMBER, width=3)
    text(d, (cx, y + 126), f"Order {e['order']} / 30", 21, INK, True, "ma")
    text(d, (cx, y + 156), f"Size {e['size']} capacity · ceiling {e['ceiling']} pts · cost {e['cost']} pts",
         16.5, (220, 230, 255), False, "ma")
    text(d, (cx, y + 184), f"{duel['bots'][0]['name']} vs {duel['bots'][1]['name']}", 15, MUTED, False, "ma")
    verdict = (f"{names[e['winner']]} takes order {e['order']} (+{e['points']} pts)"
               if e["winner"] else f"Order {e['order']}: nobody wins it.")
    text(d, (cx, y + 212), verdict, 17,
         colors.get(e["winner"], MUTED), True, "ma")
    rr(d, [box[0] + 22, y + 244, box[2] - 22, y + 304], (5, 10, 22), (46, 74, 125), 1, 12)
    text(d, (cx, y + 256), f"seed  {duel['seed']}", 17, AMBER, True, "ma", mono(17, True))
    text(d, (cx, y + 280), f"duel-log hash  {duel['hash']}", 17, CYAN, True, "ma", mono(17, True))
    for p in (1, 2):
        yy = y + 316 + (p - 1) * 38
        text(d, (box[0] + 22, yy), f"PLAYING {p}" + (" — SEATS AS DRAWN" if p == 1 else " — SEATS SWAPPED"),
             10.5, MUTED, True)
        for i in range(30):
            en = duel["entries"][(p - 1) * 30 + i]
            idx = (p - 1) * 30 + i + 1
            fill = (16, 29, 56)
            if idx <= step:
                fill = (42, 51, 80) if en["winner"] is None else colors[en["winner"]]
            x0 = box[0] + 22 + i * 13.7
            rr(d, [x0, yy + 16, x0 + 11, yy + 30], fill,
               AMBER if idx == step else LINE, 2 if idx == step else 1, 3)

def transport(d, step, y=606):
    rr(d, [36, y, W - 36, y + 62], PANEL)
    button(d, [54, y + 14, 170, y + 48], "Step back")
    button(d, [182, y + 14, 292, y + 48], "Play", True)
    button(d, [304, y + 14, 452, y + 48], "Step forward")
    d.line([476, y + 31, 1050, y + 31], fill=LINE, width=5)
    d.line([476, y + 31, 476 + 574 * step / 60, y + 31], fill=CYAN, width=5)
    kx = 476 + 574 * step / 60
    d.ellipse([kx - 10, y + 21, kx + 10, y + 41], fill=CYAN)
    text(d, (1070, y + 31), f"Order {step} / 60", 16, INK, True, "lm")

def save(im, name):
    path = ROOT / "screenshots" / name
    im.save(path, optimize=True)
    print(name, path.stat().st_size, "bytes")

duel = data["duel"]
# 1 · Arena, mid-duel
im, d = canvas(); header(d, "Arena")
x = controls(d, [("Bot A", "Taktik"), ("Bot B", "Learner"), ("Seed", duel["seed"])])
button(d, [x, 128, x + 130, 160], "New duel", True)
button(d, [x + 142, 128, x + 292, 160], "Random seed")
stage(d, duel, 11); transport(d, 11)
text(d, (36, 692), "30 orders · size 1–5 · ceiling 8–28 pts   ·   24 capacity · cost 3/unit   ·   "
       "lowest valid bid wins, tie goes to seat 0   ·   same orders twice, seats swapped", 14, MUTED)
save(im, "1-arena.png")

# 2 · Replay, second playing, with the why panel
im, d = canvas(); header(d, "Replay")
x = controls(d, [("Bot A", "Taktik"), ("Bot B", "Learner"), ("Seed", duel["seed"])])
button(d, [x, 128, x + 150, 160], "Open replay", True)
button(d, [x + 162, 128, x + 312, 160], "Use arena duel")
stage(d, duel, 41, y=188)
e = duel["entries"][40]
rr(d, [36, 596, W - 36, 762], PANEL)
names = {b["id"]: b["name"] for b in duel["bots"]}
text(d, (58, 614), f"Playing {e['playing']}, order {e['order']} — " +
     (f"{names[e['winner']]} wins +{e['points']} pts" if e["winner"] else "no winner"), 18, INK, True)
lines = [f"Why: {e['reason']}.",
         f"Seed {duel['seed']} · log hash {duel['hash']} — re-open this duel from its seed and the hash must match."]
for i, line in enumerate(lines):
    for j, part in enumerate(textwrap.wrap(line, 108)):
        text(d, (58, 648 + (i * 2 + j) * 26), part, 16, (200, 214, 245))
save(im, "2-replay.png")

# 3 · Leaderboard
im, d = canvas(); header(d, "Leaderboard")
rr(d, [36, 96, W - 36, 176], PANEL)
text(d, (58, 112), "Round-robin league", 20, INK, True)
text(d, (58, 142), "Every bot meets every other bot — both seat orders, seeds league-1 … league-5. "
       "Win = 3 pts, draw = 1 pt.", 14.5, MUTED)
button(d, [W - 216, 116, W - 58, 156], "Run league", True)
rows = data["league"]["rows"]
rr(d, [36, 192, W - 36, 740], PANEL)
text(d, (58, 210), f"{data['league']['duels']} duels · {len(rows)} bots · fully deterministic — "
       "run it twice, get the same table.", 14.5, MUTED)
cols = [(58, "#"), (110, "BOT"), (330, "PLAYED"), (440, "W"), (500, "D"), (560, "L"),
        (630, "POINTS"), (760, ""), (960, "AVG SCORE"), (1090, "AVG MARGIN")]
for cx, label in cols: text(d, (cx, 248), label, 12, MUTED, True)
maxpts = max(r["points"] for r in rows)
for i, r in enumerate(rows):
    y = 282 + i * 62
    if i: d.line([58, y - 14, W - 58, y - 14], fill=LINE, width=1)
    text(d, (58, y), ["1", "2", "3"][i] if i < 3 else str(i + 1), 17,
         AMBER if i < 3 else MUTED, True)
    text(d, (110, y), r["name"], 18, INK, True)
    for cx, v in [(330, r["played"]), (440, r["won"]), (500, r["drawn"]), (560, r["lost"])]:
        text(d, (cx, y), str(v), 16, (200, 214, 245))
    text(d, (630, y), str(r["points"]), 18, INK, True)
    rr(d, [760, y + 4, 930, y + 16], (22, 35, 63), LINE, 1, 6)
    rr(d, [760, y + 4, 760 + max(18, 170 * r["points"] / maxpts), y + 16], CYAN, CYAN, 1, 6)
    text(d, (960, y), f"{r['avgScore']:.1f}", 16, (200, 214, 245))
    text(d, (1090, y), f"{r['avgMargin']:+.1f}", 16, GOOD if r["avgMargin"] >= 0 else ROSE, True)
save(im, "3-leaderboard.png")

# 4 · Version comparison
im, d = canvas(); header(d, "Version compare")
x = controls(d, [("Version X", "Taktik"), ("Version Y", "Taktik v2"),
                 ("Seeds", "cmp-1,cmp-2,cmp-3,cmp-4,cmp-5")])
button(d, [x, 128, x + 190, 160], "Compare versions", True)
cmp_ = data["compare"]
rr(d, [36, 188, W - 36, 762], PANEL)
diff = cmp_["totY"] - cmp_["totX"]
text(d, (58, 206), f"Taktik scored {cmp_['totX']} · Taktik v2 scored {cmp_['totY']} against "
     "Sprint, Marge, Learner on 5 seeds", 17, INK, True)
text(d, (58, 234), f"Taktik v2 is {diff:+d} points vs Taktik — every order whose outcome "
     f"changed ({cmp_['changedTotal']}) is listed in the app.", 15,
     GOOD if diff > 0 else ROSE if diff < 0 else MUTED, True)
cols = [(58, "OPPONENT"), (240, "SEED"), (380, "TAKTIK (SCORE)"), (620, "TAKTIK V2 (SCORE)"), (880, "Δ SCORE")]
for cx, label in cols: text(d, (cx, 272), label, 12, MUTED, True)
for i, r in enumerate(cmp_["rows"][:8]):
    y = 300 + i * 34
    if i: d.line([58, y - 8, W - 58, y - 8], fill=LINE, width=1)
    text(d, (58, y), r["opp"], 15.5, INK, True)
    text(d, (240, y), r["seed"], 15.5, MUTED)
    text(d, (380, y), f"{r['x'][0]}–{r['x'][1]}", 15.5, (200, 214, 245))
    text(d, (620, y), f"{r['y'][0]}–{r['y'][1]}", 15.5, (200, 214, 245))
    text(d, (880, y), f"{r['diff']:+d}", 15.5,
         GOOD if r["diff"] > 0 else ROSE if r["diff"] < 0 else MUTED, True)
y = 300 + 8 * 34 + 18
text(d, (58, y), f"Orders whose outcome changed ({cmp_['changedTotal']}) — first ones:", 16, INK, True)
for i, c in enumerate(cmp_["changed"][:4]):
    yy = y + 34 + i * 32
    text(d, (58, yy), f"{c['opp']} · {c['seed']} · order {c['playing']}.{c['order']} · "
         f"{c['size']} cap, ceiling {c['ceiling']} · Taktik bid {c['xBid'] if c['xBid'] is not None else 'pass'} -> {c['xOut']} · "
         f"v2 bid {c['yBid'] if c['yBid'] is not None else 'pass'} -> {c['yOut']}", 15, (200, 214, 245))
save(im, "4-compare.png")
print("duel seed", duel["seed"], "hash", duel["hash"], "totals", duel["totals"])
