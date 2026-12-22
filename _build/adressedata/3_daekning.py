"""Dækning pr. teknologi og postnummer, optalt i assets/adr (Bredbåndskortlægningen).
Skriver data/daekning.json, som build.py bruger til forsiden, guiden og CSV-filerne.

    python3 _build/adressedata/3_daekning.py assets/adr data/daekning.json

Profilen pr. adresse er [fiber ned, fiber op, kabel ned, kabel op, xDSL ned, mobil ned, mobil op, fast trådløst ned].
pn: [postnummer, kommune, adresser, fiber, kabel, xdsl, fast trådløst, mobil 1000+, gigabit (fiber/kabel), uden fast forbindelse]
"""
import glob, json, os, sys

adr, ud = sys.argv[1], sys.argv[2]
pn = []
tot = dict.fromkeys(("adresser", "fiber", "kabel", "xdsl", "mobil", "fwa", "ingen_fast", "to_faste", "tre_faste", "kabel_uden_fiber",
                     "kun_xdsl", "gigabit", "kabel_uden_fiber_1000", "fiber_og_kabel", "kabel_hurtigst", "fiber_hurtigst",
                     "fiber_1000", "kabel_1000", "xdsl_100", "mobil_1000", "mobil_200", "ingen_fast_fwa", "ingen_fast_mobil_100"), 0)
for f in sorted(glob.glob(os.path.join(adr, "p", "*.json"))):
    d = json.load(open(f, encoding="utf-8"))
    r = [0] * 8
    for v in d["v"]:
        for h in v[1].split(" "):
            p = d["f"][int(h[h.rfind(":") + 1:])]
            fi, ka, xd, mo, fw = p[0], p[2], p[4], p[5], (p[7] if len(p) > 7 else 0)
            faste = (fi > 0) + (ka > 0) + (xd > 0)
            giga = max(fi, ka) >= 1000
            for i, b in enumerate((1, fi > 0, ka > 0, xd > 0, fw > 0, mo >= 1000, giga, not faste)):
                r[i] += bool(b)
            for k, b in (("adresser", 1), ("fiber", fi > 0), ("kabel", ka > 0), ("xdsl", xd > 0), ("mobil", mo > 0), ("fwa", fw > 0),
                         ("ingen_fast", not faste), ("to_faste", faste >= 2), ("tre_faste", faste == 3), ("kabel_uden_fiber", ka > 0 and fi <= 0),
                         ("kun_xdsl", xd > 0 and faste == 1), ("gigabit", giga), ("kabel_uden_fiber_1000", ka >= 1000 and fi <= 0),
                         ("fiber_og_kabel", fi > 0 and ka > 0), ("kabel_hurtigst", fi > 0 and ka > fi), ("fiber_hurtigst", ka > 0 and fi > ka),
                         ("fiber_1000", fi >= 1000), ("kabel_1000", ka >= 1000), ("xdsl_100", xd >= 100), ("mobil_1000", mo >= 1000),
                         ("mobil_200", mo >= 200), ("ingen_fast_fwa", not faste and fw > 0), ("ingen_fast_mobil_100", not faste and mo >= 100)):
                tot[k] += bool(b)
    pn.append([d["p"], d.get("k", "")] + r)
json.dump({"kilde": "Digitaliseringsstyrelsen, Bredbåndskortlægningen", "tot": tot, "pn": pn},
          open(ud, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(len(pn), "postnumre", json.dumps(tot))
