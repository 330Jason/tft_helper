#!/usr/bin/env python3
"""Collect high-elo TFT boards from the Riot API and turn them into comp/item stats.

Runs only when the RIOT_API_KEY secret is set (see README). Output: site/data/stats.json,
which build_data.py turns into the comp library once there are enough games.

Policy notes (Riot TFT developer policy):
  * No augment win rates / average placements are computed or published. Augments are only
    used to find which augments commonly go with a comp (list of ids, no numbers).
  * Only aggregate stats, no per-player data, is written to the site.

Env:
  RIOT_API_KEY        required
  RIOT_PLATFORMS      default "tw2,kr"         (platform routing values)
  RIOT_TIERS          default "challenger,grandmaster,master"
  MAX_REQUESTS        default 1500 per run     (~25 min with a personal/dev key)
  PLAYERS_PER_RUN     default 80 per platform
"""
import collections
import gzip
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "cache")
OUT = os.path.join(ROOT, "site", "data", "stats.json")

REGION = {"na1": "americas", "br1": "americas", "la1": "americas", "la2": "americas",
          "kr": "asia", "jp1": "asia",
          "euw1": "europe", "eun1": "europe", "tr1": "europe", "ru": "europe", "me1": "europe",
          "oc1": "sea", "ph2": "sea", "sg2": "sea", "th2": "sea", "tw2": "sea", "vn2": "sea"}
RANKED_QUEUE = 1100
TANK_HINTS = ("Warmog", "Gargoyle", "SpiritVisage", "Crownguard", "Bramble", "DragonsClaw", "ProtectorsVow",
              "Redemption", "Sunfire", "Evenshroud", "AdaptiveHelm", "Steadfast", "NightHarvester")


# ---------------------------------------------------------------- API client
class Riot:
    def __init__(self, key, max_requests):
        self.key = key
        self.max = max_requests
        self.used = 0
        self.stamps = collections.deque()
        self.per_2min = int(os.environ.get("RATE_PER_2MIN", "95"))
        self.per_sec = int(os.environ.get("RATE_PER_SEC", "18"))

    def _wait(self):
        while True:
            now = time.time()
            while self.stamps and now - self.stamps[0] > 120:
                self.stamps.popleft()
            last_sec = sum(1 for t in self.stamps if now - t < 1)
            if len(self.stamps) < self.per_2min and last_sec < self.per_sec:
                return
            time.sleep(0.25)

    def get(self, url):
        if self.used >= self.max:
            raise StopIteration("request budget used")
        for attempt in range(4):
            self._wait()
            self.stamps.append(time.time())
            self.used += 1
            req = urllib.request.Request(url, headers={"X-Riot-Token": self.key})
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    return json.loads(r.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    time.sleep(int(e.headers.get("Retry-After", "10")) + 1)
                    continue
                if e.code in (500, 502, 503, 504):
                    time.sleep(2 + attempt * 3)
                    continue
                if e.code in (401, 403):
                    raise SystemExit("Riot API key rejected (%s). Personal/dev keys must be renewed." % e.code)
                return None
            except Exception:
                time.sleep(2)
        return None


# ---------------------------------------------------------------- storage
def load_cache(set_hint=None):
    os.makedirs(CACHE, exist_ok=True)
    seen_path = os.path.join(CACHE, "seen_matches.json")
    seen = set(json.load(open(seen_path))) if os.path.exists(seen_path) else set()
    boards = []
    bp = os.path.join(CACHE, "boards.jsonl.gz")
    if os.path.exists(bp):
        with gzip.open(bp, "rt", encoding="utf-8") as f:
            boards = [json.loads(l) for l in f if l.strip()]
    return seen, boards


def save_cache(seen, boards):
    with open(os.path.join(CACHE, "seen_matches.json"), "w") as f:
        json.dump(sorted(seen)[-60000:], f)
    with gzip.open(os.path.join(CACHE, "boards.jsonl.gz"), "wt", encoding="utf-8") as f:
        for b in boards:
            f.write(json.dumps(b, separators=(",", ":")) + "\n")


def version_of(game_version):
    m = re.search(r"Version (\d+)\.(\d+)", game_version or "")
    return "%s.%s" % (m.group(1), m.group(2)) if m else "?"


def vkey(v):
    try:
        a, b = v.split(".")
        return (int(a), int(b))
    except Exception:
        return (0, 0)


def to_boards(match):
    info = match.get("info") or {}
    if info.get("queue_id") != RANKED_QUEUE:
        return []
    out = []
    ver = version_of(info.get("game_version"))
    for p in info.get("participants", []):
        out.append({
            "m": match["metadata"]["match_id"], "set": info.get("tft_set_number"), "v": ver,
            "p": p.get("placement"), "lvl": p.get("level"),
            "u": [[u.get("character_id"), u.get("tier", 1), u.get("itemNames") or []] for u in p.get("units", [])],
            "t": [[t.get("name"), t.get("num_units", 0), t.get("style", 0), t.get("tier_current", 0), t.get("tier_total", 0)]
                  for t in p.get("traits", []) if t.get("tier_current", 0) > 0],
            "a": p.get("augments") or [],
        })
    return out


# ---------------------------------------------------------------- collection
def collect(riot, platforms, tiers, players_per_run, seen):
    new_boards = []
    try:
        for plat in platforms:
            region = REGION.get(plat)
            if not region:
                print("unknown platform", plat)
                continue
            puuids = []
            for tier in tiers:
                d = riot.get("https://%s.api.riotgames.com/tft/league/v1/%s" % (plat, tier)) or {}
                for e in d.get("entries", []):
                    if e.get("puuid"):
                        puuids.append(e["puuid"])
            random.shuffle(puuids)
            puuids = puuids[:players_per_run]
            print("%s: %d players sampled" % (plat, len(puuids)))
            ids = []
            for pu in puuids:
                r = riot.get("https://%s.api.riotgames.com/tft/match/v1/matches/by-puuid/%s/ids?count=15" % (region, pu)) or []
                ids.extend(i for i in r if i not in seen)
            ids = list(dict.fromkeys(ids))
            print("%s: %d new match ids" % (plat, len(ids)))
            for mid in ids:
                m = riot.get("https://%s.api.riotgames.com/tft/match/v1/matches/%s" % (region, mid))
                seen.add(mid)
                if m:
                    new_boards.extend(to_boards(m))
    except StopIteration:
        print("request budget reached")
    return new_boards


# ---------------------------------------------------------------- aggregation
def is_tank_item(item):
    return any(h in item for h in TANK_HINTS)


def board_key(b):
    units = b["u"]
    if not units:
        return None
    carry = max(units, key=lambda u: (len(u[2]), u[1], 0 if is_tank_item("".join(u[2])) else 1))
    if len(carry[2]) < 2:
        return None
    traits = [t for t in b["t"] if t[4] > 1]  # skip unique traits
    if not traits:
        return None
    main = max(traits, key=lambda t: (t[3] / max(t[4], 1), t[1]))
    return (main[0], carry[0])


def shrink(avg, n, k=40, prior=4.5):
    return (avg * n + prior * k) / (n + k)


def aggregate(boards):
    total = len(boards)
    groups = collections.defaultdict(list)
    for b in boards:
        k = board_key(b)
        if k:
            groups[k].append(b)
    min_games = max(25, int(total * 0.004))
    aug_all = collections.Counter(a for b in boards for a in b["a"])

    comps = []
    for (trait, carry), bs in groups.items():
        n = len(bs)
        if n < min_games:
            continue
        avg = sum(b["p"] for b in bs) / n
        unit_cnt = collections.Counter()
        unit_items = collections.defaultdict(collections.Counter)
        unit_itemized = collections.Counter()
        for b in bs:
            for cid, star, its in b["u"]:
                unit_cnt[cid] += 1
                if its:
                    unit_itemized[cid] += 1
                for it in its:
                    unit_items[cid][it] += 1
        core = [cid for cid, c in unit_cnt.most_common() if c / n >= 0.45][:10]
        if carry not in core:
            core.insert(0, carry)
        units = []
        for cid in core:
            top = [it for it, _ in unit_items[cid].most_common(6) if "Emblem" not in it][:3]
            itemized = unit_itemized[cid] / max(unit_cnt[cid], 1) >= 0.5 and len(top) >= 2
            if cid == carry:
                role = "carry"
            elif itemized and sum(is_tank_item(i) for i in top) >= 2:
                role = "tank"
            elif itemized:
                role = "carry"
            else:
                role = "core"
            units.append({"id": cid, "role": role, "items": top if role != "core" else []})
        trait_cnt = collections.Counter(t[0] for b in bs for t in b["t"] if t[4] > 1)
        traits = [trait] + [t for t, c in trait_cnt.most_common(4) if t != trait and c / n >= 0.6][:2]
        aug_cnt = collections.Counter(a for b in bs for a in b["a"])
        lifts = []
        for a, c in aug_cnt.items():
            if c >= 5:
                lifts.append(((c / n) / (aug_all[a] / total), a))
        lifts.sort(reverse=True)
        adj = shrink(avg, n)
        tier = "S" if adj <= 4.15 else "A" if adj <= 4.35 else "B" if adj <= 4.55 else "C"
        comps.append({
            "id": ("%s-%s" % (trait, carry)).lower(), "traits": traits, "tier": tier,
            "avgPlace": round(avg, 2), "top4": round(sum(1 for b in bs if b["p"] <= 4) / n, 3),
            "games": n, "pick": round(n / total, 4), "units": units,
            "augments": [a for l, a in lifts if l >= 1.5][:8],
        })
    comps.sort(key=lambda c: shrink(c["avgPlace"], c["games"]))
    comps = comps[:40]

    # per-unit item performance (items only; no augment numbers)
    ui = collections.defaultdict(lambda: collections.defaultdict(list))
    ua = collections.defaultdict(list)
    for b in boards:
        for cid, star, its in b["u"]:
            ua[cid].append(b["p"])
            for it in set(its):
                ui[cid][it].append(b["p"])
    unit_items = {}
    for cid, d in ui.items():
        base = sum(ua[cid]) / len(ua[cid])
        rows = []
        for it, ps in d.items():
            if len(ps) >= 20 and "Emblem" not in it:
                rows.append([it, len(ps), round(shrink(sum(ps) / len(ps), len(ps), 30, base) - base, 3)])
        rows.sort(key=lambda r: r[2])
        unit_items[cid] = rows[:8]
    return {"comps": comps, "unitItems": unit_items}


# ---------------------------------------------------------------- main
def main():
    key = os.environ.get("RIOT_API_KEY", "").strip()
    if not key:
        print("RIOT_API_KEY not set - skipping Riot stats (curated comps stay in use).")
        return
    platforms = [p.strip() for p in (os.environ.get("RIOT_PLATFORMS") or "tw2,kr").split(",") if p.strip()]
    tiers = [t.strip() for t in (os.environ.get("RIOT_TIERS") or "challenger,grandmaster,master").split(",") if t.strip()]
    riot = Riot(key, int(os.environ.get("MAX_REQUESTS") or 1500))
    seen, boards = load_cache()
    new = collect(riot, platforms, tiers, int(os.environ.get("PLAYERS_PER_RUN") or 80), seen)
    print("requests used: %d, new boards: %d" % (riot.used, len(new)))
    boards.extend(new)

    if not boards:
        save_cache(seen, boards)
        return
    cur_set = max(b["set"] or 0 for b in boards)
    boards = [b for b in boards if b["set"] == cur_set]
    versions = sorted({b["v"] for b in boards}, key=vkey)
    latest = versions[-1]
    window = [b for b in boards if b["v"] == latest]
    if len(window) < 3000 and len(versions) > 1:  # new patch: blend in the previous one until there's data
        window = [b for b in boards if b["v"] in versions[-2:]]
    # keep at most two versions in the cache
    boards = [b for b in boards if b["v"] in versions[-2:]]
    save_cache(seen, boards)

    agg = aggregate(window)
    out = {"set": cur_set, "version": latest, "boards": len(window), "games": len({b["m"] for b in window}),
           "updated": time.strftime("%Y-%m-%d"), **agg}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print("stats: %d games, %d comps (version %s)" % (out["games"], len(agg["comps"]), latest))


if __name__ == "__main__":
    main()
