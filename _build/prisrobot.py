#!/usr/bin/env python3
"""Prisrobot for bredbaandoverblik.dk.

Robotten opfinder aldrig noget. For hvert tilbud og hver rettelse i
data/manuelle_priser.json åbner den kildens URL og ser, om alle tekststykker i
'robot_tekst' (fx "1000/1000" og "399") stadig står tæt på hinanden på siden.

  Står de der:   aflæsningsdato = i dag, udløb = i dag + 14 dage.
  Står de ikke:  intet ændres. Afvigelsen skrives i data/prisrobot_log.json,
                 og posten falder selv væk ved udløb, hvis ingen retter den.

Sikring: fejler over halvdelen af et selskabs poster, er siden nok lavet om,
og så forlænges intet hos det selskab den nat.

Robotten præsenterer sig ærligt og respekterer robots.txt.
"""
import json
import os
import re
import sys
import time
from datetime import date, timedelta
from urllib import robotparser
from urllib.parse import urlparse

ROD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIL = os.path.join(ROD, "data", "manuelle_priser.json")
LOG = os.path.join(ROD, "data", "prisrobot_log.json")
UA_NAVN = "BredbaandoverblikPrisrobot"
UA = f"Mozilla/5.0 (compatible; {UA_NAVN}/1.0; +https://bredbaandoverblik.dk/om-siden/)"
FORLAENG_DAGE = 14
VINDUE = 400  # tegn, som alle tekststykker skal stå inden for


def flad(t):
    return re.sub(r"\s+", " ", t.replace("\xa0", " "))


def moenster(stykke):
    """'399' må ikke matche '1399'. '1000/1000' må også stå som '1.000/1.000'."""
    s = re.escape(stykke).replace(r"1000", r"1\.?000").replace(r"\ ", r"\s*")
    return re.compile(r"(?<![\d.,])" + s + r"(?![\d])" if stykke[-1].isdigit() else r"(?<![\d.,])" + s, re.I)


def staar_sammen(tekst, stykker):
    ms = [moenster(s) for s in stykker]
    for m0 in ms[0].finditer(tekst):
        fra, til = max(0, m0.start() - VINDUE), m0.end() + VINDUE
        bid = tekst[fra:til]
        if all(m.search(bid) for m in ms[1:]):
            return True
    return False


def hent_tekster(urls):
    from playwright.sync_api import sync_playwright
    tekster, fejl = {}, []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        ctx = b.new_context(user_agent=UA, locale="da-DK", viewport={"width": 1280, "height": 2200})
        for url in sorted(urls):
            p = urlparse(url)
            rp = robotparser.RobotFileParser(f"{p.scheme}://{p.netloc}/robots.txt")
            try:
                rp.read()
                if not rp.can_fetch(UA_NAVN, url):
                    fejl.append({"url": url, "besked": "robots.txt siger nej"})
                    continue
            except Exception:
                pass
            side = ctx.new_page()
            try:
                svar = side.goto(url, wait_until="domcontentloaded", timeout=45000)
                side.wait_for_timeout(6000)
                if not svar or svar.status != 200:
                    raise RuntimeError(f"HTTP {svar.status if svar else '?'}")
                tekster[url] = flad(side.evaluate("document.body ? document.body.innerText : ''"))
            except Exception as f:
                fejl.append({"url": url, "besked": str(f).splitlines()[0][:200]})
            finally:
                side.close()
            time.sleep(2)
        b.close()
    return tekster, fejl


def main():
    d = json.load(open(FIL, encoding="utf-8"))
    poster = [("tilbud", p) for p in d.get("tilbud", [])] + [("rettelse", p) for p in d.get("rettelser", [])]
    poster = [(k, p) for k, p in poster if p.get("robot_tekst") and p.get("url")]
    tekster, fejl = hent_tekster({p["url"] for _, p in poster})

    i_dag = date.today()
    ok, afvig = [], []
    for k, p in poster:
        t = tekster.get(p["url"])
        if t is None:
            continue
        (ok if staar_sammen(t, p["robot_tekst"]) else afvig).append(p)

    pr = {}
    for p in ok:
        pr.setdefault(p["udbyder"], [0, 0])[0] += 1
    for p in ok + afvig:
        pr.setdefault(p["udbyder"], [0, 0])[1] += 1
    forlaenget = 0
    for p in ok:
        n_ok, n_alle = pr[p["udbyder"]]
        if n_ok * 2 < n_alle:
            continue
        if i_dag.isoformat() > p["udloeber"]:
            continue  # udløbne poster vækkes ikke af robotten; dem læser et menneske
        p["aflaest"] = i_dag.isoformat()
        p["udloeber"] = (i_dag + timedelta(days=FORLAENG_DAGE)).isoformat()
        p["aflaest_af"] = "robot"
        forlaenget += 1

    json.dump(d, open(FIL, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log = {"koert": i_dag.isoformat(), "bekraeftet": len(ok), "forlaenget": forlaenget,
           "afvigelser": [{"udbyder": p["udbyder"], "id": p.get("id") or p.get("note"), "url": p["url"],
                           "soegte_efter": p["robot_tekst"]} for p in afvig],
           "kunne_ikke_laeses": fejl}
    json.dump(log, open(LOG, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"Bekræftet {len(ok)}, forlænget {forlaenget}, afvigelser {len(afvig)}, ulæselige sider {len(fejl)}")
    for a in log["afvigelser"]:
        print("AFVIGELSE:", a["udbyder"], a["id"], a["url"])
    for f in fejl:
        print("KUNNE IKKE LÆSES:", f["url"], f["besked"])
    return 1 if afvig or fejl else 0


if __name__ == "__main__":
    if "--test" in sys.argv:
        t = "Waoo Fiber 100 100/100 Mbit/s op til 359.- /md. Waoo Fiber 1000 1000/1000 Mbit/s 399.-"
        assert staar_sammen(t, ["100/100", "359"])
        assert staar_sammen(t, ["1000/1000", "399"])
        assert not staar_sammen(t, ["100/100", "1359"])
        assert staar_sammen("Fiber 1.000/1.000 Mbit 419 kr.", ["1000/1000", "419 kr"])
        print("Test OK")
        sys.exit(0)
    sys.exit(main())
