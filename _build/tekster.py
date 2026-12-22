# -*- coding: utf-8 -*-
"""Sidernes tekst. Hver side har sin egen tekst. Tal kommer fra data, aldrig fra hukommelsen.

Sprogregler: du-form, jeg (aldrig vi uden for privatlivssiden), ingen lange
tankestreger, og ingen af ordene på listen i validate.py.

Rollefordeling: fiber-søgeord ejes af fibernetoverblik.dk og 5G-søgeord af 5goverblik.dk.
Denne side går efter »bredbånd« på tværs af teknologier og efter kabel.
"""
import os
import datetime as dt
import re
import statistics

SLUTBRUGER = "https://www.lovguiden.dk/loven/slutbrugerbekendtgørelsen/7"
KOBBER = "https://tdcnet.dk/infrastruktur/kobber/"
EWII_KABEL = "https://www.ewii.dk/privat/internet/internet-via-kabel-tv/"
HIPER_HYBRID = "https://www.hiper.dk/bredbaand/hybridfiber"
HIPER = "https://www.hiper.dk/bredbaand"
YOUSEE = "https://yousee.dk/shop/internet"
TJEKDITNET = "https://tjekditnet.dk/"


def byg(c):
    for f in (forside, billigt, uden_binding, kabel, udbydere, selskabssider, hvilket, om_siden, privatliv, side404):
        f(c)


def _p(*afsnit):
    return "".join(f"<p>{a}</p>" for a in afsnit)


def _bind(a):
    return "ingen binding" if not a.get("binding") else f"{a['binding']} mdr. binding"


def _titel(*forslag):
    """Første forslag på højst 62 tegn. Prisen står i det første og falder ud, hvis titlen bliver for lang."""
    return next((t for t in forslag if len(t) <= 62), forslag[-1])


def _tek(c, a, stort=False):
    n = {"fiber": "fiber", "coax": "kabel", "5g": "5G", "4g": "4G", "dsl": "DSL"}[a["teknologi"]]
    return n.capitalize() if stort and n.islower() else n


def _hvem(c, a):
    return f"{c['e'](a['udbyder_navn'])} {_tek(c, a)} {c['kr'](a['ned'])}/{c['kr'](a['op'])} Mbit/s"


def _soester(c, hvad, tekst):
    return f'<a href="{c["SITE"]["soestersider"][hvad]}" rel="noopener">{tekst}</a>'


def _itemlist(c, liste, navn, sti):
    kr, BASE = c["kr"], c["BASE"]
    def pnavn(a):
        n, b = a["navn"], a["udbyder_navn"]
        return n if n.lower().startswith(b.lower()) else f"{b} {n}"
    def besk(a):
        intro = f"{kr(a['intro_pris'])} kr./md. i {a['intro_mdr']} mdr., derefter " if a.get("intro_pris") else ""
        return (f"{c['TEK'][a['teknologi']][1]} {kr(a['ned'])}/{kr(a['op'])} Mbit/s. {intro}{kr(a['pris'])} kr./md. "
                f"{_bind(a).capitalize()}, oprettelse {kr(a.get('oprettelse') or 0)} kr. I alt {kr(a['aar1'])} kr. det første år.")
    pos = []
    for i, a in enumerate(liste[:10], 1):
        s = c["SELSKABER"].get(a["udbyder"], {})
        pr = {"@type": "Product", "name": pnavn(a), "description": besk(a), "brand": {"@type": "Brand", "name": a["udbyder_navn"]},
              "offers": {"@type": "Offer", "price": a["pris"], "priceCurrency": "DKK", "url": f"{BASE}{sti}#t1",
                         "seller": {"@type": "Organization", "name": a["udbyder_navn"]},
                         "priceSpecification": {"@type": "UnitPriceSpecification", "price": a["pris"], "priceCurrency": "DKK",
                                                "referenceQuantity": {"@type": "QuantitativeValue", "value": 1, "unitCode": "MON"}}}}
        if s.get("logo"):
            pr["image"] = f"{BASE}/assets/logo/png/{a['udbyder']}.png"
        pos.append({"@type": "ListItem", "position": i, "item": pr})
    return {"@context": "https://schema.org", "@type": "ItemList", "name": navn, "itemListElement": pos}


def _viden(titel, intro, kort, id_):
    kort = [k for k in kort if k]
    return (f'<section class="boks-hvid viden" aria-labelledby="{id_}"><h2 id="{id_}">{titel}</h2><p class="tab-under">{intro}</p>'
            f'<div class="vd-g">{"".join(kort)}</div></section>')


def _tab(hoved, rk, caption, klasse="vd-tab"):
    return (f'<div class="mini-rul"><table class="{klasse}"><caption class="sr">{caption}</caption><thead><tr>' + "".join(f'<th scope="col">{h}</th>' for h in hoved) +
            f'</tr></thead><tbody>{rk}</tbody></table></div>')


GRUPPER = [("Fiber", ("fiber",)), ("Kabel", ("coax",)), ("5G", ("5g",)), ("4G", ("4g",)), ("DSL", ("dsl",))]


# ------------------------------------------------------------------ forside

def forside(c):
    kr, e, T, pct, vd, kilde = c["kr"], c["e"], c["TILBUD"], c["pct"], c["vd"], c["kilde"]
    t = c["DAEKNING"]["tot"]; A = t["adresser"]
    b, ub = c["BILLIGST"], c["BILLIGST_UB"]
    n_s = len(c["SELSKABER_MED_TILBUD"])
    lige = [a for a in T if a["aar1"] == b["aar1"]]
    lav = min(a.get("intro_pris") or a["pris"] for a in T)
    lo, hi = min(a["pris"] for a in T), max(a["pris"] for a in T)
    faste = [a for a in T if a["teknologi"] not in ("5g", "4g")]
    bf = min(faste, key=lambda a: a["aar1"])
    ks = (f"Skriv adressen, og se fiber, kabel, 5G og DSL side om side med hastighed og pris. Af {len(T)} tilbud fra {n_s} udbydere er "
          f"{' og '.join(_hvem(c, a) for a in lige)} billigst med {kr(b['aar1'])} kr. for det første år.")

    # Hvad er bredbånd?
    raek = [("Fiber", "Fiberboks", t["fiber"], "Samme hastighed op og ned"), ("Kabel (coax)", "Antennestik", t["kabel"], "Høj download, lavere upload"),
            ("Mobilt bredbånd (4G/5G)", "Router med SIM-kort", t["mobil"], "Svinger med dækningen"),
            ("Fast trådløst", "Antenne på huset", t["fwa"], "Mest i landområder"), ("DSL", "Telefonstik", t["xdsl"], "Lukkes frem til 2029")]
    tek_rk = "".join(f'<tr><th scope="row">{n}</th><td>{v}</td><td class="tal">{kr(x)}</td>'
                     f'<td><span class="andel"><i style="width:{100 * x / A:.1f}%"></i></span><span class="tal">{pct(x, A)} %</span></td><td>{k}</td></tr>'
                     for n, v, x, k in raek)
    hvad = ('<section class="boks-hvid" id="hvad-er-bredbaand"><h2>Hvad er bredbånd?</h2>'
            '<p class="def">Bredbånd er en internetforbindelse til hjemmet, der altid er tændt og hurtig nok til streaming, spil og hjemmearbejde. '
            'Den kan komme gennem fiber, kabel-tv-stikket, telefonstikket eller mobilnettet. Adressen afgør, hvilke af dem du kan vælge, og '
            'teknologien sætter grænsen for hastigheden.</p>' +
            _p(f"Bredbånd og internet bruges om det samme. {pct(t['to_faste'], A)} % af adresserne har mindst to faste teknologier at vælge "
               'imellem, og så kan prisen afgøre det. Er du i tvivl om forskellen, så læs <a href="/hvilket-bredbaand/">hvilket bredbånd du skal vælge</a>.') +
            '<h3>Fem slags bredbånd, og hvor mange der kan få dem</h3><div class="mini-rul"><table class="enkel tek-t">'
            '<caption class="sr">Bredbåndsteknologier, stik og andel af adresser</caption><thead><tr><th scope="col">Teknologi</th><th scope="col">Kommer ind via</th>'
            f'<th scope="col">Adresser</th><th scope="col">Andel</th><th scope="col">Kendetegn</th></tr></thead><tbody>{tek_rk}</tbody></table></div>'
            f'<p class="lille">Optalt i {e(c["SITE"]["bbk"]["kilde"])}. Mobilt bredbånd er indberettet på alle adresser, men hastigheden varierer: '
            f'{pct(t["mobil_1000"], A)} % står til 1.000 Mbit/s, og resten til mindre.</p></section>')

    # Priser pr. teknologi og hastighed
    grp = []
    for n, tk in GRUPPER:
        g = [a for a in T if a["teknologi"] in tk]
        if n == "Fiber":
            hoej, lavt = [a for a in g if a["ned"] >= 1000], [a for a in g if a["ned"] < 1000]
            grp += [("Fiber, 1.000 Mbit/s", hoej), ("Fiber, 100-500 Mbit/s", lavt)]
        else:
            h_ = sorted({a["ned"] for a in g})
            grp.append((f"{n}, " + (f"{kr(h_[0])}-{kr(h_[-1])} Mbit/s" if len(h_) > 1 else f"{kr(h_[0])} Mbit/s") if h_ else n, g))
    grp = [(n, g) for n, g in grp if g]
    s_lo, s_hi = (lo // 50) * 50, -(-hi // 50) * 50
    pos = lambda v: 100 * (v - s_lo) / ((s_hi - s_lo) or 1)
    pr_rk = sp = ""
    for n, g in grp:
        pp = sorted(a["pris"] for a in g); nu = min(a.get("intro_pris") or a["pris"] for a in g); m = min(g, key=lambda a: a["aar1"])
        pr_rk += (f'<tr><th scope="row">{n}</th><td class="tal">{len(g)}</td><td class="tal{" nu" if nu < pp[0] else ""}"><b>{kr(nu)} kr.</b></td>'
                  f'<td class="tal">{kr(pp[0])} kr.</td><td class="tal">{kr(round(statistics.median(pp)))} kr.</td><td class="tal">{kr(pp[-1])} kr.</td>'
                  f'<td><b>{e(m["udbyder_navn"])}</b><small>{kr(m["aar1"])} kr. i alt</small></td></tr>')
        sp += (f'<li><span class="sp-n">{n.split(",")[0] + (" 1.000" if "1.000 M" in n and n.startswith("Fiber") else " under 1.000" if n.startswith("Fiber") else "")}</span><span class="sp-a">'
               f'<i class="sp-b" style="left:{pos(pp[0]):.1f}%;width:{max(pos(pp[-1]) - pos(pp[0]), .8):.1f}%"></i>' +
               "".join(f'<i class="sp-d" style="left:{pos(v):.1f}%" title="{kr(v)} kr."></i>' for v in pp) + "</span></li>")
    akse = "".join(f'<span style="left:{pos(v):.1f}%">{kr(v)} kr.</span>' for v in range(s_lo, s_hi + 1, 50))
    priser = ('<section class="boks-hvid" id="bredbaand-priser"><h2>Bredbånd priser pr. teknologi og hastighed</h2>' +
              _p(f"Når kampagnerne er slut, koster bredbånd fra {kr(lo)} til {kr(hi)} kr. om måneden i oversigten. De første måneder starter ved {kr(lav)} kr. "
                 f"Den billigste faste forbindelse det første år er {_hvem(c, bf)} med {kr(bf['aar1'])} kr. Går du kun efter prisen, så se "
                 'siden om <a href="/billigt-bredbaand/">billigt bredbånd</a>.') +
              _tab(["Type", "Tilbud", "Laveste nu", "Laveste efter kampagnen", "Median", "Højeste", "Billigst første år"], pr_rk, "Bredbånd priser pr. teknologi og hastighed", "enkel pr-t") +
              f'<h3>Så meget varierer månedsprisen efter kampagnen</h3><ul class="spaend" aria-hidden="true">{sp}</ul><div class="sp-akse" aria-hidden="true">{akse}</div>'
              '<p class="lille">Hver prik er ét tilbud fra tabellen. Medianen er den midterste pris, når tilbuddene står i rækkefølge.</p></section>')

    guide = ('<section class="boks-hvid"><h2>Sådan sammenligner du bredbånd på 3 minutter</h2><ol class="trin">'
             '<li><strong>Start med adressen.</strong> Et billigt tilbud hjælper ikke, hvis teknologien ikke findes hos dig. Adressetjekket fjerner det, du ikke kan få.</li>'
             '<li><strong>Vælg vej ind i boligen.</strong> Har du både fiber og kabel, så se på upload. Sender du store filer, eller arbejder flere hjemme, betyder den mere end download.</li>'
             '<li><strong>Regn over den tid, du bliver.</strong> Skift mellem 6, 12 og 24 måneder over tabellen. Rækkefølgen ændrer sig, når introprisen er brugt op.</li>'
             '<li><strong>Sæt kryds ved to eller tre.</strong> Så ser du dem ved siden af hinanden med binding, oprettelse og slutdato for kampagnen.</li>'
             '<li><strong>Bekræft hos udbyderen.</strong> Listen for adressen bygger på det, udbyderne selv har indberettet, så lad dem svare endeligt, før du siger noget op.</li></ol></section>')

    # Videns-dropdowns
    k1 = vd("viden-kabel-fiber", "hast", "Er kabel eller fiber hurtigst på en adresse, der har begge?", "Talt op på adresser med begge dele",
            f"{pct(t['kabel_hurtigst'], t['fiber_og_kabel'])} % kabel",
            f'<p class="vd-lead">Oftest fiber, men på {kr(t["kabel_hurtigst"])} adresser er kabel registreret med højere download end fiber.</p>' +
            _tab(["Højeste download", "Adresser", "Andel"], "".join(f'<tr><th scope="row">{n}</th><td class="tal">{kr(x)}</td><td class="tal">{pct(x, t["fiber_og_kabel"])} %</td></tr>' for n, x in
                 (("Fiber", t["fiber_hurtigst"]), ("Kabel", t["kabel_hurtigst"]), ("Lige hurtige", t["fiber_og_kabel"] - t["fiber_hurtigst"] - t["kabel_hurtigst"]))), "Fiber mod kabel på adresser med begge") +
            _p("Upload er en anden sag. Fibertilbuddene i tabellen har samme hastighed begge veje, mens kabel typisk sender med det halve eller mindre."),
            f"{kilde(TJEKDITNET, 'Bredbåndskortlægningen')}, egen optælling")
    k2 = vd("viden-kun-mobil", "hus", "Hvor mange kan ikke få en fast forbindelse?", "Adresser uden fiber, kabel og DSL", kr(t["ingen_fast"]),
            f'<p class="vd-lead">{kr(t["ingen_fast"])} adresser, svarende til {pct(t["ingen_fast"], A)} %, har ingen fast forbindelse i kortlægningen.</p>' +
            _p(f"{kr(t['ingen_fast_fwa'])} af dem kan få fast trådløst bredbånd med en antenne på huset, og {kr(t['ingen_fast_mobil_100'])} har mobilt bredbånd til mindst 100 Mbit/s udendørs. "
               f"Yderligere {kr(t['kun_xdsl'])} adresser har kun telefonstikket, som lukker. For dem er 5G ofte næste skridt, og dem sammenligner jeg grundigt på {_soester(c, '5g', '5goverblik.dk')}, som jeg også ejer."),
            f"{kilde(TJEKDITNET, 'Bredbåndskortlægningen')}, egen optælling")
    dsl = [a for a in T if a["teknologi"] == "dsl"]
    k3 = vd("viden-dsl", "kal", "Kan jeg stadig få bredbånd via telefonstikket?", "Status på DSL og kobbernettet", f"{pct(t['xdsl'], A)} %",
            f'<p class="vd-lead">Ja, på {kr(t["xdsl"])} adresser, men TDC NET lukker kobbernettet område for område og regner med at slukke de sidste forbindelser i 2029.</p>' +
            _p((f"{e(dsl[0]['udbyder_navn'])} sælger det stadig: op til {dsl[0]['ned']}/{dsl[0]['op']} Mbit/s for {kr(dsl[0]['pris'])} kr./md. og {kr(dsl[0]['oprettelse'])} kr. i oprettelse. " if dsl else "") +
               f"Kun {kr(t['xdsl_100'])} adresser er registreret med 100 Mbit/s eller mere over telefonstikket. Din udbyder giver besked, inden dit område lukker."),
            f"{kilde(KOBBER, 'TDC NET om kobbernettet')} og {kilde(TJEKDITNET, 'Bredbåndskortlægningen')}")
    kam = [a for a in T if a.get("intro_pris")]
    st = max(kam, key=lambda a: a["pris"] - a["intro_pris"])
    gn = round(sum(a["pris"] - a["intro_pris"] for a in kam) / len(kam))
    k4 = vd("viden-stigning", "kvit", "Hvor meget stiger prisen, når kampagnen stopper?", f"{len(kam)} af {len(T)} tilbud har en intropris", f"+{kr(gn)} kr./md.",
            f'<p class="vd-lead">I gennemsnit {kr(gn)} kr. om måneden. Størst er springet hos {_hvem(c, st)}: fra {kr(st["intro_pris"])} til {kr(st["pris"])} kr.</p>' +
            _tab(["Teknologi", "Med kampagne", "Gennemsnitlig stigning"], "".join(
                f'<tr><th scope="row">{n}</th><td class="tal">{len(g)}</td><td class="tal">{kr(round(sum(a["pris"] - a["intro_pris"] for a in g) / len(g)))} kr./md.</td></tr>'
                for n, tk in GRUPPER for g in [[a for a in kam if a["teknologi"] in tk]] if g), "Prisstigning efter kampagnen pr. teknologi") +
            _p("Datoen, hvor din kampagne slutter, hvis du bestiller i dag, står under hvert tilbud i tabellen."), "tilbuddene i tabellen, med kilde og dato ved hvert")
    k5 = vd("viden-stik", "boks", "Hvilket stik i væggen hører til hvilket bredbånd?", "Så kan du se, hvad boligen allerede har", "3 stik",
            '<p class="vd-lead">Fiber ender i en fiberboks, kabel i antennestikket og DSL i telefonstikket. 5G bruger kun en stikkontakt.</p>' +
            _tab(["Det ser du", "Det kan bruges til", "Værd at vide"],
                 '<tr><th scope="row">Lille boks med lysdioder</th><td>Fiber</td><td>Boksen bliver på væggen, når du skifter udbyder på samme net</td></tr>'
                 '<tr><th scope="row">Antennestik med udgangen »Data«</th><td>Kabel</td><td>Hiper skriver, at stikket er opdateret, når der er en data- og en tv-udgang</td></tr>'
                 '<tr><th scope="row">Antennestik med »R« og »TV«</th><td>Kabel, efter opdatering</td><td>Hiper og EWII sender en tekniker uden beregning, hvis stikket skal skiftes</td></tr>'
                 '<tr><th scope="row">Telefonstik</th><td>DSL</td><td>Forsvinder, når kobbernettet lukker</td></tr>', "Stik i væggen og bredbåndstype"),
            f"{kilde(HIPER_HYBRID, 'Hiper om kabel-tv-stik')} og {kilde(EWII_KABEL, 'EWII om internet via kabel-tv')}")
    k6 = vd("viden-hastighed", "net", "Hvor mange Mbit/s har en husstand brug for?", "Udbydernes egne tommelfingerregler", "25 pr. person",
            '<p class="vd-lead">EWII regner med 25 Mbit/s pr. person. En familie på fire klarer sig altså med 100 Mbit/s efter den regel.</p>' +
            _p(f"YouSee deler det op i tre: 200 Mbit/s til den mindre husstand, 500 Mbit/s til to-tre personer, der spiller og streamer, og 1.000 Mbit/s til den store familie. {len([a for a in T if a['ned'] >= 900])} af tilbuddene "
               "her er på 900 Mbit/s eller mere, så hastigheden er sjældent det, der skiller dem. Pris, upload og binding gør."),
            f"{kilde(EWII_KABEL, 'EWII')} og {kilde(YOUSEE, 'YouSee')}")
    v1 = _viden("Bredbånd i Danmark i tal", "Tre spørgsmål, jeg har svaret på ved at tælle adresserne i Bredbåndskortlægningen.", [k1, k2, k3], "v1-h")
    v2 = _viden("Godt at vide, inden du bestiller", "Pris, stik og hastighed med kilder.", [k4, k5, k6], "v2-h")
    uden = "".join(f"<li><b>{e(u['navn'])}</b>: {e(u['note'])} {kilde(u['url'], 'Gå til ' + u['navn'])}, set {c['dato'](u['aflaest'])}.</li>" for u in c["UDEN_PRIS"])
    uden_h = (f'<section class="boks-hvid"><h2>Udbydere, der gemmer prisen bag adressen</h2>' +
              _p("De her kan jeg ikke sætte i tabellen, fordi prisen først kommer frem, når du har skrevet en bestemt adresse. Tjek dem selv, hvis du vil have alt med.") + f"<ul>{uden}</ul></section>")
    dk, dk_ld = c["daekning_afsnit"]()
    faq = [
        ("Hvilket bredbånd kan jeg få på min adresse?",
         "Skriv adressen øverst på siden. Så ser du, om der er fiber, kabel, DSL, mobilt og fast trådløst bredbånd, og hvor hurtigt det er registreret. Tallene kommer fra Digitaliseringsstyrelsens Bredbåndskortlægning."),
        ("Hvad koster bredbånd om måneden?",
         f"Mellem {kr(lo)} og {kr(hi)} kr., når introprisen er slut. De fleste begynder lavere: {len(kam)} af {len(T)} tilbud har en kampagne de første måneder."),
        ("Er kabel og coax det samme?",
         'Ja. Begge ord betyder bredbånd gennem antennestikket. Nogle udbydere kalder det HybridFiber, fordi der er fiber frem til gadeskabet. Læs mere på siden om <a href="/kabel-bredbaand/">kabel bredbånd</a>.'),
        ("Skal jeg vælge fiber eller 5G?",
         f"Kan du få fiber eller kabel, er forbindelsen mindre afhængig af vejr, vægge og master. 5G er nemt, hvis du flytter ofte eller mangler en fast forbindelse. Jeg går i dybden på {_soester(c, 'fiber', 'fibernetoverblik.dk')} og {_soester(c, '5g', '5goverblik.dk')}, som har samme ejer som denne side."),
        ("Hvad er det billigste bredbånd uden binding?",
         f"{_hvem(c, ub)} med {kr(ub['aar1'])} kr. det første år." if ub else "Der er ingen tilbud uden binding lige nu."),
        ("Hvor tit bliver priserne opdateret?",
         "Feedet fra udbyderne hentes to gange i døgnet. Priser, jeg selv har læst, bliver tjekket af en robot om natten og forsvinder efter 14 dage, hvis de ikke kan bekræftes."),
    ]
    ind = (c["tilbudstabel"](T, f"{len(T)} bredbåndstilbud på tværs af teknologier", "/", synlige=8,
                             undertekst=f"Priser i {c['maaned']()}. Vælg en teknologi, eller sæt kryds for at sammenligne op til tre.") +
           hvad + priser + guide + v1 + dk + v2 + uden_h + c["faqblok"](faq, "/"))
    hero = c["adressetjek"]("Se, hvad din adresse kan få af <em>bredbånd</em>", ks)
    c["shell"](sti="/", titel=_titel(f"Bredbånd: sammenlign {len(T)} tilbud fra {kr(lav)} kr./md. på din adresse",
                                     f"Bredbånd: sammenlign {len(T)} tilbud fra {kr(lav)} kr. på adressen", f"Bredbånd: sammenlign {len(T)} tilbud på din adresse"),
               beskrivelse=f"Se fiber, kabel, 5G og DSL på din adresse med hastighed og pris. {len(T)} tilbud fra {n_s} udbydere, regnet ud over 6, 12 og 24 måneder.",
               h1="Se, hvad din adresse kan få af bredbånd", krumme="Forside", indhold=ind, faq=faq, js_adr=True, hero=hero, ekstra_ld=[dk_ld])


# ------------------------------------------------------------------ billigt bredbånd

def billigt(c):
    kr, e, T, S, vd, kilde, tot = c["kr"], c["e"], c["TILBUD"], c["SELSKABER"], c["vd"], c["kilde"], c["tot_mdr"]
    pct = c["pct"]; t = c["DAEKNING"]["tot"]
    b1 = c["BILLIGST"]; efter = sorted(T, key=lambda a: (a["pris"], a["aar1"])); b2 = efter[0]
    b24 = min(T, key=lambda a: tot(a, 24)); lav = min(a.get("intro_pris") or a["pris"] for a in T)
    lige = [a for a in T if a["aar1"] == b1["aar1"]]
    H = c["HIST"]["maalinger"]
    kn = lambda a: c["knap_html"](a, kort=True)
    ks = (f"Det første år er {' og '.join(_hvem(c, a) for a in lige)} billigst med {kr(b1['aar1'])} kr. i alt. Månedsprisen efter kampagnen er lavest hos "
          f"{e(b2['udbyder_navn'])}: {kr(b2['pris'])} kr. for {_tek(c, b2)}" + (f" med {kr(b2['data'])} GB data" if isinstance(b2.get("data"), int) else "") + ".")
    top = "".join(
        f'<li><span class="hb-nr tal">{i}</span><span class="hb-logo">{c["logo"](a["udbyder"], 22)}</span>'
        f'<span class="hb-t">{e(a["navn"])}<small>{kr(a["ned"])}/{kr(a["op"])} Mbit/s · {c["TEK"][a["teknologi"]][0]} · {_bind(a)}</small></span>'
        f'<span class="hb-p"><b class="tal">{kr(a["aar1"])} kr.</b><small>første år</small></span><span class="hb-k">{kn(a)}</span></li>' for i, a in enumerate(T[:5], 1))
    # prisændringer
    ae_l = []
    for a in T:
        ae = c["aendringer"](a["id"])
        for i in range(1, len(ae)):
            d, (p, it, md) = ae[i]; (pp, pit, pmd) = ae[i - 1][1]
            f1 = c["aar1_hist"]({"pris": pp, "intro": pit, "mdr": pmd}); f2 = c["aar1_hist"]({"pris": p, "intro": it, "mdr": md})
            h = []
            if p != pp: h.append(f"normalpris {kr(pp)} → {kr(p)} kr.")
            if (it or 0) != (pit or 0) or md != pmd:
                h.append("kampagnen stoppet" if not it else f"kampagne: {kr(it)} kr. i {md} mdr.")
            ae_l.append((d, f2 - f1, f'<li>{c["logo"](a["udbyder"], 16)}<span><b>{e(a["udbyder_navn"])} {_tek(c, a)}:</b> {", ".join(h).rstrip(".")}. '
                         f'{"+" if f2 > f1 else "−"}{kr(abs(f2 - f1))} kr. første år</span><span class="pa-d">{c["kort_dato"](d)}</span></li>'))
    ae_l.sort(key=lambda x: (x[0], x[2]), reverse=True)
    sen = [x for x in ae_l if x[1]][:8]
    ned, op = [x for x in sen if x[1] < 0], [x for x in sen if x[1] > 0]
    dage = len(H)
    pa = (f'<section class="boks-hvid pa" aria-labelledby="pa-h"><h2 id="pa-h">Seneste prisændringer på bredbånd</h2>'
          f'<p class="tab-under">{len(ae_l)} ændringer i feedet siden {c["kort_dato"](H[0]["dato"])} Jeg måler én gang om dagen, og her er de nyeste, der flytter prisen for første år.</p><div class="pa-g">' +
          (f'<div class="pa-ned"><h3>Blevet billigere</h3><ul>{"".join(x[2] for x in ned)}</ul></div>' if ned else "") +
          (f'<div class="pa-op"><h3>Blevet dyrere</h3><ul>{"".join(x[2] for x in op)}</ul></div>' if op else "") + "</div></section>") if sen else ""
    # prisudvikling, kun når den laveste pris har flyttet sig
    serie = [(m["dato"], min(c["aar1_hist"](v) for v in m["priser"].values())) for m in H if m["priser"]]
    graf = ""
    if len(serie) > 5 and len({x[1] for x in serie}) > 1:
        W, Hh, P = 720, 200, 44
        lo, hi = min(x[1] for x in serie) - 60, max(x[1] for x in serie) + 60
        X = lambda i: P + i * (W - 2 * P) / (len(serie) - 1); Y = lambda v: Hh - 34 - (v - lo) * (Hh - 70) / (hi - lo)
        pk = "M" + "".join((f"{X(i):.1f},{Y(v):.1f}" if not i else f"H{X(i):.1f}V{Y(v):.1f}") for i, (_, v) in enumerate(serie))
        ak = "".join(f'<text x="{X(i):.0f}" y="{Hh - 10}" text-anchor="middle">{c["kort_dato"](serie[i][0])}</text>' for i in range(0, len(serie), max(1, len(serie) // 6)))
        skift = [i for i in range(len(serie)) if i == 0 or serie[i][1] != serie[i - 1][1]]
        lb = "".join(f'<text x="{X(i) + 4:.0f}" y="{Y(serie[i][1]) - 9:.0f}" class="gl">{kr(serie[i][1])} kr.</text>' for i in skift)
        graf = (f'<section class="boks-hvid" id="prisudvikling"><h2>Sådan har den laveste pris flyttet sig</h2><p class="tab-under">Billigste første år i feedet, uden oprettelse, '
                f'fra {c["dato"](serie[0][0])} til {c["dato"](serie[-1][0])}.</p><figure class="graf"><svg viewBox="0 0 {W} {Hh}" role="img" aria-label="Laveste pris for første år, dag for dag">'
                f'<path d="{pk}" fill="none" stroke="#0b63a8" stroke-width="3" stroke-linejoin="round"/>{ak}{lb}</svg><figcaption>Kun tilbud fra feedet er målt. Tilbud, jeg selv har læst, er ikke med i grafen.</figcaption></figure></section>')
    # kort pr. teknologi og på andre måder
    def kort(l, a, u, n=None):
        return (f'<div class="bk"><p class="bk-l">{l}</p><div class="bk-logo">{c["logo"](a["udbyder"], 22)}</div><p class="bk-p"><b class="tal">{kr(a["aar1"])} kr.</b> første år</p>'
                f'<p class="bk-u">{kr(a["ned"])}/{kr(a["op"])} Mbit/s · {_bind(a)}<br>{u}</p>{kn(a)}</div>')
    kt = ""
    for n, tk in [("Fiber", ("fiber",)), ("Kabel", ("coax",)), ("5G", ("5g",)), ("4G", ("4g",)), ("DSL", ("dsl",))]:
        g = [a for a in T if a["teknologi"] in tk]
        if g:
            m = c["billigst"](g); m2 = min(g, key=lambda a: a["pris"])
            kt += kort(f"Billigst med {n if n in ('5G', '4G', 'DSL') else n.lower()}", m, f"Laveste pris bagefter: {kr(m2['pris'])} kr./md. hos {e(m2['udbyder_navn'])}")
    andre = []
    for l, g in (("Billigst med fri data, trådløst", [a for a in T if a["teknologi"] == "5g" and a.get("data") == "fri"]),
                 ("Billigst uden binding", [a for a in T if not a.get("binding")]),
                 ("Billigst uden oprettelse", [a for a in T if not a.get("oprettelse")]),
                 ("Billigst med 500 Mbit/s upload", [a for a in T if a["op"] >= 500]),
                 ("Billigst under 1.000 Mbit/s", [a for a in T if a["ned"] < 900 and a["teknologi"] == "fiber"])):
        if g:
            m = c["billigst"](g); andre.append(kort(l, m, f"{c['TEK'][m['teknologi']][1]} · {kr(m['pris'])} kr./md. efter kampagnen" if m.get("intro_pris") else f"{c['TEK'][m['teknologi']][1]} · fast pris"))
    bk = ('<section class="boks-hvid" aria-labelledby="bk-h"><h2 id="bk-h">Billigste bredbånd pr. teknologi og hastighed</h2><p class="tab-under">Målt på samlet pris for første år.</p>'
          f'<div class="bk-g">{kt}</div><h3 class="bk-h3">Billigst, hvis du har et krav</h3><div class="bk-g">{"".join(andre)}</div></section>')
    # 24 måneder
    r24 = sorted(T, key=lambda a: (tot(a, 24), -a["ned"])); mx = max(tot(a, 24) for a in r24)
    vis = r24[:12]
    fb = ('<section class="boks-hvid" id="pris-24-maaneder"><h2>Hvad koster bredbånd over 24 måneder?</h2>'
          f'<p class="tab-under">{_hvem(c, r24[0])} koster mindst over to år: {kr(tot(r24[0], 24))} kr. Dyrest er {_hvem(c, r24[-1])} med {kr(mx)} kr. Søjlen viser, hvor pengene går hen.</p>'
          '<p class="fb-leg"><span><i class="fb-opr"></i>Oprettelse</span><span><i class="fb-kamp"></i>Kampagnemåneder</span><span><i class="fb-norm"></i>Normalpris</span></p><ol class="fb-liste">' +
          "".join(f'<li><span class="fb-n"><b>{e(a["udbyder_navn"])}</b> {_tek(c, a)}<small>{kr(a["ned"])}/{kr(a["op"])} Mbit/s · {_bind(a)}</small></span>{c["fordeling_bar"](a, 24, mx)}<b class="fb-t tal">{kr(tot(a, 24))} kr.</b></li>' for a in vis) +
          f'</ol><p class="lille">De {len(vis)} billigste. Vælg 24 mdr. i <a href="#t1">tabellen</a> for at se alle {len(T)}.</p></section>')
    # skifteberegner
    opt = "".join(f'<option value="{e(a["udbyder_navn"])}|{a["teknologi"]}|{e(a["navn"])}">{e(a["udbyder_navn"])} {e(a["navn"])} · {kr(a["pris"])} kr./md.</option>'
                  for a in sorted(T, key=lambda a: (a["udbyder_navn"].lower(), a["teknologi"], a["ned"])))
    sk = ('<section class="boks-hvid skift" id="skift" aria-labelledby="sk-h"><h2 id="sk-h">Hvad kan du spare ved at skifte?</h2>'
          '<p class="tab-under">Vælg dit bredbånd, og se det billigste alternativ de næste 12 måneder.</p><div class="sk-g"><div class="sk-f">'
          f'<label for="sk-nu">Dit bredbånd i dag</label><select id="sk-nu"><option value="">Vælg på listen</option>{opt}<option value="anden">Noget andet, jeg skriver prisen</option></select>'
          '<div class="sk-anden" hidden><label for="sk-pris">Det betaler du om måneden</label><input id="sk-pris" type="number" inputmode="numeric" min="0" placeholder="Fx 349"></div>'
          '<label for="sk-tek">Hvad vil du skifte til?</label><select id="sk-tek"><option value="">Alle teknologier</option><option value="fast">Kun kabel i væggen</option><option value="fiber">Fiber</option><option value="coax">Kabel</option><option value="5g">5G</option></select>'
          '<label for="sk-ned">Mindste hastighed</label><select id="sk-ned"><option value="50">50 Mbit/s</option><option value="100">100 Mbit/s</option><option value="500">500 Mbit/s</option><option value="900" selected>Cirka 1.000 Mbit/s</option></select>'
          '</div><div class="sk-res" aria-live="polite"><p class="sk-tom">Vælg dit bredbånd, så regner jeg forskellen ud.</p></div></div>'
          '<p class="lille">Der regnes med din normalpris i 12 måneder mod hele det nye tilbuds første år med oprettelse. Tjek din egen binding, før du siger op.</p></section>')
    # viden
    kam = [a for a in T if a.get("intro_pris")]
    kab = [a for a in T if a["teknologi"] == "coax"]; fib = [a for a in T if a["teknologi"] == "fiber"]; g5 = [a for a in T if a["teknologi"] == "5g"]
    bk_, bf_, b5_ = c["billigst"](kab), c["billigst"](fib), c["billigst"](g5)
    med = lambda g: statistics.median([a["pris"] for a in g])
    v1 = vd("viden-billigste-teknologi", "hast", "Hvilken teknologi er billigst?", "Kabel, fiber og 5G målt på samme måde", f"{kr(min(med(kab), med(fib), med(g5)))} kr./md.",
            f'<p class="vd-lead">Efter kampagnen ligger den midterste pris på {kr(med(kab))} kr. for kabel, {kr(med(g5))} kr. for 5G og {kr(med(fib))} kr. for fiber.</p>' +
            _tab(["Teknologi", "Billigst første år", "Median efter kampagnen", "Tilbud"], "".join(
                f'<tr><th scope="row">{n}</th><td>{e(m["udbyder_navn"])}, <b>{kr(m["aar1"])} kr.</b></td><td class="tal">{kr(med(g))} kr./md.</td><td class="tal">{len(g)}</td></tr>'
                for n, m, g in (("Kabel", bk_, kab), ("5G", b5_, g5), ("Fiber", bf_, fib))), "Pris pr. teknologi") +
            _p("Medianen siger mere end den laveste pris, fordi et enkelt kampagnetilbud ikke kan trække den ned."), "tilbuddene i tabellen")
    h12, h24 = T[0], r24[0]
    v2 = vd("viden-rangering", "kal", "Hvorfor er nummer ét efter et år ikke altid nummer ét efter to?", "Introprisen fylder mindre, jo længere du bliver", f"{kr(tot(h12, 24) - tot(h24, 24))} kr. forskel" if h12 is not h24 else "Samme vinder",
            (f'<p class="vd-lead">{_hvem(c, h12)} er billigst i 12 måneder, men over 24 måneder koster {_hvem(c, h24)} {kr(tot(h12, 24) - tot(h24, 24))} kr. mindre.</p>' if h12 is not h24 and tot(h12, 24) > tot(h24, 24) else
             f'<p class="vd-lead">Lige nu fører {_hvem(c, h24)} både efter 12 og 24 måneder. Længere nede i listen bytter tilbuddene plads.</p>') +
            _tab(["Tilbud", "12 mdr.", "24 mdr."], "".join(f'<tr><th scope="row">{_hvem(c, a)}</th><td class="tal">{kr(a["aar1"])} kr.</td><td class="tal">{kr(tot(a, 24))} kr.</td></tr>' for a in T[:6]), "Samlet pris over 12 og 24 måneder") +
            _p("Regn med den periode, du realistisk beholder abonnementet. Skifter du hver gang kampagnen slutter, er 6 måneder det rigtige tal."), "tilbuddene i tabellen")
    gr = [a for a in T if isinstance(a.get("data"), int)]
    v3 = vd("viden-data", "net", "Er billigt trådløst bredbånd med datagrænse nok?", "Tilbud med et loft over forbruget", f"{min(a['data'] for a in gr)} GB" if gr else "–",
            f'<p class="vd-lead">{len(gr)} af de trådløse tilbud har et loft på {" eller ".join(kr(x) + " GB" for x in sorted({a["data"] for a in gr}))} om måneden. Fiber, kabel og DSL i tabellen sælges uden et oplyst loft.</p>' +
            _p(f"Se dit nuværende forbrug hos din udbyder, før du vælger et loft. Med fri data starter 5G ved {kr(min(a['aar1'] for a in g5 if a.get('data') == 'fri'))} kr. det første år. "
               f"Datagrænser på alle 5G-tilbud finder du på {_soester(c, '5g', '5goverblik.dk')}, min side kun om 5G."), "tilbuddene i tabellen") if gr else ""
    hn = [(x["net"], p[2], p[3]) for x in S["hiper"].get("net_priser", []) for p in x["priser"] if p[0] == 1000]; hn.sort(key=lambda x: x[1])
    v4 = vd("viden-fra-pris", "kvit", "Hvad betyder »fra« foran prisen?", "Samme udbyder kan have flere priser", f"{hn[0][1]}-{hn[-1][1]} kr.",
            f'<p class="vd-lead">At prisen gælder nogle adresser. Hipers fiber på 1.000 Mbit/s koster fra {hn[0][1]} kr. på {e(hn[0][0])} til {hn[-1][1]} kr. på {e(hn[-1][0])} efter kampagnen.</p>' +
            _p("Forskellen skyldes, hvem der ejer kablet i jorden. Derfor kan din pris være højere end den, der står i en annonce. Fastspeed, Hiper og DanskNet skriver selv »fra« ved nogle af deres priser."),
            kilde(HIPER, "Hipers prisliste"))
    mb = c["billigst"]([a for a in T if a.get("binding")]); u_ = c["BILLIGST_UB"]
    v5 = vd("viden-binding", "laas", "Koster det ekstra at slippe for binding?", "Billigste med og uden binding", f"+{kr(u_['aar1'] - mb['aar1'])} kr. første år",
            f'<p class="vd-lead">Ja, {kr(u_["aar1"] - mb["aar1"])} kr. det første år, hvis du sammenligner de to billigste: {_hvem(c, mb)} med binding og {_hvem(c, u_)} uden.</p>' +
            _p('Skal du flytte inden for et halvt år, kan det alligevel svare sig. Regnestykket står på siden om <a href="/bredbaand-uden-binding/">bredbånd uden binding</a>.'), "tilbuddene i tabellen")
    dop = [a for a in T if a.get("oprettelse")]
    v6 = vd("viden-gebyrer", "boks", "Hvilke engangsbeløb skal jeg holde øje med?", "Oprettelse, tekniker og flytning", f"op til {kr(max(a['oprettelse'] for a in dop))} kr." if dop else "0 kr.",
            f'<p class="vd-lead">Oprettelse først: {len(dop)} af {len(T)} tilbud har den, fra {kr(min(a["oprettelse"] for a in dop))} til {kr(max(a["oprettelse"] for a in dop))} kr.</p>' +
            _tab(["Hos Hiper koster det", "Fiber", "Kabel"], '<tr><th scope="row">Flytning</th><td>299 kr.</td><td>99 kr.</td></tr><tr><th scope="row">Skift til nyt produkt</th><td>299 kr.</td><td>99 kr.</td></tr>'
                 '<tr><th scope="row">Tekniker, der kommer forgæves</th><td>699 kr.</td><td>699 kr.</td></tr><tr><th scope="row">Router, der ikke kommer retur</th><td>799 kr.</td><td>799 kr.</td></tr>', "Gebyrer hos Hiper") +
            _p("Send lånerouteren tilbage, når du siger op. Den kan blive det dyreste ved et billigt abonnement."), kilde(HIPER, "Hipers prisliste") + ", aflæst 22. december 2026") if dop else ""
    viden1 = _viden("Forstå prisen på billigt bredbånd", "Hvad der ligger bag tallene i toplisten.", [v1, v2, v3], "vb1-h")
    viden2 = _viden("Det gør et billigt tilbud dyrere", "Tre ting, der sjældent står med store tal i annoncen.", [v4, v5, v6], "vb2-h")
    # kampagnetabel
    ke = sorted(kam, key=lambda a: (a["pris"], a["aar1"]))
    kt_h = ('<section class="boks-hvid" id="tilbud"><h2>Bredbånd tilbud lige nu, og prisen bagefter</h2>'
            f'<p class="tab-under">Sorteret efter, hvad du betaler, når kampagnen er forbi. Slutmåneden gælder ved bestilling i dag.</p>' + c["annonce"]("månedsprisen efter kampagnen") +
            '<div class="mini-rul"><table class="enkel mini-t"><caption class="sr">Kampagner på bredbånd og pris efter kampagnen</caption><thead><tr><th scope="col">Udbyder</th><th scope="col">Type</th>'
            '<th scope="col">Kampagne</th><th scope="col">Slutter</th><th scope="col">Pris bagefter</th><th scope="col">Binding</th><th scope="col"><span class="sr">Bestil</span></th></tr></thead><tbody>' +
            "".join(f'<tr><th scope="row"><span class="r-logo">{c["logo"](a["udbyder"])}</span></th><td>{c["TEK"][a["teknologi"]][0]} {kr(a["ned"])}/{kr(a["op"])}</td><td>{kr(a["intro_pris"])} kr. i {a["intro_mdr"]} mdr.</td>'
                    f'<td>{e(c["kampagne_slut_kort"](a))}</td><td class="tal"><b>{kr(a["pris"])} kr.</b></td><td>{c["binding_tekst"](a.get("binding"))}</td><td>{kn(a)}</td></tr>' for a in ke[:10]) +
            f"</tbody></table></div>" + (f'<p class="lille">Viser 10 af {len(ke)} kampagner.</p>' if len(ke) > 10 else "") + "</section>")
    faq = [
        ("Hvad er det billigste bredbånd lige nu?", f"Målt på hele det første år er det {' og '.join(_hvem(c, a) for a in lige)} med {kr(b1['aar1'])} kr."),
        ("Hvilket bredbånd er billigst, når kampagnen er slut?", f"{_hvem(c, b2)} med {kr(b2['pris'])} kr./md." + (f" Det har et loft på {kr(b2['data'])} GB. Uden loft er {_hvem(c, x)} lavest med {kr(x['pris'])} kr./md." if isinstance(b2.get("data"), int) and (x := next((a for a in efter if not isinstance(a.get("data"), int)), None)) else "")),
        ("Er billigt bredbånd langsommere?", f"Ikke nødvendigvis. {sum(1 for a in T[:10] if a['ned'] >= 900)} af de 10 billigste tilbud er på 900 Mbit/s eller mere. Forskellen ligger oftere i upload, datagrænse og binding."),
        ("Kan jeg få rabat, hvis jeg samler mobil og bredbånd?", "Norlys og Call me skriver begge, at du får 30 kr. i rabat om måneden, når du også har mobilabonnement hos dem. Rabatten er ikke regnet med i tabellen."),
        ("Hvornår skal jeg skifte for at spare?", "Når kampagnen og bindingen er slut. Skriv datoen i kalenderen, og brug beregneren her på siden, så du ser forskellen i kroner."),
    ]
    n_ae = len(ae_l)
    hero = f"""<section class="hero hero-b" aria-label="Billigste bredbånd">
 <div class="hero-v">
  <h1 class="serif">Billigt <em>bredbånd</em> lige nu</h1>
  {c["kort_svar"](ks)}
  {c["tabel_adr"]("hb-adr", "", "Tjek adressen")}
  <div class="hb-kpi"><div>Laveste intropris<b class="tal">{kr(lav)} kr.</b><span>pr. md.</span></div><div>Lavest bagefter<b class="tal">{kr(b2['pris'])} kr.</b><span>pr. md., {e(b2['udbyder_navn'])}</span></div>
   <div>Billigst i 2 år<b class="tal">{kr(tot(b24, 24))} kr.</b><span>i alt, {e(b24['udbyder_navn'])}</span></div></div>
  <div class="hb-cta"><a class="knap" href="#t1">Se alle {len(T)} tilbud</a><a class="knap knap-alm" href="#skift">Regn på at skifte</a></div>
  <!--byline-->
 </div>
 <div class="hero-h hb-kort" id="top5">
  <h2 class="hb-top">Top 5 lige nu</h2>
  <div class="hb-sl"><div class="hb-sl-v"><label for="hb-mdr">Så længe beholder jeg det</label><b><span class="hb-n tal">12</span> mdr.</b></div>
   <input id="hb-mdr" type="range" min="1" max="36" value="12" step="1" aria-describedby="hb-besked">
   <div class="hb-sl-p" role="group" aria-label="Vælg periode"><button type="button" data-m="6">6 mdr.</button><button type="button" data-m="12" class="on">1 år</button><button type="button" data-m="24">2 år</button><button type="button" data-m="36">3 år</button></div></div>
  <p class="hb-besked" id="hb-besked">Træk i skyderen. Listen regner oprettelse, kampagne og normalpris sammen for den periode, du vælger.</p>
  <ol class="hb-liste">{top}</ol>
  <p class="hb-ann">Sorteret efter pris. Er to lige dyre, står en eventuel annoncør først. Normalprisen regnes som uændret.</p>
 </div>
</section>"""
    ind = (c["tilbudstabel"](T, f"Alle {len(T)} tilbud, billigste først", "/billigt-bredbaand/", synlige=6, undertekst="Brug fanerne, hvis du kun kan få én teknologi.") +
           pa + viden1 + bk + fb + sk + viden2 + kt_h + graf + c["faqblok"](faq, "/billigt-bredbaand/"))
    c["shell"](sti="/billigt-bredbaand/", titel=_titel(f"Billigt bredbånd fra {kr(lav)} kr./md.: top 5 i {c['maaned']()}", f"Billigt bredbånd: top 5 i {c['maaned']()}"),
               beskrivelse=f"Billigt bredbånd på tværs af fiber, kabel og 5G. Billigste første år koster {kr(b1['aar1'])} kr. Se prisen efter kampagnen, over to år og ved et skift.",
               h1="Billigt bredbånd lige nu", krumme="Billigt bredbånd", indhold=ind, faq=faq, hero=hero, js_adr=True, og=c["OG"].get("billigste"),
               ekstra_ld=[_itemlist(c, T, f"Billigste bredbånd i {c['maaned']()}", "/billigt-bredbaand/")])


# ------------------------------------------------------------------ uden binding

def uden_binding(c):
    kr, e, T, vd, kilde, tot = c["kr"], c["e"], c["TILBUD"], c["vd"], c["kilde"], c["tot_mdr"]
    U = [a for a in T if not a.get("binding")]; M = [a for a in T if a.get("binding")]
    b, m = U[0], c["billigst"](M)
    n_s = len({a["udbyder"] for a in U})
    lav = min(a.get("intro_pris") or a["pris"] for a in U)
    ks = (f"{len(U)} af {len(T)} tilbud kan siges op uden bindingsperiode. Billigst det første år er {_hvem(c, b)} med {kr(b['aar1'])} kr. "
          f"Du betaler {kr(b['aar1'] - m['aar1'])} kr. mere end for det billigste med binding, men kan stoppe med kort varsel.")
    # flytter du snart?
    rk = ""
    for n in (1, 2, 3, 4, 6, 9, 12):
        bu = min(U, key=lambda a: tot(a, n))
        bm = min(M, key=lambda a: tot(a, max(n, a["binding"])))
        pu, pm = tot(bu, n), tot(bm, max(n, bm["binding"]))
        rk += (f'<tr><th scope="row">{n} mdr.</th><td>{e(bu["udbyder_navn"])} {_tek(c, bu)}, <b class="tal">{kr(pu)} kr.</b></td><td>{e(bm["udbyder_navn"])} {_tek(c, bm)}, <b class="tal">{kr(pm)} kr.</b></td>'
               f'<td><b>{"Uden binding" if pu < pm else "Med binding" if pm < pu else "Det samme"}</b></td></tr>')
    skel = next((n for n in range(1, 25) if min(tot(a, n) for a in U) >= min(tot(a, max(n, a["binding"])) for a in M)), None)
    regn = ('<section class="boks-hvid" id="hvornaar"><h2>Hvor længe skal du bruge det?</h2>' +
            _p((f"Bruger du forbindelsen i mindre end {skel} måneder, er det billigst at vælge uden binding. " if skel and skel > 1 else "") +
               "Med binding betaler du hele perioden, også når du flytter før. Derfor regner tabellen mindst seks måneder i kolonnen med binding.") +
            _tab(["Periode", "Billigst uden binding", "Billigst med binding", "Lavest"], rk, "Pris med og uden binding efter antal måneder", "enkel") + "</section>")
    teks = "".join(f'<tr><th scope="row">{n}</th><td class="tal">{len(g)}</td><td class="tal">{len(gu)}</td><td>{(e(gu[0]["udbyder_navn"]) + ", " + kr(gu[0]["aar1"]) + " kr. første år") if gu else "Ingen"}</td></tr>'
                   for n, tk in GRUPPER for g in [[a for a in T if a["teknologi"] in tk]] for gu in [[a for a in g if not a.get("binding")]] if g)
    v = _viden("Mere om binding og opsigelse", "Regler og praksis, med kilder.", [
        vd("viden-loft", "laas", "Hvor lang binding må en udbyder kræve?", "Loftet for privatkunder", "6 mdr.",
           '<p class="vd-lead">Højst seks måneder. Grænsen for forbrugere står i § 7 i slutbrugerbekendtgørelsen.</p>' +
           _p(f"Blandt tilbuddene her er den længste binding {max((a.get('binding') or 0) for a in T)} måneder."), kilde(SLUTBRUGER, "Slutbrugerbekendtgørelsen § 7, lovguiden.dk")),
        vd("viden-varsel", "kal", "Kan jeg stoppe fra dag til dag?", "Opsigelsesvarsel er noget andet end binding", "1 md.",
           '<p class="vd-lead">Nej, regn med en måned. EWII har ingen binding, men et varsel på én måned, og det samme skriver Waoo.</p>' +
           _p("Bindingen er den tid, du mindst betaler for. Varslet løber fra den dag, du siger op. Uden binding er en måneds varsel altså din reelle grænse."),
           f"{kilde(EWII_KABEL, 'EWII')} og {kilde('https://www.waoo.dk/privat/fibernet/', 'Waoo')}"),
        vd("viden-ub-tek", "net", "Hvilke teknologier findes uden binding?", "Antal tilbud pr. teknologi", f"{len(U)} af {len(T)}",
           f'<p class="vd-lead">Både faste og trådløse forbindelser. {n_s} udbydere har mindst ét tilbud uden binding.</p>' +
           _tab(["Teknologi", "Tilbud", "Uden binding", "Billigst"], teks, "Tilbud uden binding pr. teknologi"), "tilbuddene i tabellen"),
    ], "vu-h")
    faq = [
        ("Hvilke udbydere har bredbånd uden binding?", f"Lige nu {c['selskabsnavne'](U)}. Listen følger med, når tilbuddene ændrer sig."),
        ("Er bredbånd uden binding dyrere?", f"Som regel det første år. Det billigste uden binding koster {kr(b['aar1'])} kr. mod {kr(m['aar1'])} kr. med binding. Efter kampagnerne er forskellen mindre."),
        ("Er der oprettelse på bredbånd uden binding?", (f"Ikke på nogen af de {len(U)} tilbud." if not any(a.get("oprettelse") for a in U) else f"{sum(1 for a in U if a.get('oprettelse'))} af {len(U)} tilbud har oprettelse. Den tæller med i prisen for første år.")),
        ("Hvad vælger jeg til en studiebolig eller et sommerhus?", f"Tæl månederne først, og brug tabellen over perioder. Vil du tage forbindelsen med dig, er trådløst det nemmeste. 5G til sommerhuset har sin egen side på {_soester(c, '5g', '5goverblik.dk')}."),
    ]
    ind = (c["kort_svar"](ks) + c["tilbudstabel"](U, "Bredbånd uden bindingsperiode", "/bredbaand-uden-binding/", synlige=10, adresse=True, undertekst="Opsigelsesvarslet gælder stadig.") + regn + v +
           '<section class="boks-hvid"><h2>Tre spørgsmål, før du vælger binding fra</h2><ol class="trin"><li><strong>Skal du flytte?</strong> Spørg, om abonnementet kan flytte med. Hiper tager 99 kr. for at flytte kabel og 299 kr. for fiber.</li>'
           '<li><strong>Er du utilfreds med dit bredbånd i dag?</strong> Så er uden binding en måde at prøve en ny udbyder på. EWII giver første måned tilbage, hvis du ikke er tilfreds inden for 30 dage.</li>'
           '<li><strong>Bliver du boende?</strong> Så vælg efter den samlede pris. Listen over <a href="/billigt-bredbaand/">det billigste bredbånd</a> har begge slags.</li></ol></section>' +
           c["faqblok"](faq, "/bredbaand-uden-binding/"))
    c["shell"](sti="/bredbaand-uden-binding/", titel=_titel(f"Bredbånd uden binding: {len(U)} tilbud fra {kr(lav)} kr./md.", "Bredbånd uden binding: tilbud og regler"),
               beskrivelse=f"{len(U)} tilbud på bredbånd uden binding fra {n_s} udbydere. Se, hvornår det er billigst at slippe for binding, og hvor langt varsel du skal regne med.",
               h1="Bredbånd uden binding", krumme="Uden binding", indhold=ind, faq=faq, js_adr=True, ekstra_ld=[_itemlist(c, U, "Bredbånd uden binding", "/bredbaand-uden-binding/")])


# ------------------------------------------------------------------ kabel

def kabel(c):
    kr, e, T, pct, vd, kilde, tot = c["kr"], c["e"], c["TILBUD"], c["pct"], c["vd"], c["kilde"], c["tot_mdr"]
    K = [a for a in T if a["teknologi"] == "coax"]; F = [a for a in T if a["teknologi"] == "fiber"]
    t = c["DAEKNING"]["tot"]; A = t["adresser"]; S = c["SELSKABER"]
    b, bf = c["billigst"](K), c["billigst"](F); lav = min(a.get("intro_pris") or a["pris"] for a in K)
    ks = (f"Kabel bredbånd kommer gennem antennestikket og kaldes også coax. {pct(t['kabel'], A)} % af adresserne kan få det. Billigst af {len(K)} tilbud er "
          f"{e(b['udbyder_navn'])} med op til {kr(b['ned'])}/{kr(b['op'])} Mbit/s for {kr(b['aar1'])} kr. det første år.")
    fakta = "".join(f'<tr><th scope="row">{e(a["udbyder_navn"])}</th><td>{e(f.get("router") or "Ikke oplyst")}</td><td>{e(f.get("levering") or "Ikke oplyst")}</td><td>{e(f.get("opsigelse") or "Ikke oplyst")}</td><td>{kilde(f["url"], "Kilde")}</td></tr>'
                    for a in K for f in [S[a["udbyder"]]["fakta"].get("coax")] if f)
    km = c["kommuner"](); kh = sorted((r for r in km if r[1] > 5000), key=lambda r: -r[3] / r[1])
    st = lambda l: "".join(f'<tr><th scope="row">{e(r[0])}</th><td class="tal">{pct(r[3], r[1])} %</td><td class="tal">{pct(r[2], r[1])} %</td></tr>' for r in l)
    hvad = ('<section class="boks-hvid"><h2>Hvad er kabel bredbånd?</h2><p class="def">Kabel bredbånd er internet gennem det samme stik som kabel-tv. Signalet kører i fiber frem til et skab i kvarteret og i et coaxkabel det sidste stykke ind i boligen. '
            'Der skal ikke graves, for kablet ligger der i forvejen.</p>' +
            _p(f"Coax, kabel-tv-net, antennestik og HybridFiber er fire navne for det samme. Teknikken hedder DOCSIS, og for at få 1.000 Mbit/s skal stikket passe til version 3.1. "
               f"Det skriver EWII, som sender en tekniker gratis, hvis dit stik er for gammelt ({kilde(EWII_KABEL, 'ewii.dk')}).") + "</section>")
    kf = ('<section class="boks-hvid"><h2>Kabel eller fiber?</h2><div class="valg"><div><h3>Kabel passer, når</h3><p>du mest henter og streamer, bor i lejlighed med antennestik, eller ikke vil have gravet.</p>'
          f'<p>Billigst: {_hvem(c, b)}, {kr(b["aar1"])} kr. første år.</p></div><div><h3>Fiber passer, når</h3><p>du sender store filer, holder mange videomøder eller vil have samme fart begge veje.</p><p>Billigst: {_hvem(c, bf)}, {kr(bf["aar1"])} kr. første år.</p></div></div>' +
          _p(f"På {kr(t['kabel_uden_fiber'])} adresser er der kabel, men ingen fiber. Dér er antennestikket den hurtigste vej i væggen. Har du begge dele, så sammenlign fiberudbyderne på {_soester(c, 'fiber', 'fibernetoverblik.dk')}, som jeg også står bag.") + "</section>")
    dk = ('<section class="boks-hvid"><h2>Her er kabel mest udbredt</h2>' + _p(f"Kabelnettet følger de steder, hvor der blev lagt antenneanlæg. {kr(t['kabel_1000'])} adresser, {pct(t['kabel_1000'], t['kabel'])} % af dem med kabel, er registreret med 1.000 Mbit/s eller mere.") +
          '<div class="to" style="margin:0"><div>' + _tab(["Højest", "Kabel", "Fiber"], st(kh[:6]), "Kommuner med mest kabel", "enkel dk-t") + "</div><div>" + _tab(["Lavest", "Kabel", "Fiber"], st(kh[-6:][::-1]), "Kommuner med mindst kabel", "enkel dk-t") +
          f'</div></div><p class="lille">Andel af adresser. Hele landet ligger på <a href="/#daekning-kort">kortet på forsiden</a>.</p></section>')
    v = _viden("Spørgsmål, der er værd at få svar på før bestilling", "Stikket, tv og hastigheden i praksis.", [
        vd("viden-stik", "boks", "Er mit antennestik klar til bredbånd?", "Kig på udgangene", "»Data«", '<p class="vd-lead">Har stikket en udgang mærket »Data« ved siden af »TV«, er det klar. Står der »R« og »TV«, skal det som udgangspunkt opdateres.</p>' +
           _p("Hiper bruger den tommelfingerregel og betaler selv teknikeren, når stikket skal skiftes. Ved bestillingen får du at vide, om det er nødvendigt på din adresse."), kilde(HIPER_HYBRID, "Hiper om stiktyper")),
        vd("viden-upload", "hast", "Hvorfor er upload lavere på kabel?", "Forholdet mellem ned og op", f"{kr(b['ned'])}/{kr(b['op'])}", '<p class="vd-lead">Coaxnettet er bygget til at sende tv ud til boligerne, så det meste af pladsen er sat af til download.</p>' +
           _tab(["Tilbud", "Ned", "Op"], "".join(f'<tr><th scope="row">{e(a["udbyder_navn"])}</th><td class="tal">{kr(a["ned"])}</td><td class="tal">{kr(a["op"])}</td></tr>' for a in K), "Hastighed på kabel, Mbit/s") +
           _p("Til streaming mærker du det næppe. Til sikkerhedskopier og store filer gør du. Norlys' tal på 1.000 begge veje kommer fra feedet og bør bekræftes på din adresse." if any(a["udbyder"] == "norlys" and a["op"] == 1000 for a in K) else "Til streaming mærker du det næppe. Til sikkerhedskopier og store filer gør du."), "tilbuddene i tabellen"),
        vd("viden-tv", "hus", "Kan jeg se tv i samme stik?", "Bredbånd og tv på én gang", "Ja", '<p class="vd-lead">Ja. Et opdateret stik har en udgang til hver, så router og fjernsyn sidder side om side.</p>' + _p("Du behøver ikke købe tv for at få bredbånd hos Hiper, og deres prisliste har heller ingen tv-pakker. Er dit kabel-tv en del af huslejen, så spørg foreningen, om bredbånd også er det."), kilde(HIPER_HYBRID, "Hiper om HybridFiber")),
        vd("viden-levering", "kal", "Hvor hurtigt er jeg på nettet?", "Uden gravearbejde går det stærkt", "2-3 hverdage", '<p class="vd-lead">EWII regner med 2-3 hverdage, fordi routeren bare sendes med posten. Skal stikket skiftes, går der lidt længere.</p>' + _p("Bestil, mens dit gamle bredbånd stadig virker, så du har en dag eller to med begge."), kilde(EWII_KABEL, "EWII om levering")),
    ], "vk-h")
    faq = [
        ("Hvad koster kabel bredbånd?", f"Fra {kr(min(a['pris'] for a in K))} til {kr(max(a['pris'] for a in K))} kr. om måneden efter kampagnen. {sum(1 for a in K if a.get('intro_pris'))} af {len(K)} tilbud har en intropris fra {kr(lav)} kr."),
        ("Er coax hurtigt nok?", f"Ja, til de fleste. Tilbuddene går op til {kr(max(a['ned'] for a in K))} Mbit/s ned. Upload er den svage side."),
        ("Hvem leverer bredbånd gennem antennestikket?", f"I min oversigt {c['selskabsnavne'](K)}. Telenor sælger det også, men viser først prisen efter et adresseopslag."),
        ("Lukker kabelnettet ligesom telefonnettet?", f"Det er kobbernettet til telefonstikket, TDC NET lukker frem til 2029. TDC NET nævner selv coax som en af de teknologier, folk skifter til."),
    ]
    ind = (c["kort_svar"](ks) + c["tilbudstabel"](K, "Tilbud på bredbånd via kabel", "/kabel-bredbaand/", synlige=8, adresse=True, undertekst="Alle hastigheder er »op til« og afhænger af stikket og adressen.") + hvad + kf +
           '<section class="boks-hvid"><h2>Router, levering og opsigelse</h2>' + _tab(["Udbyder", "Router", "Levering", "Opsigelse", ""], fakta, "Vilkår for kabel bredbånd pr. udbyder", "enkel") + "</section>" + dk + v + c["faqblok"](faq, "/kabel-bredbaand/"))
    c["shell"](sti="/kabel-bredbaand/", titel=_titel(f"Kabel bredbånd (coax): {len(K)} tilbud fra {kr(lav)} kr./md.", "Kabel bredbånd (coax): priser og dækning"),
               beskrivelse=f"Bredbånd via antennestikket: sammenlign {len(K)} tilbud på coax fra {kr(lav)} kr./md., se om dit stik er klar, og hvornår kabel er et bedre køb end fiber.",
               h1="Kabel bredbånd (coax)", krumme="Kabel bredbånd", indhold=ind, faq=faq, js_adr=True, ekstra_ld=[_itemlist(c, K, "Kabel bredbånd", "/kabel-bredbaand/")])


# ------------------------------------------------------------------ udbydere

def udbydere(c):
    kr, e, T, S, kilde = c["kr"], c["e"], c["TILBUD"], c["SELSKABER"], c["kilde"]
    sl = sorted({a["udbyder"] for a in T}, key=lambda s: S[s]["navn"].lower())
    tp = {s: {a["teknologi"] for a in T if a["udbyder"] == s} for s in sl}
    fl = sorted(sl, key=lambda s: (-len(tp[s]), S[s]["navn"].lower()))
    ks = (f"{len(sl)} udbydere har mindst ét bredbåndstilbud med en pris, jeg kan dokumentere. {sum(1 for s in sl if len(tp[s] - {'4g'}) >= 3)} af dem sælger både fiber, kabel og 5G. "
          "Skemaet viser, hvem der har hvad, og hvad det billigste koster det første år.")
    ja = '<span class="mx-ja" aria-hidden="true">●</span><span class="sr">Ja</span>'; nej = '<span class="mx-nej" aria-hidden="true">–</span><span class="sr">Nej</span>'
    rk = ""
    for s in fl:
        g = [a for a in T if a["udbyder"] == s]; m = c["billigst"](g); n = S[s]["navn"]
        l = f'<a href="/{s}-bredbaand/">{c["logo"](s)}</a>' if S[s].get("side") else c["logo"](s)
        rk += (f'<tr><th scope="row"><span class="r-logo">{l}</span></th>' + "".join(f"<td>{ja if k in tp[s] else nej}</td>" for k in ("fiber", "coax", "5g", "4g", "dsl")) +
               f'<td class="tal">{kr(m["aar1"])} kr.</td></tr>')
    mx = ('<section class="boks-hvid"><h2>Hvem sælger hvilket bredbånd?</h2><div class="rul"><table class="matrix"><caption class="sr">Udbydere og teknologier</caption><thead><tr><th scope="col">Udbyder</th><th scope="col">Fiber</th><th scope="col">Kabel</th>'
          f'<th scope="col">5G</th><th scope="col">4G</th><th scope="col">DSL</th><th scope="col">Billigste første år</th></tr></thead><tbody>{rk}</tbody></table></div>'
          '<p class="lille">En streg betyder, at tilbuddet ikke er i min oversigt. Udbyderen kan godt sælge teknologien uden at vise en pris.</p></section>')
    besk = {"hiper": "sælger alle tre store teknologier og er den eneste her, der viser prisen for hvert fibernet for sig.", "yousee": "hører under TDC og har fiber, kabel og 5G. Prisen kommer først frem efter et adresseopslag.",
            "norlys": "har fiber, kabel og 5G, og låner dig en router uden beregning.", "ewii": "kører uden binding på både fiber og kabel, med en måneds varsel.",
            "fastspeed": "har kabel med op til 2.000 Mbit/s og fiber med 1.000 Mbit/s til ens intropris."}
    kort = ('<section class="boks-hvid"><h2>Fem udbydere med både fiber og kabel</h2><ul>' +
            "".join(f'<li><a href="/{s}-bredbaand/"><b>{e(S[s]["navn"])}</b></a> {tx}</li>' for s, tx in besk.items()) + "</ul>" +
            _p(f"Sælger udbyderen kun fiber, har jeg den på {_soester(c, 'fiber', 'fibernetoverblik.dk')}. Dem med kun 5G står på {_soester(c, '5g', '5goverblik.dk')}. Begge sider er mine.") + "</section>")
    ks_rk = "".join(f'<tr><th scope="row">{e(S[s]["navn"])}</th><td>{e(f["kundeservice"] if f.get("kundeservice") else "Telefon " + f["telefon"])}</td><td>{kilde(f["url"], "Kilde")}</td></tr>'
                    for s in sl for f in [next((x for x in S[s].get("fakta", {}).values() if x.get("kundeservice") or x.get("telefon")), None)] if f)
    kund = ('<section class="boks-hvid"><h2>Sådan får du fat i dem</h2>' + _tab(["Udbyder", "Kundeservice", ""], ks_rk, "Kundeservice hos udbydere af bredbånd", "enkel") + '<p class="lille">Kun udbydere, der skriver det på de sider, jeg har læst.</p></section>')
    uden = ('<section class="boks-hvid"><h2>Udbydere, der ikke er i skemaet</h2>' + _p("Telenor og Altibox viser først priser, når du har skrevet din adresse, så dem må du slå op selv. Lokale antenneforeninger og boligforeninger kan også have deres egen aftale. Den er tit bundet til boligen.") +
            "<ul>" + "".join(f"<li>{kilde(u['url'], u['navn'])}</li>" for u in c["UDEN_PRIS"]) + "</ul></section>")
    faq = [
        ("Hvor mange udbydere af bredbånd er der i Danmark?", f"Jeg har priser fra {len(sl)}, og der findes flere, blandt andre lokale foreninger. Digitaliseringsstyrelsens tjekditnet.dk viser, hvem der leverer på den enkelte adresse."),
        ("Hvilken udbyder dækker min adresse?", "Slå først teknologien op i adressetjekket. Er der kabel, kan du gå til dem med prik under kabel, og så videre. Til sidst bekræfter udbyderen adressen ved bestilling."),
        ("Er de store udbydere dyrere?", (lambda g, r: f"I denne oversigt koster det billigste hos YouSee og Norlys {kr(min(a['aar1'] for a in g))} kr. det første år. Hos de øvrige starter det ved {kr(min(a['aar1'] for a in r))} kr.")([a for a in T if a["udbyder"] in ("yousee", "norlys")], [a for a in T if a["udbyder"] not in ("yousee", "norlys")])),
    ]
    ind = c["kort_svar"](ks) + mx + kort + kund + uden + c["faqblok"](faq, "/bredbaand-udbydere/")
    c["shell"](sti="/bredbaand-udbydere/", titel=f"Bredbånd udbydere: {len(sl)} selskaber og deres teknologier",
               beskrivelse=f"Oversigt over {len(sl)} udbydere af bredbånd: hvem der sælger fiber, kabel, 5G og DSL, hvad det billigste koster, og hvordan du får fat i kundeservice.",
               h1="Udbydere af bredbånd", krumme="Udbydere", indhold=ind, faq=faq)


# ------------------------------------------------------------------ selskabssider

def _net_hiper(c, s):
    kr, e = c["kr"], c["e"]
    rk = ""
    for x in sorted(s["net_priser"], key=lambda x: next((p[2] for p in x["priser"] if p[0] == 1000), 9999)):
        p = {q[0]: (q[2], q[3]) for q in x["priser"]}
        f = lambda n: (("fra " if p[n][1] else "") + kr(p[n][0]) + " kr.") if n in p else "–"
        rk += f'<tr><th scope="row">{e(x["net"])}</th><td class="tal">{f(100)}</td><td class="tal">{f(1000)}</td></tr>'
    return ('<section class="boks-hvid"><h2>Prisen hos Hiper afhænger af kablet i jorden</h2>' + _p("Hiper lejer sig ind på andres net. Her er normalprisen pr. måned for fiber på hvert af dem. Kabel koster 309 kr. for 500/60 og 319 kr. for 1000/500 Mbit/s, og 5G koster 299 kr.") +
            _tab(["Fibernet", "100/100 Mbit/s", "1000/1000 Mbit/s"], rk, "Hipers fiberpriser pr. net", "enkel") + f'<p class="lille">{c["kilde"](HIPER, "Hipers prisliste")}, aflæst {c["dato"](s["net_kilde"]["aflaest"])}.</p></section>')


def selskabssider(c):
    kr, e, T, S, kilde = c["kr"], c["e"], c["TILBUD"], c["SELSKABER"], c["kilde"]
    X = {
        "hiper": dict(besk="Hiper bredbånd med fiber, kabel og 5G: priser for første år og efter kampagnen, prisen på hvert fibernet og gebyrer fra Hipers egen prisliste.",
                      om=["Hiper sælger kun internet. Der er ingen tv-pakker og ingen sikkerhedspakke med i prisen, og det skriver de selv.",
                          "Kabel hedder HybridFiber hos Hiper. Kampagneboksen lover op til 2000/500 Mbit/s og »herefter fra 269 kr.«, mens prislisten længere nede har 1000/500 til 319 kr. Jeg bruger det højeste tal, så du ikke bliver overrasket."],
                      vaelg="Du vil kunne se normalprisen, før du bestiller, og har ikke brug for tv i samme aftale.",
                      pas="Telefonen er kun åben til kl. 13 på hverdage. Chatten har længere åbent.",
                      faq=[("Hvad er HybridFiber fra Hiper?", "Bredbånd gennem antennestikket. Der er fiber frem til gadeskabet og coaxkabel det sidste stykke, så opgradering af stikket kan være nødvendig."),
                           ("Hvad koster det at flytte Hiper bredbånd?", "99 kr. for HybridFiber, 299 kr. for fiber og 0 kr. for 5G ifølge prislisten."),
                           ("Hjælper Hiper med at opsige min gamle udbyder?", "Ja, det står som trin to i deres bestilling.")]),
        "ewii": dict(besk="EWII bredbånd uden binding: fiber og kabel sammenlignet på pris, varsel, router og kampagne, aflæst på EWII's egne sider.",
                     om=["EWII har samme vilkår på fiber og kabel: ingen binding, en måneds varsel og gratis oprettelse. Er du utilfreds de første 30 dage, får du den første måned betalt tilbage.",
                         "Kampagnen giver 150 kr. i rabat om måneden i tre måneder på 1.000 Mbit/s. Den gælder nye kunder, der bestiller senest 28. februar 2027. Bagefter er kabel 120 kr. billigere om måneden end fiber ved samme download."],
                     vaelg="Du vil kunne komme ud igen med en måneds varsel, eller du er i tvivl om, hvor længe du bliver boende.",
                     pas="Kampagnen er kort. Efter tre måneder betaler du normalpris, og for fiber er den blandt de højeste i oversigten.",
                     faq=[("Er der binding hos EWII?", "Nej, hverken på fiber eller kabel. Du siger op med én måneds varsel."),
                          ("Hvor hurtigt leverer EWII kabel?", "På 2-3 hverdage, hvis stikket er klar. Skal det skiftes til DOCSIS 3.1, kommer en tekniker gratis."),
                          ("Hvilken hastighed anbefaler EWII?", "Deres tommelfingerregel er 25 Mbit/s pr. person i husstanden.")]),
        "fastspeed": dict(besk="Fastspeed bredbånd: kabel op til 2000/500 Mbit/s og fiber på 1000/1000 Mbit/s. Se pris første år, pris bagefter og hvad der er med.",
                          om=["Fastspeed sælger de højeste hastigheder og ikke andet: 1.000 og 2.000 Mbit/s. Introprisen er den samme for kabel og fiber, men bagefter er kabel 50 kr. billigere om måneden.",
                              "Med i købet er Norton 360 i et år, Mofibo i to måneder og Flipp i tre. Værdien er ikke regnet med i tabellen, for den er kun noget værd, hvis du ville have købt det alligevel."],
                          vaelg="Du har et antennestik og vil have mest download for pengene.",
                          pas="Både intropris og normalpris står med »fra«. Skriv adressen hos Fastspeed, før du regner med tallet.",
                          faq=[("Hvad koster Fastspeed efter seks måneder?", "Fra 249 kr. for kabel og fra 299 kr. for fiber om måneden."),
                               ("Er routeren med hos Fastspeed?", "Ja, både router og oprettelse er med i tilbuddet til nye kunder."),
                               ("Hvornår betaler jeg første gang?", "Fastspeed skriver, at du først betaler, når du går online.")]),
        "norlys": dict(besk="Norlys bredbånd over fiber, kabel og 5G: sammenlign de tre på pris, binding og router, og se hvad mobilrabatten er værd.",
                       om=["Norlys viser ikke fiber- og kabelpriser uden en adresse, så de to første tal i tabellen er fra feedet. 5G-prisen er læst på deres egen side.",
                           "Har du også mobil hos Norlys, får du 30 kr. i rabat om måneden på 5G. Det er 360 kr. om året, som du selv kan trække fra."],
                       vaelg="Du har mobilabonnement hos Norlys i forvejen, eller vil låne routeren i stedet for at købe.",
                       pas="Feedet angiver 99 kr. i oprettelse på fiber og kabel, mens butikkens forside skriver gratis oprettelse. Tjek kurven, før du betaler.",
                       faq=[("Kan jeg låne en router af Norlys?", "Ja, wifi-routeren er til låns uden beregning."),
                            ("Hvilke teknologier har Norlys?", "Fiber, kabel og 5G. Hvad du kan få, ser du, når adressen er skrevet hos dem eller i mit adressetjek."),
                            ("Koster sikkerhedspakken ekstra?", "Ja, 29 kr. om måneden, hvis du vil have den til.")]),
        "yousee": dict(besk="YouSee bredbånd over antennestik, fiber og 5G. Se hvad kampagnen til 99 kr./md. dækker, og hvad du betaler, når den er slut.",
                       om=["YouSees kampagne til 99 kr. gælder kun antennestikket: 2000/500 Mbit/s det første halve år, til nye kunder på udvalgte adresser. Fiber og 5G har deres egne priser.",
                           "Alle abonnementer har en sikkerhedsløsning i routeren, der spærrer for kendte svindelsider. YouSee foreslår 200, 500 eller 1.000 Mbit/s efter, hvor mange I er."],
                       vaelg="Du har antennestik og vil have høj download det første halve år for få penge.",
                       pas="Feedet har 299 kr. i oprettelse på kabel og fiber. YouSee viser først det endelige beløb, når du har skrevet din adresse.",
                       faq=[("Hvem kan få YouSee til 99 kr.?", "Nye kunder på udvalgte adresser med antennestik, ved køb af 2000/500 Mbit/s og 6 måneders binding."),
                            ("Hvad koster YouSee efter kampagnen?", "Fra 299 kr. om måneden for bredbånd via antennestikket. De andre teknologier står i tabellen."),
                            ("Er YouSee og TDC det samme?", "YouSee er et mærke under TDC. Kablerne ejes af søsterselskabet TDC NET, som også lejer dem ud til andre udbydere.")]),
    }
    for sl, x in X.items():
        s = S[sl]; n = s["navn"]; g = [a for a in T if a["udbyder"] == sl]
        if not g:
            continue
        b = c["billigst"](g); lp = min(g, key=lambda a: a["pris"]); teks = sorted({a["teknologi"] for a in g}, key=list(c["TEK"]).index)
        tn = [_tek(c, a) for k in teks for a in [next(y for y in g if y["teknologi"] == k)]]
        plads = [i for i, a in enumerate(T, 1) if a["udbyder"] == sl][0]
        ks = (f"{e(n)} sælger bredbånd via {', '.join(tn[:-1]) + ' og ' + tn[-1] if len(tn) > 1 else tn[0]}. Billigst det første år er {_tek(c, b)} på {kr(b['ned'])}/{kr(b['op'])} Mbit/s med {kr(b['aar1'])} kr. "
              f"Det giver plads {plads} af {len(T)} på min samlede liste.")
        fk = ""
        for k in teks:
            f = s.get("fakta", {}).get(k)
            if f:
                pkt = [(l, f.get(kk)) for l, kk in (("Router", "router"), ("Wifi", "wifi"), ("Ekstra wifi", "ekstra_wifi"), ("Data", "data"), ("Levering", "levering"), ("Opsigelse", "opsigelse"), ("Kundeservice", "kundeservice"), ("Telefon", "telefon"))]
                fk += (f'<h3>{c["TEK"][k][1]}</h3>' + '<table class="enkel"><tbody>' + "".join(f'<tr><th scope="row">{l}</th><td>{e(v)}</td></tr>' for l, v in pkt if v) +
                       f'</tbody></table><p class="lille">{kilde(f["url"], f["url"].split("/")[2].replace("www.", ""))}, aflæst {c["dato"](f["aflaest"])}</p>')
        geb = "".join(f'<h3>{l}</h3><table class="enkel"><tbody>' + "".join(f'<tr><th scope="row">{e(a_)}</th><td>{e(v_)}</td></tr>' for a_, v_ in s[k]["linjer"]) + f'</tbody></table><p class="lille">{kilde(s[k]["kilde"], "Kilde")}, aflæst {c["dato"](s[k]["aflaest"])}</p>'
                      for k, l in (("gebyrer", "Fiber"), ("gebyrer_coax", "Kabel")) if s.get(k))
        dyb = []
        if "fiber" in teks and sl in ("hiper", "ewii"):
            dyb.append(f'<a href="{c["SITE"]["soestersider"]["fiber"]}{sl}-fibernet/" rel="noopener">{e(n)} fibernet</a>')
        if "5g" in teks and sl in ("hiper", "norlys"):
            dyb.append(f'<a href="{c["SITE"]["soestersider"]["5g"]}{sl}-5g-internet/" rel="noopener">{e(n)} 5G-internet</a>')
        dyb_t = f"<p>Mere om én teknologi: {' og '.join(dyb)}. De sider ejer jeg også.</p>" if dyb else ""
        ind = (c["kort_svar"](ks) + c["tilbudstabel"](g, f"{e(c['gen'](n))} tilbud på bredbånd", f"/{sl}-bredbaand/", synlige=8, filtre=False) +
               f'<section class="boks-hvid"><h2>Det skal du vide om {e(n)}</h2>{_p(*x["om"])}<div class="valg"><div><h3>Vælg {e(n)}, hvis</h3><p>{x["vaelg"]}</p></div><div><h3>Hold øje med</h3><p>{x["pas"]}</p></div></div>{dyb_t}</section>' +
               (_net_hiper(c, s) if sl == "hiper" else "") + (f'<section class="boks-hvid"><h2>Udstyr og vilkår hos {e(n)}</h2>{fk}</section>' if fk else "") +
               (f'<section class="boks-hvid"><h2>Gebyrer hos {e(n)}</h2>{geb}</section>' if geb else "") +
               f'<p><a class="lnk" href="/bredbaand-udbydere/">Alle udbydere af bredbånd</a></p>' + c["faqblok"](x["faq"], f"/{sl}-bredbaand/", f"Spørgsmål om {e(n)} bredbånd"))
        lav = min(a.get("intro_pris") or a["pris"] for a in g)
        c["shell"](sti=f"/{sl}-bredbaand/", titel=_titel(f"{n} bredbånd: {len(g)} tilbud fra {kr(lav)} kr./md. sammenlignet", f"{n} bredbånd: {len(g)} tilbud sammenlignet"), beskrivelse=x["besk"],
                   h1=f"{n} bredbånd", krumme=f"{n} bredbånd", indhold=ind, faq=x["faq"])


# ------------------------------------------------------------------ hvilket bredbånd

def hvilket(c):
    kr, e, T, pct, vd, kilde = c["kr"], c["e"], c["TILBUD"], c["pct"], c["vd"], c["kilde"]
    t = c["DAEKNING"]["tot"]; A = t["adresser"]
    bi = {n: c["billigst"]([a for a in T if a["teknologi"] in tk]) for n, tk in GRUPPER if any(a["teknologi"] in tk for a in T)}
    ks = ("Tag en fast forbindelse, hvis adressen har en: fiber ved meget upload, kabel hvis prisen er lavere og du mest henter. Vælg 5G, når der ikke er andet, eller når forbindelsen skal kunne flyttes. "
          "DSL er kun en nødløsning, fordi nettet lukker.")
    pr = lambda n: f'{kr(bi[n]["aar1"])} kr. hos {e(bi[n]["udbyder_navn"])}' if n in bi else "Ingen tilbud"
    hs = lambda tk: (lambda g: f"{kr(min(a['ned'] for a in g))}-{kr(max(a['ned'] for a in g))}" if min(a['ned'] for a in g) != max(a['ned'] for a in g) else kr(g[0]['ned']))([a for a in T if a["teknologi"] in tk])
    rk = "".join(f'<tr><th scope="row">{n}</th><td class="tal">{a}</td><td class="tal">{b}</td><td>{d}</td><td>{f}</td><td>{g}</td></tr>' for n, a, b, d, f, g in (
        ("Fiber", pct(t["fiber"], A) + " %", hs(("fiber",)), "Samme som download", "Måske gravearbejde første gang", pr("Fiber")),
        ("Kabel", pct(t["kabel"], A) + " %", hs(("coax",)), "Lavere end download", "Router i antennestikket", pr("Kabel")),
        ("5G", "Alle, ujævnt", hs(("5g",)), "Omkring en tiendedel", "Router i stikkontakten", pr("5G")),
        ("DSL", pct(t["xdsl"], A) + " %", hs(("dsl",)) if "DSL" in bi else "–", "Lav", "Router i telefonstikket", pr("DSL")),
        ("Fast trådløst", pct(t["fwa"], A) + " %", "–", "Afhænger af udbyderen", "Antenne på huset", "Ingen tilbud"))) 
    tab = ('<section class="boks-hvid"><h2>Fem teknologier side om side</h2><div class="mini-rul"><table class="enkel"><caption class="sr">Sammenligning af bredbåndsteknologier</caption><thead><tr><th scope="col">Teknologi</th><th scope="col">Adresser</th><th scope="col">Mbit/s i tilbuddene</th>'
           f'<th scope="col">Upload</th><th scope="col">Opsætning</th><th scope="col">Billigst første år</th></tr></thead><tbody>{rk}</tbody></table></div></section>')
    valg = ('<section class="boks-hvid"><h2>Find dit svar efter situation</h2><div class="valg">'
            f'<div><h3>Adressen har både fiber og kabel</h3><p>Det gælder {kr(t["fiber_og_kabel"])} adresser. Lad upload og pris afgøre det. Kabel er lige nu {kr(abs(bi["Fiber"]["aar1"] - bi["Kabel"]["aar1"]))} kr. {"billigere" if bi["Kabel"]["aar1"] < bi["Fiber"]["aar1"] else "dyrere"} det første år, målt på de to billigste.</p></div>'
            f'<div><h3>Kun kabel</h3><p>{kr(t["kabel_uden_fiber"])} adresser. {kr(t["kabel_uden_fiber_1000"])} af dem kan få 1.000 Mbit/s ned. <a href="/kabel-bredbaand/">Se tilbud på kabel</a>.</p></div>'
            f'<div><h3>Kun telefonstik</h3><p>{kr(t["kun_xdsl"])} adresser. Sammenlign med 5G nu, så du er klar, når kobberet lukker hos dig.</p></div>'
            f'<div><h3>Ingen fast forbindelse</h3><p>{kr(t["ingen_fast"])} adresser. Prøv 5G først. Virker det dårligt indenfor, er fast trådløst med antenne udenpå huset en mulighed på {kr(t["ingen_fast_fwa"])} af dem.</p></div>'
            '<div><h3>Du flytter inden for et år</h3><p>Vælg <a href="/bredbaand-uden-binding/">bredbånd uden binding</a> eller en trådløs router, du kan tage under armen.</p></div>'
            '<div><h3>Du bor til leje</h3><p>Spørg udlejeren, før der bliver gravet eller boret. Kabel og 5G kræver sjældent en ny ledning.</p></div></div></section>')
    v = _viden("Fordele og svagheder ved hver teknologi", "Kort svar først, tal og kilde bagefter.", [
        vd("viden-fiber", "net", "Hvornår er fiber det rigtige?", "Høj upload og jævn hastighed", f"{pct(t['fiber'], A)} %",
           f'<p class="vd-lead">Når flere arbejder hjemme, eller du sender meget. {pct(t["fiber_1000"], t["fiber"])} % af adresserne med fiber kan få 1.000 Mbit/s eller mere.</p>' +
           _p(f"Er fiberen ikke ført ind i huset, skal der graves, og det kan koste ekstra pr. meter. Hvad det løber op i, og hvem der ejer nettet hos dig, har jeg skrevet om på {_soester(c, 'fiber', 'fibernetoverblik.dk')}."), kilde(TJEKDITNET, "Bredbåndskortlægningen")),
        vd("viden-kabel", "boks", "Hvornår giver kabel mest mening?", "Lav pris og ingen gravning", f"{pct(t['kabel'], A)} %",
           f'<p class="vd-lead">Når stikket allerede sidder der, og prisen er lavere end for fiber. {pct(t["kabel_1000"], t["kabel"])} % af kabeladresserne er registreret til mindst 1.000 Mbit/s.</p>' + _p("Hastigheden er delt med kvarteret, så udbyderne skriver »op til«. Mærker du fald om aftenen, så mål med kabel fra routeren, før du klager."), kilde(TJEKDITNET, "Bredbåndskortlægningen")),
        vd("viden-5g", "pil", "Hvornår er 5G nok?", "Hurtigt i gang, men følsomt for placering", f"{pct(t['mobil_1000'], A)} %",
           f'<p class="vd-lead">Når du er alene eller to, og routeren kan stå ved et vindue. {pct(t["mobil_1000"], A)} % af adresserne står til 1.000 Mbit/s mobilt, men det er målt udendørs.</p>' +
           _p(f"Vægge og afstand til masten tager en del af farten. Brug fortrydelsesretten til at prøve det af. Router, placering og datagrænser gennemgår jeg på {_soester(c, '5g', '5goverblik.dk')}."), kilde(TJEKDITNET, "Bredbåndskortlægningen")),
        vd("dsl", "kal", "Kan DSL stadig svare sig?", "Telefonstikket er på vej ud", "2029",
           f'<p class="vd-lead">Kun midlertidigt. TDC NET slukker kobbernettet i etaper og venter at være færdig i løbet af 2029.</p>' + _p((f"Det eneste DSL-tilbud, jeg har fundet med åben pris, er {e(bi['DSL']['udbyder_navn'])} til {kr(bi['DSL']['pris'])} kr./md. plus {kr(bi['DSL']['oprettelse'])} kr. i oprettelse. " if "DSL" in bi else "") + "På TDC NET's side kan du slå op, om der er en lukkedato for din adresse."), kilde(KOBBER, "TDC NET om kobbernettet")),
        vd("viden-fwa", "hus", "Hvad er fast trådløst bredbånd?", "Antenne på huset, mast i nærheden", kr(t["fwa"]),
           f'<p class="vd-lead">En antenne på facaden, der peger mod en bestemt mast. {kr(t["fwa"])} adresser kan få det, mest uden for byerne.</p>' + _p("Det leveres typisk af lokale selskaber, og derfor har jeg ingen priser på det. Slå adressen op på tjekditnet.dk for at se, hvem der er hos dig."), kilde(TJEKDITNET, "Bredbåndskortlægningen")),
        vd("viden-flere", "hast", "Hvor mange kan vælge mellem flere faste forbindelser?", "Jo flere, jo bedre forhandlingsplads", f"{pct(t['to_faste'], A)} %",
           f'<p class="vd-lead">{kr(t["to_faste"])} adresser har mindst to, og {kr(t["tre_faste"])} har både fiber, kabel og DSL.</p>' + _p("Har du to, kan du skifte teknologi, når en kampagne slutter, i stedet for at være afhængig af ét net."), f"{kilde(TJEKDITNET, 'Bredbåndskortlægningen')}, egen optælling"),
    ], "vh-h")
    faq = [
        ("Hvad er bedst, fiber eller kabel?", "Fiber har højest upload, kabel er ofte lettere at få sat op. Til streaming og almindelig brug klarer begge det samme. Se på prisen over to år, hvis du kan få begge."),
        ("Hvilket bredbånd er bedst til gaming?", "Et med kabel hele vejen til maskinen. Fiber og coax svinger mindre i svartid end en trådløs forbindelse, og netværkskabel frem for wifi gør forskel uanset teknologi."),
        ("Kan jeg få bredbånd uden router?", "Nej, men du får den som regel med eller til låns. I tabellen på forsiden kan du vælge kun at se tilbud, hvor en router er nævnt."),
        ("Hvordan ser jeg, hvilken teknologi jeg har i dag?", "Følg ledningen fra routeren. Går den til en fiberboks, er det fiber. Antennestik betyder kabel, og telefonstik betyder DSL. Er der kun strøm til, er det 4G eller 5G."),
    ]
    ind = (c["kort_svar"](ks) + '<div class="adr tab-adr boks-hvid" data-mode="tabel"><span class="tab-adr-l">Hvad kan din adresse få?</span>' + c["adr_felt"]("hv-adr", None, "Tjek") + '<p class="tab-adr-res" aria-live="polite" hidden></p></div>' +
           tab + valg + v + '<section class="boks-hvid"><h2>Når du har valgt teknologi</h2>' + _p('Så er resten et regnestykke. På <a href="/">forsiden</a> kan du nøjes med at se tilbud på den teknologi, og på siden om <a href="/billigt-bredbaand/">billigt bredbånd</a> kan du trække i en skyder for at regne over præcis den tid, du vil have det.') + "</section>" + c["faqblok"](faq, "/hvilket-bredbaand/"))
    c["shell"](sti="/hvilket-bredbaand/", titel="Hvilket bredbånd skal jeg vælge? Fiber, kabel eller 5G",
               beskrivelse=f"Guide til at vælge bredbånd ud fra adressen: fiber, kabel, 5G, DSL og fast trådløst forklaret med dækning på {kr(A)} adresser og aktuelle priser.",
               h1="Hvilket bredbånd skal jeg vælge?", krumme="Hvilket bredbånd", indhold=ind, faq=faq, js_adr=True)


# ------------------------------------------------------------------ om, privatliv, 404

def om_siden(c):
    S, e, T, kr, SL = c["SITE"], c["e"], c["TILBUD"], c["kr"], c["SELSKABER"]
    prov = sorted({a["udbyder_navn"] for a in T if a["provision"]}); uprov = sorted({a["udbyder_navn"] for a in T} - set(prov))
    hand = sum(1 for a in T if a.get("kilde_url"))
    ks = (f"Bredbåndoverblik sammenligner alle slags bredbånd til hjemmet. Jeg, {e(S['ejer'])}, ejer siden gennem {e(S['firma'])}, CVR {S['cvr']}. "
          "Hver pris har en kilde og en dato, og rækkefølgen er altid efter pris.")
    gr = (c["I_DAG"] - dt.timedelta(days=90)).isoformat(); log = []
    for a in T:
        ae = c["aendringer"](a["id"])
        for i in range(1, len(ae)):
            d, (p, it, md) = ae[i]; (pp, pit, pmd) = ae[i - 1][1]
            if d < gr: continue
            x = []
            if p != pp: x.append(f"normalpris nu {kr(p)} kr., før {kr(pp)} kr")
            if (it or 0) != (pit or 0) or md != pmd: x.append(f"kampagne nu {kr(it)} kr. i {md} mdr" if it else "kampagnen er taget af")
            log.append((d, f'<li><time datetime="{d}">{c["kort_dato"](d)}</time> {e(a["udbyder_navn"])}, {e(a["navn"])}: {", ".join(x)}.</li>'))
    for r in c["MANUEL"].get("rettelser", []):
        log.append((r["aflaest"], f'<li><time datetime="{r["aflaest"]}">{c["kort_dato"](r["aflaest"])}</time> Rettelse, {e(SL.get(r["udbyder"], {}).get("navn", r["udbyder"]))}: {e(r.get("note", ""))} {c["kilde"](r["url"], "Kilde")}</li>'))
    log.sort(key=lambda x: x[0], reverse=True)
    log_h = ('<section class="boks-hvid" id="aendringslog"><h2>Ændringslog</h2><details class="log"><summary class="log-s">De nyeste rettelser og prisændringer</summary><ul>' + "".join(x[1] for x in log[:8]) +
             '</ul><p class="lille">Højst otte punkter fra de seneste 90 dage. Listen bygges automatisk.</p></details></section>') if log else ""
    penge = (_p(f"Bestiller du gennem en knap mærket »Annoncelink«, får jeg provision. Det gælder lige nu {', '.join(e(x) for x in prov)}.",
                f"{', '.join(e(x) for x in uprov)} er med uden, at jeg tjener på det." if uprov else "") if prov else
             _p("Siden er ny, og ingen af knapperne giver mig provision endnu. Det kommer de til hos nogle af udbyderne, og så står der »Annoncelink« under knappen.")) + _p(
        "Provision flytter ikke et tilbud op. Den eneste undtagelse er, når to tilbud koster præcis det samme: Så står annoncøren først.")
    ind = (c["kort_svar"](ks) + '<section class="boks-hvid" id="emil"><h2>Hvem ejer siden?</h2>'
           f'<p class="om-foto"><img src="/assets/billeder/emil-rostgaard-320.webp" width="160" height="160" alt="{e(S["ejer"])}" decoding="async"></p>' +
           _p(f"Jeg hedder {e(S['ejer'])} og ejer {e(S['firma'])}. Jeg står også bag {_soester(c, 'fiber', 'fibernetoverblik.dk')} om fiber, {_soester(c, '5g', '5goverblik.dk')} om 5G og {_soester(c, 'mobil', 'telemobil.dk')} om mobilabonnementer.",
              "Bredbåndoverblik er til dig, der ikke har valgt teknologi endnu. De to andre går i dybden med hver deres.",
              f"Skriv til {e(S['kontakt'])}, hvis noget er forkert. Et link til udbyderens side gør det hurtigt at rette.") + f'<p><a href="{c["LINKEDIN"]}" rel="me noopener">Min profil på LinkedIn</a></p></section>' +
           '<section class="boks-hvid" id="metode"><h2>Sådan bliver tallene til</h2><ol class="trin">'
           f"<li><strong>Feed.</strong> {len(T) - hand} af {len(T)} tilbud kommer fra udbydernes datafeed hos Adtraction. Det hentes to gange i døgnet, sidst {c['dato'](c['FEED']['hentet'])}.</li>"
           f"<li><strong>Egen aflæsning.</strong> {hand} tilbud har jeg læst på udbyderens side, enten fordi de mangler i feedet, eller fordi feedet tager fejl. Siger to steder på udbyderens side noget forskelligt, bruger jeg den højeste pris.</li>"
           "<li><strong>Robot.</strong> Hver nat åbner et program de samme sider og ser efter, om tallene stadig står der. Kan de ikke genfindes i 14 dage, ryger tilbuddet ud.</li>"
           "<li><strong>Første år.</strong> Intropris gange kampagnemåneder, normalpris for resten og oprettelse oveni. Rabatter for at samle flere abonnementer er ikke med.</li>"
           f"<li><strong>Adresse.</strong> Hastighederne er fra {e(S['bbk']['kilde'])}. Fiber vises kun, hvis adressen kan få den hastighed, der sælges. Kabel, DSL og 5G sælges som »op til« og vises, når teknologien findes på adressen.</li>"
           "<li><strong>Udbydere på adressen.</strong> Listen kommer fra udbydernes indberetninger til Digitaliseringsstyrelsen. Står en udbyder ikke på den, skjuler jeg dens tilbud på fiber, kabel og DSL. Nye net kan mangle, for der skal kun indberettes én gang om året.</li>"
           "<li><strong>Andele.</strong> Procenterne er min egen optælling af adresserne i dataudtrækket. Styrelsens officielle dækningstal tæller kun adresser med bolig, sommerhus eller virksomhed, så de kan afvige.</li>"
           "<li><strong>Kommuner.</strong> Hvert postnummer tæller i den kommune, hvor de fleste af dets adresser ligger.</li></ol></section>"
           '<section class="boks-hvid" id="regler"><h2>Regler, jeg holder mig til</h2><ul><li>Kan jeg ikke dokumentere det, skriver jeg det ikke.</li><li>Jeg kårer ingen teknologi eller udbyder som den bedste. Jeg viser forskellen i tal.</li>'
           "<li>Udbydere, jeg ikke tjener på, vises på lige fod med de andre.</li><li>Jeg linker ikke til andre sammenligningssider end mine egne, og dem nævner jeg som mine.</li><li>Ingen opdigtede anmeldelser, stjerner eller tests.</li></ul></section>" + log_h +
           '<section class="boks-hvid" id="annoncer"><h2>Hvad jeg tjener på</h2>' + penge + "</section>"
           '<section class="boks-hvid"><h2>Det mangler</h2>' + _p("Udbydere, der kun viser pris efter adresse, erhvervsaftaler, tv-pakker og aftaler gennem boligforeninger er ikke med. Fast trådløst bredbånd er med i adressetjekket, men uden priser.") + "</section>")
    c["shell"](sti="/om-siden/", titel="Om Bredbåndoverblik: ejer, metode og annoncer", beskrivelse="Hvem der ejer Bredbåndoverblik, hvor priser og dækning kommer fra, hvordan de bliver tjekket, og hvordan siden tjener penge.",
               h1="Om Bredbåndoverblik", krumme="Om siden", indhold=ind, ekstra_ld=[{"@context": "https://schema.org", "@type": "AboutPage", "url": c["BASE"] + "/om-siden/", "mainEntity": c["PERSON"]}])


def privatliv(c):
    S, e = c["SITE"], c["e"]
    api = ("Når du vælger en adresse, sender din browser adressens id til vores server. Den spørger Digitaliseringsstyrelsen, hvem der leverer dér" + ("" if os.environ.get("HAR_UID") == "true" else ", og bruger vores egen side internetudbydere.nu som mellemled") + ". Svaret gemmes i syv dage uden din IP-adresse. For at bremse misbrug tæller vi opslag pr. IP-adresse i et par minutter, og dér står adressen ikke." if S.get("tjekditnet_api") else
           "Adresseopslaget foregår i din browser. Den henter en fil for dit postnummer, og vi får ikke at vide, hvilken adresse du vælger. Deler du et resultat, ligger adressen efter # i linket og bliver ikke sendt til serveren.")
    ind = (c["kort_svar"]("Vi sætter ingen cookies og bruger hverken statistik eller sporing på siden. Klikker du videre til en udbyder, gælder udbyderens egne regler.") +
           '<section class="boks-hvid"><h2>Dataansvarlig</h2>' + _p(f"{e(S['firma'])} ved {e(S['ejer'])}, CVR {S['cvr']}. Skriv til {e(S['kontakt'])}, hvis du har spørgsmål om privatliv.") + "</section>"
           '<section class="boks-hvid"><h2>Når du tjekker en adresse</h2>' + _p(api) + "</section>"
           '<section class="boks-hvid"><h2>Når du klikker på et annoncelink</h2>' + _p("Knapper mærket »Annoncelink« går gennem Adtraction, der registrerer klikket, så vi kan få provision. Adtraction og udbyderen kan sætte cookies på deres egne sider.") + "</section>"
           '<section class="boks-hvid"><h2>Teknisk log</h2>' + _p("Webhotellet Simply gemmer en almindelig serverlog med tidspunkt, IP-adresse og den side, der blev hentet. Vi bruger den ikke til at følge enkelte besøgende.") + "</section>")
    c["shell"](sti="/privatliv/", titel="Privatliv og cookies på Bredbåndoverblik", beskrivelse="Bredbåndoverblik sætter ingen cookies. Læs, hvad der sker med adressen i adressetjekket, og hvad et klik på et annoncelink udløser.",
               h1="Privatliv og cookies", krumme="Privatliv", indhold=ind)


def side404(c):
    c["shell"](sti="/404.html", titel="Siden findes ikke | Bredbåndoverblik", beskrivelse="Siden findes ikke. Gå til forsiden og se, hvilket bredbånd din adresse kan få, eller vælg en side i menuen øverst.",
               h1="Den side findes ikke", krumme="Siden findes ikke", noindex=True, indhold='<p>Måske er adressen ændret. <a href="/">Sammenlign bredbånd på forsiden</a>, eller vælg i menuen.</p>')
