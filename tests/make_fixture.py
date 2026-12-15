#!/usr/bin/env python3
"""Generate a small CommunityDragon-shaped fixture (en_us.json / zh_tw.json) for offline tests.
Names follow Set 19; ids/traits are made up where unknown. Not real game data."""
import json, os, random, sys

out = sys.argv[1] if len(sys.argv) > 1 else "tests/fixture"
DD = "--ddragon" in sys.argv  # mimic late 2026: CommunityDragon stuck on Set 18, Data Dragon has Set 19
os.makedirs(out, exist_ok=True)
random.seed(19)

TRAITS = ["Classical", "Jazz", "Beach Pop", "Choreographer", "Swiftstriker", "Trickshot", "Hyperpop",
          "Bodyguard", "Pentakill", "Slayer", "Prodigy", "Renegade", "Illbeats", "Ionic Spark", "Gu Feng",
          "Rock", "Heartsteel", "K/DA", "Juggernaut", "Frontman", "True Damage", "Hitmaker"]
ZH_T = {"Classical": "古典樂", "Jazz": "爵士", "Beach Pop": "海灘流行", "Choreographer": "編舞家",
        "Swiftstriker": "迅擊者", "Trickshot": "神射手", "Hyperpop": "超流行", "Bodyguard": "保鑣",
        "Pentakill": "五殺", "Slayer": "殺戮者", "Prodigy": "神童", "Renegade": "叛逆者", "Illbeats": "病態節奏",
        "Ionic Spark": "離子火花", "Gu Feng": "古風", "Rock": "搖滾", "Heartsteel": "心之鋼", "K/DA": "K/DA",
        "Juggernaut": "主宰", "Frontman": "主唱", "True Damage": "真實傷害", "Hitmaker": "金曲製作人"}

UNITS = [  # name, cost, traits
    ("Ziggs", 1, ["Hyperpop", "Beach Pop"]), ("Kobuko", 1, ["Hyperpop", "Bodyguard"]), ("Olaf", 1, ["Pentakill", "Swiftstriker"]),
    ("Taric", 1, ["Beach Pop", "Juggernaut"]), ("Neeko", 1, ["K/DA", "Prodigy"]), ("Gnar", 1, ["Pentakill", "Trickshot"]),
    ("Kennen", 1, ["True Damage", "Bodyguard"]), ("Lillia", 1, ["K/DA", "Bodyguard"]), ("Kayn", 1, ["Slayer", "Heartsteel"]),
    ("Sett", 1, ["Heartsteel", "Frontman"]), ("Elise", 1, ["Ionic Spark"]), ("Zoe", 1, ["Beach Pop"]), ("Katarina", 1, ["Slayer"]),
    ("Annie", 2, ["Jazz", "Ionic Spark", "Juggernaut"]), ("Ashe", 2, ["Beach Pop", "Swiftstriker"]), ("Lulu", 2, ["Hyperpop", "Beach Pop"]),
    ("Lucian", 2, ["Jazz", "Classical"]), ("Nasus", 2, ["Classical", "Bodyguard"]), ("Jax", 2, ["Bodyguard", "Swiftstriker"]),
    ("Seraphine", 2, ["Hyperpop", "K/DA"]), ("Tristana", 2, ["Hyperpop"]), ("Qiyana", 2, ["Renegade"]), ("Karthus", 2, ["Pentakill", "Juggernaut"]),
    ("Illaoi", 2, ["Beach Pop", "Illbeats"]), ("Renekton", 2, ["Beach Pop", "Swiftstriker"]), ("Gragas", 2, ["Renegade", "K/DA"]),
    ("Camille", 2, ["Slayer"]), ("Ezreal", 2, ["Heartsteel"]), ("Lux", 2, ["Prodigy"]), ("Renata Glasc", 2, ["Bodyguard"]),
    ("Galio", 3, ["Jazz", "Swiftstriker"]), ("K'Sante", 3, ["Classical", "Choreographer", "Bodyguard"]), ("Swain", 3, ["Pentakill", "Rock"]),
    ("Braum", 3, ["Jazz", "Juggernaut"]), ("Malzahar", 3, ["Prodigy", "Choreographer"]), ("Viego", 3, ["Slayer", "Choreographer"]),
    ("Syndra", 3, ["Beach Pop"]), ("Draven", 3, ["Illbeats"]), ("Kai'Sa", 3, ["K/DA", "Illbeats"]), ("Amumu", 3, ["Slayer", "Prodigy"]),
    ("Ekko", 3, ["True Damage", "Prodigy"]), ("Evelynn", 3, ["K/DA", "Renegade"]), ("Bard", 3, ["Swiftstriker", "Rock"]), ("Tibbers", 3, ["Ionic Spark"]),
    ("Jhin", 4, ["Classical"]), ("Thresh", 4, ["Classical", "Frontman"]), ("Mel", 4, ["Jazz", "Swiftstriker"]), ("Ahri", 4, ["Choreographer"]),
    ("Alune", 4, ["Choreographer", "Prodigy"]), ("Garen", 4, ["Choreographer", "Hyperpop"]), ("Leona", 4, ["Bodyguard", "K/DA"]),
    ("Yone", 4, ["Slayer", "Heartsteel"]), ("Jinx", 4, ["Jazz", "Ionic Spark", "Hitmaker"]), ("Yuumi", 4, ["Jazz", "Beach Pop"]),
    ("Shyvana", 4, ["Jazz", "Ionic Spark"]), ("Kayle", 4, ["Swiftstriker", "Pentakill"]), ("Yorick", 4, ["Pentakill", "Beach Pop"]),
    ("Locke", 4, ["Swiftstriker", "Rock"]), ("Vayne", 4, ["Trickshot"]), ("Zac", 4, ["Beach Pop", "Trickshot"]), ("Graves", 4, ["Trickshot", "Renegade"]),
    ("Aurora", 4, ["Ionic Spark", "Rock"]), ("Xayah", 4, ["Gu Feng"]), ("Wukong", 4, ["Gu Feng"]), ("Alistar", 4, ["Rock"]),
    ("Vladimir", 5, ["Classical"]), ("Taliyah", 5, ["Beach Pop"]), ("Dr. Mundo", 5, ["Choreographer", "Gu Feng"]), ("Pyke", 5, ["Trickshot", "Rock"]),
    ("Twisted Fate", 5, ["Trickshot", "Illbeats"]), ("Nidalee", 5, ["Hyperpop"]), ("Teemo", 5, ["Hyperpop"]), ("Vi", 5, ["Bodyguard", "Juggernaut"]),
    ("Miss Fortune", 5, ["Ionic Spark", "Gu Feng"]), ("Mordekaiser", 5, ["Pentakill"]), ("Akali", 5, ["K/DA"]), ("Akali", 5, ["True Damage"]),
    ("Smeech", 7, ["Jazz", "Swiftstriker"]),
    ("Training Dummy", 1, []), ("Big Krug", 8, ["Rock"]),
]

COMPLETED = {
    "Deathblade": ("BFSword", "BFSword"), "Infinity Edge": ("BFSword", "SparringGloves"), "Last Whisper": ("RecurveBow", "SparringGloves"),
    "Guinsoo's Rageblade": ("RecurveBow", "NeedlesslyLargeRod"), "Kraken's Fury": ("BFSword", "RecurveBow"),
    "Jeweled Gauntlet": ("NeedlesslyLargeRod", "SparringGloves"), "Rabadon's Deathcap": ("NeedlesslyLargeRod", "NeedlesslyLargeRod"),
    "Spear of Shojin": ("BFSword", "TearOfTheGoddess"), "Morellonomicon": ("NeedlesslyLargeRod", "GiantsBelt"),
    "Blue Buff": ("TearOfTheGoddess", "TearOfTheGoddess"), "Adaptive Helm": ("NegatronCloak", "TearOfTheGoddess"),
    "Void Staff": ("TearOfTheGoddess", "RecurveBow"), "Archangel's Staff": ("NeedlesslyLargeRod", "TearOfTheGoddess"),
    "Striker's Flail": ("TearOfTheGoddess", "SparringGloves"), "Hand of Justice": ("TearOfTheGoddess", "SparringGloves"),
    "Crownguard": ("NeedlesslyLargeRod", "ChainVest"), "Gargoyle Stoneplate": ("ChainVest", "NegatronCloak"),
    "Spirit Visage": ("NegatronCloak", "GiantsBelt"), "Warmog's Armor": ("GiantsBelt", "GiantsBelt"),
    "Sterak's Gage": ("BFSword", "GiantsBelt"), "Edge of Night": ("BFSword", "ChainVest"), "Bloodthirster": ("BFSword", "NegatronCloak"),
    "Titan's Resolve": ("RecurveBow", "ChainVest"), "Protector's Vow": ("ChainVest", "TearOfTheGoddess"),
    "Red Buff": ("RecurveBow", "RecurveBow"), "Nashor's Tooth": ("RecurveBow", "GiantsBelt"),
    "Hextech Gunblade": ("BFSword", "NeedlesslyLargeRod"), "Thief's Gloves": ("SparringGloves", "SparringGloves"),
    "Sunfire Cape": ("ChainVest", "GiantsBelt"), "Ionic Spark": ("NeedlesslyLargeRod", "NegatronCloak"),
    "Evenshroud": ("NegatronCloak", "GiantsBelt"), "Dragon's Claw": ("NegatronCloak", "NegatronCloak"),
    "Bramble Vest": ("ChainVest", "ChainVest"), "Quicksilver": ("SparringGloves", "NegatronCloak"),
    "Tactician's Crown": ("Spatula", "Spatula"),
}
ZH_I = {"Deathblade": "死亡之刃", "Infinity Edge": "無盡之刃", "Last Whisper": "最後的低語", "Guinsoo's Rageblade": "鬼索的狂暴之刃",
        "Jeweled Gauntlet": "珠光護手", "Blue Buff": "藍BUFF", "Gargoyle Stoneplate": "石像鬼石板甲", "Warmog's Armor": "狂徒鎧甲"}
COMP_EN = {"BFSword": "B.F. Sword", "RecurveBow": "Recurve Bow", "NeedlesslyLargeRod": "Needlessly Large Rod",
           "TearOfTheGoddess": "Tear of the Goddess", "ChainVest": "Chain Vest", "NegatronCloak": "Negatron Cloak",
           "GiantsBelt": "Giant's Belt", "SparringGloves": "Sparring Gloves", "Spatula": "Spatula", "FryingPan": "Frying Pan"}
ZH_C = {"BFSword": "暴風大劍", "RecurveBow": "反曲之弓", "NeedlesslyLargeRod": "無用大棒", "TearOfTheGoddess": "女神之淚",
        "ChainVest": "鎖子甲", "NegatronCloak": "負極斗篷", "GiantsBelt": "巨人腰帶", "SparringGloves": "拳擊手套",
        "Spatula": "金鏟鏟", "FryingPan": "平底鍋"}


def tex(p):
    return "ASSETS/Maps/TFT/Icons/%s.TFT_Set19.tex" % p


def build(lang):
    zh = lang == "zh"
    tn = lambda t: ZH_T.get(t, t) if zh else t
    traits = []
    for t in TRAITS:
        api = "TFT19_" + t.replace(" ", "").replace("/", "").replace("'", "")
        bps = [2, 4, 6] if t not in ("K/DA", "True Damage") else [3, 5, 7, 10]
        traits.append({"apiName": api, "name": tn(t), "desc": "@MinUnits@ units: +@Bonus*100@% power <br>(%i:scaleAP%)",
                       "effects": [{"minUnits": b, "maxUnits": 25, "style": i + 1, "variables": {"MinUnits": b, "Bonus": 0.1 * (i + 1)}}
                                   for i, b in enumerate(bps)],
                       "icon": "ASSETS/UX/TraitIcons/Trait_Icon_19_%s.TFT_Set19.tex" % api})
    champs = []
    for idx, (n, cost, ts) in enumerate(UNITS):
        api = "TFT19_" + n.replace(" ", "").replace("'", "").replace(".", "")
        if n == "Akali":
            api += "_" + ts[0].replace("/", "").replace(" ", "")
        champs.append({"apiName": api, "characterName": api, "cost": cost, "name": ("中" + n) if zh else n,
                       "traits": [tn(t) for t in ts], "squareIcon": "ASSETS/Characters/%s/HUD/%s_Square.TFT_Set19.tex" % (api, api),
                       "ability": {"name": "Skill " + n, "desc": "Deal @Damage@ damage. <magicDamage>Bonus</magicDamage>",
                                   "variables": [{"name": "Damage", "value": [0, 100, 150, 225, 300]}]}})
    items = []
    for k, en in COMP_EN.items():
        items.append({"apiName": "TFT_Item_" + k, "name": ZH_C[k] if zh else en, "composition": [], "desc": "+@AD@ stat",
                      "effects": {"AD": 10}, "icon": tex("Items/" + k), "associatedTraits": []})
    for en, (a, b) in COMPLETED.items():
        api = "TFT_Item_" + en.replace(" ", "").replace("'", "")
        items.append({"apiName": api, "name": (ZH_I.get(en, "中" + en)) if zh else en,
                      "composition": ["TFT_Item_" + a, "TFT_Item_" + b], "desc": "Gain @Stat@ stuff",
                      "effects": {"Stat": 20}, "icon": tex("Items/" + api), "associatedTraits": []})
        # stale old-set duplicate
        if en == "Infinity Edge":
            items.append({"apiName": "TFT4_Item_InfinityEdge", "name": en, "composition": ["TFT_Item_BFSword", "TFT_Item_SparringGloves"],
                          "desc": "", "effects": {}, "icon": tex("Items/old"), "associatedTraits": []})
        if en in ("Infinity Edge", "Blue Buff", "Warmog's Armor"):
            items.append({"apiName": "TFT5_Item_%sRadiant" % api[9:], "name": ("光明" if zh else "Radiant ") + (ZH_I.get(en, en) if zh else en),
                          "composition": [], "desc": "Radiant", "effects": {}, "icon": tex("Items/r"), "associatedTraits": []})
    for t in ["Jazz", "Classical", "Beach Pop", "Swiftstriker"]:
        api = "TFT19_Item_%sEmblemItem" % t.replace(" ", "")
        items.append({"apiName": api, "name": tn(t) + (" 紋章" if zh else " Emblem"), "composition": ["TFT_Item_Spatula", "TFT_Item_BFSword"],
                      "desc": "Holder gains the trait", "effects": {}, "icon": tex("Items/e"),
                      "associatedTraits": ["TFT19_" + t.replace(" ", "")]})
    for n in ["Infinity Force", "Deathfire Grasp", "Hullcrusher"]:
        items.append({"apiName": "TFT_Item_Artifact_" + n.replace(" ", ""), "name": ("神器" + n) if zh else n,
                      "composition": [], "desc": "Artifact", "effects": {}, "icon": tex("Items/a"), "associatedTraits": []})
    augs = [("Jazz Crest", "TFT19_Augment_JazzCrest", ["TFT19_Jazz"]), ("Beach Pop Heart", "TFT19_Augment_BeachPopHeart", ["TFT19_BeachPop"]),
            ("Classical Crown", "TFT19_Augment_ClassicalCrown", ["TFT19_Classical"]), ("Hyperpop Crest", "TFT19_Augment_HyperpopCrest", ["TFT19_Hyperpop"]),
            ("Rich Get Richer", "TFT_Augment_RichGetRicher", []), ("Pandora's Items II", "TFT_Augment_PandorasItems_II", []),
            ("Featherweights III", "TFT_Augment_Featherweights_III", []), ("Old Thing", "TFT9_Augment_OldThing", [])]
    for en, api, ts in augs:
        items.append({"apiName": api, "name": ("中" + en) if zh else en, "composition": [], "desc": "Gain @Gold@ gold",
                      "effects": {"Gold": 10}, "icon": tex("Augments/x"), "associatedTraits": ts})
    random.shuffle(items)
    return {"items": items,
            "setData": [{"mutator": "TFTSet18", "number": 18, "name": "Old", "champions": [], "traits": []},
                        {"mutator": "TFTSet19", "number": 19, "name": "巡迴演唱會" if zh else "Prismatic Tour", "champions": champs, "traits": traits},
                        {"mutator": "TFTSet19_Tutorial", "number": 19, "name": "Tut", "champions": champs[:3], "traits": traits[:2]}],
            "sets": {}}


for lang, fn in (("en", "en_us.json"), ("zh", "zh_tw.json")):
    data = build(lang)
    if DD:
        for sd in data["setData"]:
            if sd["number"] == 19:
                sd["number"], sd["mutator"] = 18, sd["mutator"].replace("19", "18")
    with open(os.path.join(out, fn), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)


def dd_id(n, suffix=""):
    return "DA_" + n.replace(" ", "").replace("'", "").replace(".", "").replace("&", "") + suffix + "19"


def build_dd(lang):
    zh = lang == "zh"
    img = lambda i, g: {"full": i + ".png", "group": g}
    champ, trait, item, aug = {}, {}, {}, {}
    for n, cost, ts in UNITS:
        if not ts or cost > 7:
            continue
        cid = dd_id(n, ts[0].replace("/", "").replace(" ", "") if n == "Akali" else "")
        champ[cid] = {"id": cid, "name": ("中" + n) if zh else n, "tier": cost, "cost": cost, "image": img(cid, "tft-champion")}
    for t in TRAITS:
        tid = dd_id(t)
        trait[tid] = {"id": tid, "name": ZH_T.get(t, t) if zh else t, "image": img(tid, "tft-trait")}
    for k, en in COMP_EN.items():
        iid = "DA_Component_" + k
        item[iid] = {"id": iid, "name": ZH_C[k] if zh else en, "image": img(iid, "tft-item")}
    for en in COMPLETED:
        iid = "DA_" + en.replace(" ", "").replace("'", "")
        item[iid] = {"id": iid, "name": ZH_I.get(en, "中" + en) if zh else en, "image": img(iid, "tft-item")}
    item["DA_InfinityEdgeRadiant"] = {"id": "DA_InfinityEdgeRadiant", "name": "光明無盡之刃" if zh else "Radiant Infinity Edge", "image": img("r", "tft-item")}
    item["DA_Jazz19_Emblem"] = {"id": "DA_Jazz19_Emblem", "name": "爵士紋章" if zh else "Jazz Emblem", "image": img("e", "tft-item")}
    item["DA_Artifact_InfinityForce"] = {"id": "DA_Artifact_InfinityForce", "name": "無盡之力" if zh else "Infinity Force", "image": img("a", "tft-item")}
    item["DA_Bard19_UniqueItem"] = {"id": "DA_Bard19_UniqueItem", "name": "巴德的笛子" if zh else "Bard's Flute", "image": img("u", "tft-item")}
    for aid, en, desc in [("DA_19_JazzCrown", "Jazz Crown", "Gain a Jazz Emblem and a Lucian."),
                          ("DA_19_BeachPopCirclet", "Beach Pop Circlet", "Gain a Beach Pop Emblem."),
                          ("DA_RichGetRicher", "Rich Get Richer", "Gain 12 gold. Your max interest is 7."),
                          ("DA_GlassCannon_Silver", "Glass Cannon I", "Your Rock solid team... gains 10% damage.")]:
        aug[aid] = {"id": aid, "name": ("中" + en) if zh else en, "description": desc, "image": img(aid, "tft-augment")}
    return {"champ": champ, "trait": trait, "item": item, "aug": aug}


if DD:
    for loc, lang in (("en_US", "en"), ("zh_TW", "zh")):
        d = os.path.join(out, "ddragon", loc)
        os.makedirs(d, exist_ok=True)
        data = build_dd(lang)
        for k, fn in (("champ", "tft-champion.json"), ("trait", "tft-trait.json"), ("item", "tft-item.json"), ("aug", "tft-augments.json")):
            with open(os.path.join(d, fn), "w", encoding="utf-8") as f:
                json.dump({"type": fn[:-5], "version": "local", "data": data[k]}, f, ensure_ascii=False)
with open(os.path.join(out, "content-metadata.json"), "w") as f:
    json.dump({"version": "16.24.000.0000"}, f)
print("fixture written to", out)
