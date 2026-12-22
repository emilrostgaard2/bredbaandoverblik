/* bredbaandoverblik.dk: faneblade pr. teknologi, filtre, sortering og beregnere.
   Alle tilbud står i HTML'en fra start. Her sættes og fjernes kun hidden. Intet hentes. */
(function () {
  document.documentElement.classList.remove("ingen-js");
  var mk = document.querySelector(".menu-knap");
  if (mk) mk.addEventListener("click", function () {
    var top = mk.closest(".top"), aaben = top.classList.toggle("aaben");
    mk.setAttribute("aria-expanded", aaben);
  });
  var tilstand = { f: null };   // adressens profil fra Bredbåndskortlægningen, sat af adressetjek.js
  var FELT = { fiber: 0, coax: 2, "5g": 5, "4g": 5, dsl: 4 };

  function foelge(r) {
    var ud = [], n = r.nextElementSibling;
    while (n && !n.hasAttribute("data-tilbud")) { ud.push(n); n = n.nextElementSibling; }
    return ud;
  }
  function saet(r, synlig) {
    r.hidden = !synlig;
    foelge(r).forEach(function (n) {
      if (n.classList.contains("r-kilde")) n.hidden = !synlig;
      else if (n.classList.contains("r-det") && !synlig) { n.hidden = true; var b = r.querySelector(".det-knap"); if (b) b.setAttribute("aria-expanded", "false"); }
    });
  }
  /* Fiber sælges med en fast hastighed, så den må ikke være højere end adressens. Kabel, DSL og 5G sælges
     som »op til«, så dér er det nok, at teknologien findes på adressen. */
  function navnKey(s) { return String(s).toLowerCase().replace(/[^a-z0-9æøå]/g, ""); }
  function paaAdressen(r) {
    if (!tilstand.f) return true;
    var t = r.getAttribute("data-t"), lev = tilstand.lev && tilstand.lev[t];
    /* Udbydere på adressen fra Digitaliseringsstyrelsen. Gælder kun fiber, kabel og DSL; mobilnet står ikke på listen. */
    if (lev) { var u = navnKey(r.getAttribute("data-udbyder")); if (!lev.some(function (n) { n = navnKey(n); return n.indexOf(u) === 0 || u.indexOf(n) === 0; })) return false; }
    var maks = tilstand.f[FELT[t]] || 0;
    return maks > 0 && (t !== "fiber" || +r.getAttribute("data-ned") <= maks);
  }
  function passer(r, f) {
    if (!paaAdressen(r)) return false;
    if (r._vk) for (var i = 0; i < r._vk.length; i++) {
      var v = r._vk[i], t = r.getAttribute("data-t");
      if (v === "opr0" ? +r.getAttribute("data-opr") !== 0
        : v === "ub" ? +r.getAttribute("data-binding") !== 0
        : v === "n1000" ? +r.getAttribute("data-ned") < 1000
        : v === "fast" ? t === "5g" || t === "4g"
        : r.getAttribute("data-" + v) !== "1") return false;
    }
    return !f || r.getAttribute("data-t") === f;
  }
  function anvend(sek) {
    var on = sek.querySelector(".faner button.on");
    var f = on ? on.getAttribute("data-ft") : "";
    var alle = sek.hasAttribute("data-alle") || f || tilstand.f;
    var vis = sek.querySelector(".vis-alle");
    var rk = sek.querySelectorAll("tr[data-tilbud]"), n = 0, synlige = 0;
    var vk = Array.prototype.map.call(sek.querySelectorAll(".vis-kun input:checked"), function (i) { return i.getAttribute("data-v"); });
    rk.forEach(function (r) { r._vk = vk; });
    rk.forEach(function (r, i) {
      var ok = passer(r, f);
      if (ok) n++;
      var s = ok && (alle || i < +(sek.getAttribute("data-start") || 1e9));
      saet(r, s);
      if (s) synlige++;
    });
    if (vis) vis.parentNode.hidden = !!alle || synlige >= n;
    var nr = 0;
    rk.forEach(function (r) { if (!r.hidden) { var c = r.querySelector(".r-n .nr"); if (c) c.textContent = ++nr; } });
    return n;
  }
  document.querySelectorAll(".sammenligning").forEach(function (sek) {
    var rk = sek.querySelectorAll("tr[data-tilbud]");
    var start = 0;
    rk.forEach(function (r) { if (!r.hidden) start++; });
    sek.setAttribute("data-start", start);
    sek.querySelectorAll(".faner button").forEach(function (b) {
      b.addEventListener("click", function () {
        sek.querySelectorAll(".faner button").forEach(function (x) { x.classList.toggle("on", x === b); x.setAttribute("aria-pressed", x === b); });
        anvend(sek);
      });
    });
    var vis = sek.querySelector(".vis-alle");
    if (vis) vis.addEventListener("click", function () { sek.setAttribute("data-alle", ""); anvend(sek); });
  });

  /* Pris over 6, 12 eller 24 måneder: intropris i kampagnemånederne, normalpris resten og oprettelse.
     Tallene ligger i rækkernes data-attributter; intet hentes. */
  function total(r, n) {
    var intro = +r.getAttribute("data-intro"), mdr = Math.min(+r.getAttribute("data-mdr"), n),
      pris = +r.getAttribute("data-pris"), opr = +r.getAttribute("data-opr");
    return (intro ? intro * mdr : 0) + pris * (n - (intro ? mdr : 0)) + opr;
  }
  function kr(n) { return String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, "."); }
  function noegle(r, s, n) {
    var pris = +r.getAttribute("data-pris"), ned = +r.getAttribute("data-ned");
    if (s === "min") return +r.getAttribute("data-min");
    if (s === "pris") return pris;
    if (s === "t24") return total(r, 24);
    if (s === "ppm") return pris / ned;
    if (s === "ned") return -ned;
    if (s === "bind") return +r.getAttribute("data-binding") * 1e5 + r._t;
    return r._t;
  }
  function ordne(sek) {
    var n = +(sek.getAttribute("data-p") || 12), s = sek.getAttribute("data-s") || "aar";
    var tb = sek.querySelector("tbody");
    var rk = Array.prototype.slice.call(sek.querySelectorAll("tr[data-tilbud]"));
    var maks = 0;
    rk.forEach(function (r) { r._t = total(r, n); if (r._t > maks) maks = r._t; });
    rk.forEach(function (r) { r._k = noegle(r, s, n); });
    rk.sort(function (a, b) { return a._k - b._k || a._t - b._t || (+b.getAttribute("data-prov")) - (+a.getAttribute("data-prov")); });
    rk.forEach(function (r, i) {
      var f = foelge(r);
      var mb = r.querySelector(".mb i"), aar = r.querySelector(".aar");
      if (mb) mb.style.width = Math.max(8, Math.round(100 * r._t / maks)) + "%";
      if (aar) aar.textContent = kr(r._t) + " kr.";
      r.classList.toggle("foerst", i === 0);
      tb.appendChild(r); f.forEach(function (x) { tb.appendChild(x); });
    });
    var h = sek.querySelector(".aar-h"); if (h) h.textContent = n === 12 ? "Første år" : "Første " + n + " mdr.";
    anvend(sek);
  }
  function periode(sek, n) { sek.setAttribute("data-p", n); ordne(sek); }
  window.bboPeriode = periode;
  document.querySelectorAll(".sorter").forEach(function (sel) {
    sel.addEventListener("change", function () { var sek = sel.closest(".sammenligning"); sek.setAttribute("data-s", sel.value); ordne(sek); });
  });
  document.querySelectorAll(".vis-kun input").forEach(function (i) {
    i.addEventListener("change", function () { var sek = i.closest(".sammenligning"); sek.setAttribute("data-alle", ""); anvend(sek); });
  });
  document.addEventListener("click", function (e) {
    var b = e.target.closest(".det-knap"); if (!b) return;
    var r = b.closest("tr"), d = foelge(r).filter(function (x) { return x.classList.contains("r-det"); })[0];
    if (!d) return;
    d.hidden = !d.hidden; b.setAttribute("aria-expanded", !d.hidden); b.textContent = d.hidden ? "Detaljer" : "Skjul detaljer";
  });
  document.querySelectorAll(".periode button").forEach(function (b) {
    b.addEventListener("click", function () {
      var sek = b.closest(".sammenligning");
      sek.querySelectorAll(".periode button").forEach(function (x) { x.classList.toggle("on", x === b); x.setAttribute("aria-pressed", x === b); });
      periode(sek, +b.getAttribute("data-p"));
    });
  });

  /* Tæl, hvad der passer, uden at ændre tabellen endnu. Bruges, mens scanningen kører. */
  window.bboTaelAdr = function (f, sek, lev) {
    var gl = tilstand.f, glLev = tilstand.lev, res = { rader: [], alleRader: [] };
    sek = sek || document.querySelector(".sammenligning"); if (!sek) return res;
    tilstand.f = f; tilstand.lev = lev;
    sek.querySelectorAll("tr[data-tilbud]").forEach(function (r) { res.alleRader.push(r); if (paaAdressen(r)) res.rader.push(r); });
    tilstand.f = gl; tilstand.lev = glLev;
    res.rader.sort(function (a, b) { return +a.getAttribute("data-aar") - +b.getAttribute("data-aar") || (+b.getAttribute("data-prov")) - (+a.getAttribute("data-prov")); });
    return res;
  };
  /* Kaldes af adressetjekket med adressens profil. Returnerer tilbuddene, der passer, billigste først. */
  window.bboSaetAdr = function (f, navn, lev) {
    tilstand.f = f; tilstand.lev = f ? lev : null; tilstand.navn = f ? navn || "" : "";
    var res = { rader: [], alleRader: [] };
    document.querySelectorAll(".sammenligning").forEach(function (sek, i) {
      var n = anvend(sek), rk = sek.querySelectorAll("tr[data-tilbud]"), tot = rk.length;
      if (i === 0) rk.forEach(function (r) { res.alleRader.push(r); if (paaAdressen(r)) res.rader.push(r); });
      sek.querySelectorAll(".faner button").forEach(function (b) {
        var t = b.getAttribute("data-ft"), a = 0;
        rk.forEach(function (r) { if (paaAdressen(r) && (!t || r.getAttribute("data-t") === t)) a++; });
        b.querySelector("small").textContent = a;
      });
      var bj = sek.querySelector(".adr-bjaelke");
      if (!bj) return;
      if (!f || n === tot) { bj.hidden = true; return; }
      bj.innerHTML = "<span>Viser <b>" + n + " af " + tot + "</b> tilbud, der passer til " + (lev ? "adressen og dens udbydere" : "teknologierne på adressen") + "</span>" +
        '<button type="button">Vis alle ' + tot + "</button>";
      bj.hidden = false;
      bj.querySelector("button").onclick = function () { sek.setAttribute("data-alle", ""); window.bboSaetAdr(null); };
    });
    res.rader.sort(function (a, b) { return +a.getAttribute("data-aar") - +b.getAttribute("data-aar") || (+b.getAttribute("data-prov")) - (+a.getAttribute("data-prov")); });
    document.dispatchEvent(new CustomEvent("bbo-adr", { detail: f }));
    return res;
  };

  /* Sammenlign op til tre tilbud side om side. Alle tal kommer fra rækkernes data-attributter. */
  var valgte = [], bar = null, skuffe = null;
  function attr(r, n) { return r.getAttribute(n); }
  function tegnBar() {
    if (!bar) {
      bar = document.createElement("div"); bar.className = "sml-bar"; bar.hidden = true;
      bar.innerHTML = '<span class="sml-t"></span><span class="sml-k"><button type="button" class="sml-ryd">Ryd</button><button type="button" class="knap sml-go">Sammenlign</button></span>';
      document.body.appendChild(bar);
      bar.querySelector(".sml-ryd").onclick = function () { valgte.slice().forEach(function (r) { slaa(r, false); }); };
      bar.querySelector(".sml-go").onclick = aabn;
    }
    bar.hidden = !valgte.length;
    document.body.classList.toggle("har-sml", valgte.length > 0);
    bar.querySelector(".sml-t").innerHTML = "<b>" + valgte.length + " valgt</b> · " + (valgte.length < 2 ? "vælg mindst 2" : "op til 3");
    bar.querySelector(".sml-go").disabled = valgte.length < 2;
    document.querySelectorAll(".sml-v input").forEach(function (i) {
      var r = i.closest("tr"); i.disabled = valgte.length >= 3 && valgte.indexOf(r) < 0;
    });
  }
  function slaa(r, til) {
    var i = valgte.indexOf(r);
    if (til && i < 0) valgte.push(r); if (!til && i >= 0) valgte.splice(i, 1);
    var cb = r.querySelector(".sml-v input"); if (cb) cb.checked = til;
    r.classList.toggle("sml-on", til);
    tegnBar();
  }
  document.querySelectorAll(".sml-v input").forEach(function (i) {
    i.addEventListener("change", function () { slaa(i.closest("tr"), i.checked); });
  });
  function aabn() {
    if (!skuffe) {
      skuffe = document.createElement("dialog"); skuffe.className = "sml-skuffe";
      document.body.appendChild(skuffe);
      skuffe.addEventListener("click", function (e) { if (e.target === skuffe || e.target.closest(".sml-luk")) skuffe.close(); });
    }
    var d = valgte.map(function (r) {
      var intro = +attr(r, "data-intro"), mdr = +attr(r, "data-mdr");
      return { r: r, ned: +attr(r, "data-ned"), op: +attr(r, "data-op"), intro: intro, mdr: mdr, pris: +attr(r, "data-pris"),
        opr: +attr(r, "data-opr"), bind: +attr(r, "data-binding"), a12: total(r, 12), a24: total(r, 24), slut: attr(r, "data-slut") };
    });
    function bedst(f, maks) {
      var v = d.map(f), m = maks ? Math.max.apply(null, v) : Math.min.apply(null, v);
      return function (i) { return v[i] === m && v.filter(function (x) { return x === m; }).length < d.length ? " class=\"bedst\"" : ""; };
    }
    var rk = [
      ["Teknologi", function (x) { return x.r.querySelector(".tek").textContent; }, function () { return ""; }],
      ["Data", function (x) { return attr(x.r, "data-data"); }, function () { return ""; }],
      ["Hastighed", function (x) { return kr(x.ned) + "/" + kr(x.op) + " Mbit/s"; }, bedst(function (x) { return x.ned; }, true)],
      ["Pris i kampagnen", function (x) { return x.intro ? kr(x.intro) + " kr./md. i " + x.mdr + " mdr." : "Ingen kampagne"; }, bedst(function (x) { return x.intro || x.pris; })],
      ["Pris efter kampagnen", function (x) { return kr(x.pris) + " kr./md."; }, bedst(function (x) { return x.pris; })],
      ["Oprettelse", function (x) { return kr(x.opr) + " kr."; }, bedst(function (x) { return x.opr; })],
      ["Binding", function (x) { return x.bind ? x.bind + " mdr." : "Ingen"; }, bedst(function (x) { return x.bind; })],
      ["Første år i alt", function (x) { return "<b>" + kr(x.a12) + " kr.</b>"; }, bedst(function (x) { return x.a12; })],
      ["Over 24 mdr. i alt", function (x) { return kr(x.a24) + " kr."; }, bedst(function (x) { return x.a24; })],
      ["Kampagnen slutter", function (x) { return x.slut; }, function () { return ""; }]
    ];
    var hoved = d.map(function (x) {
      var lg = x.r.querySelector(".r-logo img");
      return "<th scope=\"col\">" + (lg ? '<img src="' + lg.getAttribute("src") + '" alt="' + attr(x.r, "data-udbyder") + '" style="height:' + Math.round((+lg.getAttribute("height") || 22) * 1.1) + 'px;width:auto">' : "<b>" + attr(x.r, "data-udbyder") + "</b>") +
        "<span>" + attr(x.r, "data-navn") + "</span></th>";
    }).join("");
    var krop = rk.map(function (l) {
      return "<tr><th scope=\"row\">" + l[0] + "</th>" + d.map(function (x, i) { return "<td" + l[2](i) + ">" + l[1](x) + "</td>"; }).join("") + "</tr>";
    }).join("");
    var knapper = "<tr><th></th>" + d.map(function (x) {
      var a = x.r.querySelector(".r-knap a"), s = x.r.querySelector(".r-knap small");
      return "<td>" + (a ? a.outerHTML : "") + (s ? "<small>" + s.textContent + "</small>" : "") + "</td>";
    }).join("") + "</tr>";
    skuffe.innerHTML = '<div class="sml-in"><div class="sml-h"><h2>Sammenligning</h2><button type="button" class="sml-luk" aria-label="Luk">Luk ✕</button></div>' +
      '<p class="sml-u">Den blå celle har rækkens laveste pris eller højeste hastighed. Tallene er hentet fra tabellen.</p>' +
      '<div class="sml-rul"><table class="sml-tab"><thead><tr><th></th>' + hoved + "</tr></thead><tbody>" + krop + knapper + "</tbody></table></div></div>";
    if (skuffe.showModal) skuffe.showModal(); else skuffe.setAttribute("open", "");
  }

  /* Dækning pr. postnummer. Filen hentes først, når man skriver. */
  var dk = document.getElementById("dk-s");
  if (dk) {
    var dkData = null, dkRes = document.querySelector(".dk-res");
    function pct(a, b) { return b ? (Math.round(1000 * a / b) / 10).toFixed(1).replace(".", ",") : "0"; }
    function visDk() {
      var p = dk.value.replace(/\D/g, "");
      if (p.length < 4) return;
      (dkData ? Promise.resolve(dkData) : fetch("/assets/daekning.json").then(function (r) { return r.json(); })).then(function (d) {
        dkData = d; var x = d[p];
        if (!x) { dkRes.innerHTML = '<p class="dk-tom">Postnummer ' + p + " findes ikke i kortlægningen.</p>"; return; }
        dkRes.innerHTML = "<h3>" + p + " " + x[0] + ", " + kr(x[1]) + " adresser</h3><div class=\"dk-r\">" +
          [["Fiber", 2], ["Kabel", 3], ["DSL", 4], ["Fast trådløst", 5], ["Mobilt 1.000 Mbit/s", 6], ["Uden fiber, kabel og DSL", 8]].map(function (k) {
            return "<div>" + k[0] + "<b>" + pct(x[k[1]], x[1]) + " %</b></div>"; }).join("") + "</div>";
      }).catch(function () { dkRes.innerHTML = '<p class="dk-tom">Tallene kunne ikke hentes. Prøv igen om lidt.</p>'; });
    }
    dk.addEventListener("input", function () { if (dk.value.replace(/\D/g, "").length === 4) visDk(); });
    dk.addEventListener("keydown", function (e) { if (e.key === "Enter") { e.preventDefault(); visDk(); } });
    dk.parentNode.querySelector("button").addEventListener("click", visDk);
  }

  /* Ankre: tegn hele siden, før der rulles, så afsnit med content-visibility har deres rigtige højde. */
  function tilAnker(id, glat) {
    var el = id && document.getElementById(id); if (!el) return false;
    document.documentElement.classList.add("cv-af");
    requestAnimationFrame(function () { el.scrollIntoView({ behavior: glat ? "smooth" : "auto" }); });
    return true;
  }
  document.addEventListener("click", function (ev) {
    var a = ev.target.closest('a[href^="#"]'); if (!a || a.getAttribute("href").length < 2) return;
    var id = decodeURIComponent(a.getAttribute("href").slice(1));
    if (id.indexOf("adr=") === 0) return;
    if (tilAnker(id, true)) { ev.preventDefault(); history.pushState(null, "", "#" + id); }
  });
  if (location.hash && location.hash.indexOf("#adr=") !== 0) tilAnker(decodeURIComponent(location.hash.slice(1)), false);

  /* Danmarkskort: faneblad pr. teknologi, værktøjstip, postnumre pr. kommune, del og indlejr. */
  var dkort = document.getElementById("daekning-kort");
  if (dkort) {
    var fig = dkort.querySelector(".dkort-fig"), tip = dkort.querySelector(".dkort-tip"), mode = "k", akt = null, pnData = null;
    var KOL = { f: 2, k: 3, x: 4, w: 5, m: 6 }, NAVN = { f: "Fiber", k: "Kabel", x: "DSL", w: "Fast trådløst", m: "Mobilt 1.000 Mbit/s" };
    var TRIN = [[0, 237, 242, 246], [.25, 190, 217, 236], [.5, 116, 173, 215], [.75, 38, 121, 184], [1, 8, 58, 102]];
    var pctK = function (a, b) { return b ? (Math.round(1000 * a / b) / 10).toFixed(1).replace(".", ",") : "0"; };
    var farve = function (a) {
      for (var i = 1; i < TRIN.length; i++) if (a <= TRIN[i][0]) {
        var p = TRIN[i - 1], q = TRIN[i], t = (a - p[0]) / (q[0] - p[0]);
        return "rgb(" + [1, 2, 3].map(function (j) { return Math.round(p[j] + (q[j] - p[j]) * t); }).join(",") + ")";
      }
      return "rgb(8,58,102)";
    };
    var flyt = function (ev, p) {
      var r = fig.getBoundingClientRect(), n = +p.getAttribute("data-n");
      tip.innerHTML = "<b>" + p.getAttribute("data-kom") + "</b><span>" + Object.keys(NAVN).map(function (k) {
        var l = NAVN[k] + ": " + pctK(+p.getAttribute("data-" + k), n) + " %"; return k === mode ? "<strong>" + l + "</strong>" : l; }).join("<br>") + "<br>" + kr(n) + " adresser</span>";
      tip.hidden = false;
      var x = ev.clientX - r.left + 14, y = ev.clientY - r.top + 14;
      if (x + tip.offsetWidth > r.width) x = ev.clientX - r.left - tip.offsetWidth - 14;
      if (y + tip.offsetHeight > r.height) y = ev.clientY - r.top - tip.offsetHeight - 14;
      tip.style.left = Math.max(4, Math.min(x, r.width - tip.offsetWidth - 4)) + "px"; tip.style.top = Math.max(4, y) + "px";
    };
    var hm = document.querySelector(".hero-m"), hg = hm && hm.querySelector(".hero-g");
    if (hg) dkort.querySelector(".dkort-g").innerHTML = hg.innerHTML.replace(/ class="akt"/, "");
    var g = dkort.querySelector(".dkort-g"), pnBoks = dkort.querySelector(".dkort-pn");
    var visPn = function () {
      if (!akt) return;
      var k = akt.getAttribute("data-kom"), i = KOL[mode];
      (pnData ? Promise.resolve(pnData) : fetch("/assets/daekning.json").then(function (r) { return r.json(); })).then(function (d) {
        pnData = d;
        var l = Object.keys(d).filter(function (x) { return d[x][0] === k && d[x][1]; }).sort(function (a, b) { return d[b][i] / d[b][1] - d[a][i] / d[a][1]; });
        pnBoks.innerHTML = "<h4>" + k + ": " + NAVN[mode].toLowerCase().replace("dsl", "DSL") + " pr. postnummer</h4><p class=\"lille\">" + l.length + " postnumre, højeste andel først.</p><ul>" +
          l.map(function (x) { return "<li><span>" + x + "</span><b class=\"tal\">" + pctK(d[x][i], d[x][1]) + " %</b></li>"; }).join("") + "</ul>";
      }).catch(function () { pnBoks.innerHTML = ""; });
    };
    g.addEventListener("pointermove", function (ev) { var p = ev.target.closest("path[data-kom]"); if (p) flyt(ev, p); else tip.hidden = true; });
    g.addEventListener("pointerleave", function () { tip.hidden = true; });
    g.addEventListener("click", function (ev) {
      var p = ev.target.closest("path[data-kom]"); if (!p) return;
      flyt(ev, p);
      if (akt) akt.classList.remove("akt"); akt = p; p.classList.add("akt"); visPn();
    });
    dkort.querySelectorAll(".dkort-fane button").forEach(function (b) {
      b.addEventListener("click", function () {
        mode = b.getAttribute("data-m");
        dkort.querySelectorAll(".dkort-fane button").forEach(function (x) { x.classList.toggle("on", x === b); });
        g.querySelectorAll("path[data-kom]").forEach(function (p) { p.setAttribute("fill", farve(+p.getAttribute("data-" + mode) / +p.getAttribute("data-n"))); });
        dkort.querySelector(".dkort-tx").textContent = b.getAttribute("data-tekst"); visPn();
      });
    });
    /* Heroens kort: skift teknologi, peg på en kommune, og følg den adresse, der slås op. */
    if (hg) {
      var hTip = hm.querySelector(".hero-tip"), hMode = "k", valgtK = hg.querySelector(".akt"), hSti = Array.prototype.slice.call(hg.querySelectorAll("path[data-kom]"));
      var skilt = function (p) {
        if (!p) return;
        var n = +p.getAttribute("data-n"), l = hMode === "f" || hMode === "k" ? ["f", "k"] : ["f", "k", hMode], bb = p.getBBox();
        hTip.innerHTML = "<b>" + p.getAttribute("data-kom") + "</b>" + l.map(function (k) { return "<span>" + NAVN[k].replace(" Mbit/s", "") + " " + pctK(+p.getAttribute("data-" + k), n) + " %</span>"; }).join("");
        var sv = hm.querySelector("svg"), w = sv.clientWidth, h = sv.clientHeight, x = (bb.x + bb.width / 2 - 15) / 900 * w, y = (bb.y + bb.height / 2 - 20) / 675 * h;
        hTip.classList.toggle("venstre", x + 14 + hTip.offsetWidth > w); hTip.classList.toggle("op", y + 14 + hTip.offsetHeight > h + 20);
        hTip.style.left = x + "px"; hTip.style.top = y + "px";
        hSti.forEach(function (q) { q.classList.toggle("akt", q === p); });
        hg.appendChild(p);
      };
      hg.addEventListener("pointerover", function (ev) { var p = ev.target.closest("path[data-kom]"); if (p && !p.classList.contains("akt")) skilt(p); });
      hg.addEventListener("pointerleave", function () { skilt(valgtK); });
      hg.addEventListener("click", function (ev) { var p = ev.target.closest("path[data-kom]"); if (p) { valgtK = p; skilt(p); } });
      hm.querySelectorAll(".hero-fk button").forEach(function (b, _, alle) {
        b.addEventListener("click", function () {
          hMode = b.getAttribute("data-m");
          alle.forEach(function (x) { x.setAttribute("aria-pressed", String(x === b)); });
          hSti.forEach(function (p) { p.setAttribute("fill", farve(+p.getAttribute("data-" + hMode) / +p.getAttribute("data-n"))); });
          hm.querySelector(".hero-sum").textContent = b.getAttribute("data-sum") + " %"; hm.querySelector(".hero-tx").textContent = b.getAttribute("data-tekst"); skilt(valgtK);
        });
      });
      window.addEventListener("resize", function () { skilt(valgtK); });
      window.bboVisKommune = function (p) {
        (pnData ? Promise.resolve(pnData) : fetch("/assets/daekning.json").then(function (r) { return r.json(); })).then(function (d) {
          pnData = d; var k = d[p] && d[p][0], q = hSti.filter(function (x) { return x.getAttribute("data-kom") === k; })[0];
          if (!q) return;
          valgtK = q; skilt(q);
          var bb = q.getBBox();
          hm.querySelectorAll(".hero-ping").forEach(function (x) { x.remove(); });
          for (var i = 0; i < 3; i++) {
            var c = document.createElementNS("http://www.w3.org/2000/svg", "circle");
            c.setAttribute("cx", bb.x + bb.width / 2); c.setAttribute("cy", bb.y + bb.height / 2); c.setAttribute("r", 90);
            c.setAttribute("class", "hero-ping"); c.style.animationDelay = i * 0.45 + "s"; hm.querySelector("svg").appendChild(c);
          }
        }).catch(function () {});
      };
    }
    var del = dkort.querySelector(".dkort-del");
    del.addEventListener("click", function () {
      var url = location.origin + "/#daekning-kort";
      if (navigator.share) { navigator.share({ title: "Bredbånd pr. kommune i Danmark", url: url }).catch(function () {}); return; }
      (navigator.clipboard ? navigator.clipboard.writeText(url) : Promise.reject()).then(function () {
        del.textContent = "Link kopieret"; setTimeout(function () { del.textContent = "Del kortet"; }, 2200);
      }).catch(function () { del.textContent = url; });
    });
    var ind = dkort.querySelector(".dkort-ind"), emb = dkort.querySelector(".dkort-embed");
    ind.addEventListener("click", function () {
      emb.hidden = !emb.hidden; ind.setAttribute("aria-expanded", String(!emb.hidden));
      if (!emb.hidden) { var ta = emb.querySelector("textarea"); ta.focus(); ta.select(); }
    });
  }

  /* Billigste-siden: top 5 over 1–36 måneder. Regnes ud fra rækkerne i den første tabel. */
  var sl = document.getElementById("hb-mdr");
  if (sl) {
    var t1 = document.getElementById("t1"), ol = document.querySelector("#top5 .hb-liste"), besked = document.getElementById("hb-besked");
    var rader = Array.prototype.slice.call(t1.querySelectorAll("tr[data-tilbud]"));
    function rang(n) {
      return rader.filter(paaAdressen).map(function (r) { return { r: r, t: total(r, n) }; })
        .sort(function (a, b) { return a.t - b.t || (+b.r.getAttribute("data-prov")) - (+a.r.getAttribute("data-prov")); });
    }
    var leder12 = rang(12)[0].r;
    function navnPaa(r) { return r.getAttribute("data-udbyder") + " " + r.querySelector(".tek").textContent.replace("Kabel", "kabel").replace("Fiber", "fiber") + " " + kr(+r.getAttribute("data-ned")) + "/" + kr(+r.getAttribute("data-op")) + " Mbit/s"; }
    function tegn(n) {
      document.querySelector("#top5 .hb-n").textContent = n;
      document.querySelectorAll("#top5 .hb-sl-p button").forEach(function (b) { b.classList.toggle("on", +b.getAttribute("data-m") === n); });
      var l = rang(n);
      if (!l.length) { ol.innerHTML = ""; besked.textContent = "Ingen af tilbuddene passer til teknologierne på adressen."; return; }
      ol.innerHTML = l.slice(0, 5).map(function (x, i) {
        var r = x.r, lg = r.querySelector(".r-logo img"), a = r.querySelector(".r-knap a"), b = +r.getAttribute("data-binding");
        var k = a ? a.cloneNode(true) : null; if (k && k.classList.contains("knap-alm")) k.textContent = "Gå til " + r.getAttribute("data-udbyder");
        return '<li><span class="hb-nr tal">' + (i + 1) + '</span><span class="hb-logo">' + (r.querySelector(".r-logo").textContent.trim() ? "<b>" + r.getAttribute("data-udbyder") + "</b>" : lg ? lg.outerHTML : "") + '</span><span class="hb-t">' + r.getAttribute("data-navn") +
          "<small>" + kr(+r.getAttribute("data-ned")) + "/" + kr(+r.getAttribute("data-op")) + " Mbit/s · " + r.querySelector(".tek").textContent + " · " + (b ? b + " mdr. binding" : "ingen binding") + "</small></span>" +
          '<span class="hb-p"><b class="tal">' + kr(x.t) + " kr.</b><small>" + (n === 12 ? "første år" : n + " mdr. i alt") + "</small></span>" +
          '<span class="hb-k">' + (k ? k.outerHTML : "") + "</span></li>";
      }).join("");
      var f = l[0], lige = l.filter(function (x) { return x.t === f.t; });
      var t;
      if (lige.length > 1) t = "Ved " + n + " mdr. koster " + lige.map(function (x) { return navnPaa(x.r); }).join(" og ") + " det samme: " + kr(f.t) + " kr.";
      else if (f.r !== leder12) t = "Ved " + n + " mdr. er " + navnPaa(f.r) + " billigst med " + kr(f.t) + " kr. i alt. Det første år er det " + navnPaa(leder12) + ".";
      else t = "Ved " + n + " mdr. er " + navnPaa(f.r) + " billigst med " + kr(f.t) + " kr. i alt, oprettelse regnet med.";
      besked.textContent = t;
      besked.classList.toggle("skift-paa", lige.length > 1 || f.r !== leder12);
    }
    /* Adresse valgt: top 5 og de tre nøgletal regnes om, så de kun bruger tilbud, der passer. */
    var kpi = document.querySelector(".hb-kpi"), kpiStart = kpi && kpi.innerHTML, topH = document.querySelector("#top5 .hb-top"), topStart = topH.textContent;
    document.addEventListener("bbo-adr", function (ev) {
      var l = rang(12); leder12 = l.length ? l[0].r : null;
      topH.textContent = ev.detail && tilstand.navn ? "Top 5 på " + tilstand.navn : topStart;
      tegn(+sl.value);
      if (!kpi) return;
      if (!ev.detail || !l.length) { kpi.innerHTML = kpiStart; return; }
      var min = function (fn) { return l.map(function (x) { return { r: x.r, v: fn(x.r) }; }).sort(function (a, b) { return a.v - b.v; })[0]; };
      var a = min(function (r) { return +r.getAttribute("data-intro") || +r.getAttribute("data-pris"); }), b = min(function (r) { return +r.getAttribute("data-pris"); }), c = min(function (r) { return total(r, 24); });
      kpi.innerHTML = [["Laveste intropris", a, "pr. md., "], ["Lavest bagefter", b, "pr. md., "], ["Billigst i 2 år", c, "i alt, "]].map(function (x) {
        return "<div>" + x[0] + '<b class="tal">' + kr(x[1].v) + " kr.</b><span>" + x[2] + x[1].r.getAttribute("data-udbyder") + "</span></div>"; }).join("");
    });
    var vent = null;
    sl.addEventListener("input", function () { tegn(+sl.value); clearTimeout(vent); vent = setTimeout(function () { if (window.bboPeriode) window.bboPeriode(t1, +sl.value); t1.querySelectorAll(".periode button").forEach(function (b) { b.classList.toggle("on", +b.getAttribute("data-p") === +sl.value); }); }, 250); });
    document.querySelectorAll("#top5 .hb-sl-p button").forEach(function (b) {
      b.addEventListener("click", function () { sl.value = b.getAttribute("data-m"); sl.dispatchEvent(new Event("input")); });
    });
  }

  /* Skifteberegner: din normalpris i 12 mdr. mod det billigste første år med oprettelse. */
  var skNu = document.getElementById("sk-nu");
  if (skNu) {
    var tA = document.getElementById("t1"), alle = Array.prototype.slice.call(tA.querySelectorAll("tr[data-tilbud]"));
    function find(v) { var d = v.split("|"); return alle.filter(function (r) { return r.getAttribute("data-udbyder") === d[0] && r.getAttribute("data-t") === d[1] && r.getAttribute("data-navn") === d[2]; })[0]; }
    var skNed = document.getElementById("sk-ned"), skPris = document.getElementById("sk-pris"), skAnd = document.querySelector(".sk-anden"), skRes = document.querySelector(".sk-res");
    function beregn() {
      var v = skNu.value; skAnd.hidden = v !== "anden";
      if (!v) return;
      var nu = null, pris;
      if (v === "anden") { pris = +skPris.value; if (!pris) { skRes.innerHTML = '<p class="sk-tom">Skriv din pris pr. måned.</p>'; return; } }
      else { nu = find(v); if (!nu) return; pris = +nu.getAttribute("data-pris"); }
      var min = +skNed.value, tk = document.getElementById("sk-tek").value;
      var bedst = alle.filter(function (r) { return +r.getAttribute("data-ned") >= min && r !== nu && (!tk || (tk === "fast" ? !/^[45]g$/.test(r.getAttribute("data-t")) : r.getAttribute("data-t") === tk)); })
        .map(function (r) { return { r: r, t: total(r, 12) }; })
        .sort(function (a, b) { return a.t - b.t || (+b.r.getAttribute("data-prov")) - (+a.r.getAttribute("data-prov")); })[0];
      var nuTot = pris * 12;
      if (!bedst) { skRes.innerHTML = '<p class="sk-tom">Ingen andre tilbud passer til valget. Prøv en lavere hastighed eller en anden teknologi.</p>'; return; }
      var spar = nuTot - bedst.t, r = bedst.r, a = r.querySelector(".r-knap a"), s = r.querySelector(".r-knap small"), lg = r.querySelector(".r-logo img");
      skRes.innerHTML = '<p class="sk-l">De næste 12 måneder</p>' +
        (spar > 0 ? '<p class="sk-big">Spar ' + kr(spar) + " kr.</p>" : '<p class="sk-big sk-ingen">Du betaler allerede mindst</p>') +
        '<table class="sk-t"><tr><td>' + (nu ? nu.getAttribute("data-udbyder") + " " + nu.getAttribute("data-navn") : "Din pris") + ", 12 × " + kr(pris) + " kr.</td><td>" + kr(nuTot) + " kr.</td></tr>" +
        "<tr><td>" + r.getAttribute("data-udbyder") + " " + r.getAttribute("data-navn") + ", første år med oprettelse</td><td>" + kr(bedst.t) + " kr.</td></tr></table>" +
        (spar > 0 ? '<div class="sk-alt">' + (lg ? lg.outerHTML : "") + (a ? a.outerHTML : "") + "</div>" + (s ? '<small class="sk-s">' + s.textContent + "</small>" : "") : "");
    }
    [skNu, skNed, document.getElementById("sk-tek")].forEach(function (x) { x.addEventListener("change", beregn); });
    skPris.addEventListener("input", beregn);
    skNu.addEventListener("change", function () {
      if (skNu.value && skNu.value !== "anden") { var x = find(skNu.value); if (x) skNed.value = String(Math.min(1000, +x.getAttribute("data-ned"))); }
      beregn();
    });
  }

  /* Mobil: fast bjælke på billigste-siden med det billigste tilbud, når heroen er rullet væk */
  var t5 = document.getElementById("top5"), tb1 = document.getElementById("t1");
  if (t5 && tb1 && "IntersectionObserver" in window && !document.querySelector(".adr-resultat")) {
    var bar2 = document.createElement("div"); bar2.className = "stik stik-b";
    document.body.appendChild(bar2);
    function fyld() {
      var r = tb1.querySelector("tr[data-tilbud]:not([hidden])"); if (!r) return;
      var a = r.querySelector(".r-knap a"), k = a ? a.cloneNode(true) : null;
      if (k) { k.className = "stik-k"; if (a.classList.contains("knap-alm")) k.textContent = "Gå til"; }
      bar2.innerHTML = "<span>Billigst: <b>" + r.getAttribute("data-udbyder") + "</b> " + r.querySelector(".aar").textContent + "</span>" + (k ? k.outerHTML : "");
    }
    fyld();
    var synl = new Set();
    var io2 = new IntersectionObserver(function (es) {
      es.forEach(function (x) { if (x.isIntersecting) synl.add(x.target); else synl.delete(x.target); });
      fyld(); bar2.classList.toggle("on", synl.size === 0 && window.scrollY > 300);
    });
    io2.observe(t5); io2.observe(tb1);
    document.body.classList.add("har-stik");
  }
})();
