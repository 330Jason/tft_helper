#!/usr/bin/env python3
"""Build the site's data files from CommunityDragon (runs daily in GitHub Actions).

Outputs (in site/data/):
  game.json   units, traits, items (components/completed/emblems/radiants/artifacts), augments
  comps.json  comp library: from Riot API stats when there are enough games, otherwise the curated list
  meta.json   set number/name, build time, counts, comp source

Usage:
  python scripts/build_data.py                      # fetch from CommunityDragon
  python scripts/build_data.py --local DIR          # read DIR/en_us.json and DIR/zh_tw.json (tests)
"""
import argparse
import collections
import datetime as dt
import json
import os
import re
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "site", "data")
CONFIG = os.path.join(ROOT, "config")
CDRAGON = os.environ.get("CDRAGON_BASE", "https://raw.communitydragon.org/latest")
ASSET_BASE = CDRAGON + "/game/"

COMPONENTS = [
    "TFT_Item_BFSword", "TFT_Item_RecurveBow", "TFT_Item_NeedlesslyLargeRod",
    "TFT_Item_TearOfTheGoddess", "TFT_Item_ChainVest", "TFT_Item_NegatronCloak",
    "TFT_Item_GiantsBelt", "TFT_Item_SparringGloves", "TFT_Item_Spatula", "TFT_Item_FryingPan",
]


# ---------------------------------------------------------------- helpers
def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "tft-helper-data-bot"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode("utf-8"))


def load_sources(local_dir):
    if local_dir:
        with open(os.path.join(local_dir, "en_us.json"), encoding="utf-8") as f:
            en = json.load(f)
        with open(os.path.join(local_dir, "zh_tw.json"), encoding="utf-8") as f:
            zh = json.load(f)
        meta = {}
        p = os.path.join(local_dir, "content-metadata.json")
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                meta = json.load(f)
        return en, zh, meta
    en = fetch_json(CDRAGON + "/cdragon/tft/en_us.json")
    zh = fetch_json(CDRAGON + "/cdragon/tft/zh_tw.json")
    try:
        meta = fetch_json(CDRAGON + "/content-metadata.json")
    except Exception:
        meta = {}
    return en, zh, meta


def asset_url(path):
    if not path:
        return ""
    p = path.lower()
    p = re.sub(r"\.(tex|dds)$", ".png", p)
    return ASSET_BASE + p


def norm(s):
    """Loose key for matching names across sources: 'Guinsoo's Rageblade' -> 'guinsoosrageblade'."""
    return re.sub(r"[^0-9a-z]", "", (s or "").lower())


VAR_RE = re.compile(r"@([A-Za-z0-9_.:]+?)(\*100)?@")
TAG_RE = re.compile(r"<[^>]+>")
ICON_RE = re.compile(r"%i:[A-Za-z0-9_]+%")


def fmt_num(v):
    if isinstance(v, (int, float)):
        if abs(v - round(v)) < 1e-6:
            return str(int(round(v)))
        return ("%.2f" % v).rstrip("0").rstrip(".")
    return str(v)


def clean_desc(desc, variables=None):
    """Replace @Var@ placeholders with values and strip markup. variables: dict name->value or list."""
    if not desc:
        return ""
    lookup = {}
    for k, v in (variables or {}).items():
        lookup[k.lower()] = v

    def rep(m):
        key, mult = m.group(1).lower(), m.group(2)
        v = lookup.get(key)
        if v is None:
            return "?"
        if isinstance(v, list):
            vals = [x * 100 if mult else x for x in v if isinstance(x, (int, float))]
            # ability vars: index 0 is unused, 1..3 are star levels
            if len(vals) >= 4:
                vals = vals[1:4]
            uniq = []
            for x in vals:
                if not uniq or abs(uniq[-1] - x) > 1e-9:
                    uniq.append(x)
            return "/".join(fmt_num(x) for x in uniq) if uniq else "?"
        if isinstance(v, (int, float)):
            return fmt_num(v * 100 if mult else v)
        return str(v)

    s = VAR_RE.sub(rep, desc)
    s = s.replace("<br>", "\n").replace("<br/>", "\n").replace("<br />", "\n")
    s = ICON_RE.sub("", s)
    s = TAG_RE.sub("", s)
    s = re.sub(r"\(\s*\)|（\s*）", "", s)
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n\s*\n+", "\n", s)
    return s.strip()


# ---------------------------------------------------------------- set selection
def pick_set(data):
    sets = data.get("setData") or []
    if not sets:
        raise SystemExit("setData missing in CommunityDragon JSON")
    main = [s for s in sets if re.fullmatch(r"TFTSet\d+", s.get("mutator", ""))]
    pool = main or sets
    num = max(s.get("number", 0) for s in pool)
    cands = [s for s in pool if s.get("number") == num]
    cands.sort(key=lambda s: len(s.get("champions") or []), reverse=True)
    return cands[0]


# ---------------------------------------------------------------- extraction
def build_game(en, zh):
    en_set = pick_set(en)
    num = en_set.get("number")
    mutator = en_set.get("mutator")
    zh_set = next((s for s in zh.get("setData", []) if s.get("mutator") == mutator), None) or pick_set(zh)

    zh_traits = {t["apiName"]: t for t in zh_set.get("traits", [])}
    zh_units = {c["apiName"]: c for c in zh_set.get("champions", [])}
    zh_items = {i["apiName"]: i for i in zh.get("items", []) if i.get("apiName")}

    # traits
    traits = []
    en_trait_by_name = {}
    zh_trait_by_name = {}
    for t in en_set.get("traits", []):
        api = t.get("apiName")
        if not api or not t.get("name"):
            continue
        z = zh_traits.get(api, {})
        bps = sorted({e.get("minUnits") for e in t.get("effects", []) if e.get("minUnits")})
        traits.append({
            "id": api,
            "name": z.get("name") or t["name"],
            "en": t["name"],
            "icon": asset_url(t.get("icon")),
            "breakpoints": bps,
            "styles": [e.get("style") for e in sorted(t.get("effects", []), key=lambda e: e.get("minUnits") or 0)],
            "desc": clean_desc(z.get("desc") or t.get("desc"), (t.get("effects") or [{}])[0].get("variables")),
        })
        en_trait_by_name[t["name"]] = api
        if z.get("name"):
            zh_trait_by_name[z["name"]] = api
    trait_ids = {t["id"] for t in traits}

    # units
    units = []
    seen = set()
    for c in en_set.get("champions", []):
        api = c.get("apiName")
        cost = c.get("cost") or 0
        if not api or api in seen or not c.get("name"):
            continue
        tids = [en_trait_by_name.get(n) for n in (c.get("traits") or [])]
        tids = [t for t in tids if t]
        if not tids or not (1 <= cost <= 7):
            continue  # summons, dummies, PvE units
        seen.add(api)
        z = zh_units.get(api, {})
        ab = z.get("ability") or c.get("ability") or {}
        ab_vars = {v.get("name"): v.get("value") for v in (ab.get("variables") or []) if v.get("name")}
        units.append({
            "id": api,
            "name": z.get("name") or c["name"],
            "en": c["name"],
            "cost": cost,
            "traits": tids,
            "icon": asset_url(c.get("squareIcon") or c.get("tileIcon") or c.get("icon")),
            "role": c.get("role") or "",
            "ability": {"name": ab.get("name", ""), "desc": clean_desc(ab.get("desc"), ab_vars)[:600]},
        })

    # items & augments
    set_item_list = set(en_set.get("items") or [])  # present in some CDragon versions
    set_aug_list = set(en_set.get("augments") or [])
    pfx = "TFT%s_" % num
    comp_set = set(COMPONENTS)

    items, augments = [], []
    seen_item_names = {}
    for it in en.get("items", []):
        api = it.get("apiName") or ""
        name = (it.get("name") or "").strip()
        if not api or not name or name.lower().startswith("tft_") or "@" in name:
            continue
        z = zh_items.get(api, {})
        effects = it.get("effects") or {}
        entry = {
            "id": api,
            "name": (z.get("name") or name).strip(),
            "en": name,
            "icon": asset_url(it.get("icon")),
            "desc": clean_desc(z.get("desc") or it.get("desc"), effects)[:500],
        }
        comp = it.get("composition") or []
        assoc = [a for a in (it.get("associatedTraits") or []) if a]
        assoc_ids = []
        for a in assoc:
            if a in trait_ids:
                assoc_ids.append(a)
            elif a in en_trait_by_name:
                assoc_ids.append(en_trait_by_name[a])
            elif a in zh_trait_by_name:
                assoc_ids.append(zh_trait_by_name[a])

        if "Augment" in api:
            in_set = (api in set_aug_list) if set_aug_list else (api.startswith(pfx) or api.startswith("TFT_Augment_"))
            if not in_set:
                continue
            m = re.search(r"(?:_|\b)(I{1,3})$", api)
            entry["tier"] = len(m.group(1)) if m else None
            entry["traits"] = assoc_ids
            augments.append(entry)
            continue

        kind = None
        if api in comp_set:
            kind = "component"
        elif "Emblem" in api:
            if assoc_ids or api.startswith(pfx):
                kind = "emblem"
        elif "Radiant" in api:
            kind = "radiant"
        elif "Artifact" in api or "Ornn" in api:
            kind = "artifact"
        elif len(comp) == 2 and all(c in comp_set for c in comp) and api.startswith("TFT_Item_"):
            kind = "completed"
        if not kind:
            continue
        if set_item_list and kind in ("radiant", "artifact", "emblem") and api not in set_item_list:
            continue
        if kind == "emblem" and assoc_ids and not any(a in trait_ids for a in assoc_ids):
            continue
        entry["kind"] = kind
        if len(comp) == 2:
            entry["recipe"] = comp
        if assoc_ids:
            entry["trait"] = assoc_ids[0]
        # one entry per (kind, name): keep the newest-looking apiName
        key = (kind, norm(name))
        prev = seen_item_names.get(key)
        if prev is not None:
            if rank_api(api, num) > rank_api(items[prev]["id"], num):
                items[prev] = entry
            continue
        seen_item_names[key] = len(items)
        items.append(entry)

    # radiant -> base item link (for matching recommended items)
    by_norm = {norm(i["en"]): i["id"] for i in items if i["kind"] == "completed"}
    for i in items:
        if i["kind"] == "radiant":
            base = re.sub(r"(?i)^radiant\s+|\s*\(radiant\)$", "", i["en"])
            if norm(base) in by_norm:
                i["base"] = by_norm[norm(base)]

    # augments: dedupe by name, prefer set-specific
    aug_seen = {}
    aug_out = []
    for a in augments:
        k = norm(a["en"])
        if k in aug_seen:
            if rank_api(a["id"], num) > rank_api(aug_out[aug_seen[k]]["id"], num):
                aug_out[aug_seen[k]] = a
            continue
        aug_seen[k] = len(aug_out)
        aug_out.append(a)

    units.sort(key=lambda u: (u["cost"], u["en"]))
    traits.sort(key=lambda t: t["en"])
    order = {"component": 0, "completed": 1, "emblem": 2, "radiant": 3, "artifact": 4}
    items.sort(key=lambda i: (order[i["kind"]], i["en"]))
    aug_out.sort(key=lambda a: a["en"])
    return {
        "set": {"number": num, "mutator": mutator, "name": zh_set.get("name") or en_set.get("name")},
        "units": units, "traits": traits, "items": items, "augments": aug_out,
    }


def rank_api(api, num):
    """Higher = more likely the current version of an item."""
    m = re.match(r"TFT(\d+)_", api)
    if m:
        return int(m.group(1)) + (100 if int(m.group(1)) == num else 0)
    return 50 if api.startswith("TFT_") else 0


# ---------------------------------------------------------------- comps
def resolve_curated(game):
    path = os.path.join(CONFIG, "curated_comps.json")
    with open(path, encoding="utf-8") as f:
        cur = json.load(f)
    units_by_name = {}
    for u in game["units"]:
        units_by_name.setdefault(norm(u["en"]), []).append(u)
    trait_by_name = {norm(t["en"]): t["id"] for t in game["traits"]}
    item_by_name = {}
    for i in game["items"]:
        if i["kind"] in ("completed", "component", "emblem", "artifact"):
            item_by_name.setdefault(norm(i["en"]), i["id"])
    trait_name_of = {t["id"]: t["en"] for t in game["traits"]}

    missing = set()

    def unit_id(spec):
        name, _, trait = spec.partition("@")
        cands = units_by_name.get(norm(name), [])
        if trait:
            cands = [u for u in cands if any(norm(trait_name_of.get(t, "")) == norm(trait) for t in u["traits"])]
        if not cands:
            missing.add("unit:" + spec)
            return None
        return cands[0]["id"]

    def item_id(name):
        i = item_by_name.get(norm(name))
        if not i:
            missing.add("item:" + name)
        return i

    comps = []
    for c in cur["comps"]:
        units = []
        roles = {}
        for n, its in (c.get("carries") or {}).items():
            roles[n] = ("carry", its)
        for n, its in (c.get("tanks") or {}).items():
            roles[n] = ("tank", its)
        for spec in c["units"]:
            uid = unit_id(spec)
            if not uid:
                continue
            role, its = roles.get(spec, ("core", []))
            units.append({"id": uid, "role": role, "items": [x for x in (item_id(n) for n in its) if x]})
        tids = []
        for tn in c.get("traits", []):
            t = trait_by_name.get(norm(tn))
            if t:
                tids.append(t)
            else:
                missing.add("trait:" + tn)
        if len([u for u in units if u["role"] == "carry"]) == 0 or len(units) < 5:
            print("  ! dropping curated comp %s (too few units resolved)" % c["id"], file=sys.stderr)
            continue
        comps.append({
            "id": c["id"], "traits": tids, "tier": c.get("tier"), "avgPlace": c.get("avgPlace"),
            "style": c.get("style"), "units": units,
        })
    return {"source": "curated", "sourceNote": cur.get("source"), "patch": cur.get("patch"),
            "comps": comps, "unresolved": sorted(missing)}


def load_riot_comps(game):
    p = os.path.join(OUT, "stats.json")
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as f:
        stats = json.load(f)
    if stats.get("set") != game["set"]["number"]:
        return None
    comps = stats.get("comps") or []
    if len(comps) < 8:
        return None
    known = {u["id"] for u in game["units"]}
    for c in comps:
        c["units"] = [u for u in c["units"] if u["id"] in known]
    return {"source": "riot", "patch": stats.get("version"), "games": stats.get("boards"),
            "comps": comps, "unresolved": []}


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--local", help="directory with en_us.json/zh_tw.json instead of downloading")
    args = ap.parse_args()

    en, zh, cmeta = load_sources(args.local)
    write_diagnostics(en)
    game = build_game(en, zh)
    counts = {
        "units": len(game["units"]), "traits": len(game["traits"]), "augments": len(game["augments"]),
        **{k: sum(1 for i in game["items"] if i["kind"] == k)
           for k in ("component", "completed", "emblem", "radiant", "artifact")},
    }
    print("Set %s (%s): %s" % (game["set"]["number"], game["set"]["mutator"], json.dumps(counts)))
    if counts["units"] < 20 or counts["completed"] < 20:
        raise SystemExit("Sanity check failed (too few units/items) - keeping previous data")

    comps = load_riot_comps(game) or resolve_curated(game)
    if comps["unresolved"]:
        print("  unresolved names in comp library: %s" % ", ".join(comps["unresolved"]))
    print("Comps: %d (%s)" % (len(comps["comps"]), comps["source"]))

    os.makedirs(OUT, exist_ok=True)
    tz = dt.timezone(dt.timedelta(hours=8))
    meta = {
        "set": game["set"],
        "gameVersion": cmeta.get("version", ""),
        "builtAt": dt.datetime.now(tz).isoformat(timespec="minutes"),
        "counts": counts,
        "compSource": comps["source"],
        "compPatch": comps.get("patch"),
        "compNote": comps.get("sourceNote"),
        "compGames": comps.get("games"),
    }
    write(os.path.join(OUT, "game.json"), game)
    write(os.path.join(OUT, "comps.json"), comps)
    write(os.path.join(OUT, "meta.json"), meta)


def write_diagnostics(en):
    """Small summary of the raw CommunityDragon file, committed for debugging parser issues."""
    sets = []
    for s in en.get("setData") or []:
        sets.append({
            "mutator": s.get("mutator"), "number": s.get("number"), "name": s.get("name"),
            "keys": sorted(s.keys()), "champions": len(s.get("champions") or []),
            "sampleChampions": [c.get("apiName") for c in (s.get("champions") or [])[:6]],
            "traits": len(s.get("traits") or []),
            "augments": len(s.get("augments") or []) if isinstance(s.get("augments"), list) else s.get("augments"),
            "items": len(s.get("items") or []) if isinstance(s.get("items"), list) else s.get("items"),
        })
    prefixes = collections.Counter()
    samples = collections.defaultdict(list)
    for it in en.get("items") or []:
        api = it.get("apiName") or ""
        m = re.match(r"(TFT\d*_[A-Za-z]+_?)", api)
        p = m.group(1) if m else api[:12]
        prefixes[p] += 1
        if len(samples[p]) < 12:
            samples[p].append([api, it.get("name"), bool(it.get("icon")), len(it.get("composition") or [])])
    sets_top = en.get("sets")
    diag = {"topKeys": sorted(en.keys()), "setData": sets,
            "sets": {k: {"name": v.get("name"), "champions": len(v.get("champions") or []), "traits": len(v.get("traits") or [])}
                     for k, v in (sets_top or {}).items()} if isinstance(sets_top, dict) else None,
            "itemPrefixes": prefixes.most_common(60), "itemSamples": samples}
    os.makedirs(os.path.join(ROOT, "debug"), exist_ok=True)
    with open(os.path.join(ROOT, "debug", "cdragon_summary.json"), "w", encoding="utf-8") as f:
        json.dump(diag, f, ensure_ascii=False, indent=1)


def write(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
