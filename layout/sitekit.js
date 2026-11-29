/* sitekit.js - the usual kit of a public site, for every page of a pisg site (see sitekit.css):
   light / dark slider (dark by default), skip link, new-tab hint for screen readers, a one-time
   "no cookies" notice, badges, and the profile card shown when the mouse rests on a nick.
   Everything it remembers stays in the visitor's own browser (localStorage: pisg-theme, pisg-lang, pisg-notice).
   window.PISG_KIT = { root: "../" } tells it where the privacy, terms and cookies pages are, from this page. */
(function () {
  "use strict";
  var K = window.PISG_KIT = window.PISG_KIT || {};
  var root = K.root || "";
  var legal = K.legal !== undefined ? K.legal : root;                   // where the privacy, terms and cookies pages are
  var doc = document, de = doc.documentElement;

  function get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function set(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* private mode: nothing is kept, nothing breaks */ } }
  function lang() {
    var l = (de.getAttribute("lang") || "").slice(0, 2).toLowerCase();
    if (l !== "fr" && l !== "en") l = get("pisg-lang") || ((navigator.language || "en").slice(0, 2).toLowerCase());
    return l === "fr" ? "fr" : "en";
  }
  function el(tag, cls, text) {
    var e = doc.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }

  var T = {
    en: {
      skip: "Skip to content", newtab: "(opens in a new tab)", theme: "Dark mode",
      notice: "<b>No cookies, no tracking.</b> This site only remembers your language, your light or dark choice and that you saw this notice, in your own browser.",
      ok: "Got it", cookies: "Cookie policy", privacy: "Privacy",
      lines: "Lines", days: "Active days", last: "Last seen", top: "Top channels", go: "View full profile", of: "of",
      today: "today", yesterday: "yesterday", ago: "d ago", since: "Here since", peak: "Peak hour"
    },
    fr: {
      skip: "Passer au contenu", newtab: "(s'ouvre dans un nouvel onglet)", theme: "Mode sombre",
      notice: "<b>Aucun témoin, aucun pistage.</b> Ce site retient seulement votre langue, votre choix clair ou sombre et le fait que vous avez vu cet avis, dans votre propre navigateur.",
      ok: "Compris", cookies: "Politique relative aux témoins", privacy: "Confidentialité",
      lines: "Lignes", days: "Jours actifs", last: "Dernière fois", top: "Canaux principaux", go: "Voir le profil complet", of: "sur",
      today: "aujourd'hui", yesterday: "hier", ago: "j", since: "Ici depuis", peak: "Heure de pointe"
    }
  };

  /* ---- the badges: one list, used by the cards, the personal pages and (as titles) the rankings ---- */
  var BADGES = {
    b_crown:     ["&#x1F451;", "Top of a channel",        "En tête d'un canal",          "First of a channel with at least 10 people", "Premier d'un canal d'au moins 10 personnes"],
    b_fire:      ["&#x1F525;", "On fire",                 "En feu",                            "7 days or more in a row",                  "7 jours de suite ou plus"],
    b_veteran:   ["&#x1F396;", "Veteran",                 "Vétéran",                 "100 active days or more",                  "100 jours actifs ou plus"],
    b_night:     ["&#x1F989;", "Night owl",               "Oiseau de nuit",                    "Mostly writes between 0h and 5h",          "Écrit surtout entre 0 h et 5 h"],
    b_morning:   ["&#x1F426;", "Early bird",              "Lève-tôt",                "Mostly writes between 6h and 11h",         "Écrit surtout entre 6 h et 11 h"],
    b_afternoon: ["&#x2600;",  "Afternoon person",        "Gens d'après-midi",            "Mostly writes between 12h and 17h",        "Écrit surtout entre 12 h et 17 h"],
    b_evening:   ["&#x1F306;", "Evening regular",         "Habitué du soir",              "Mostly writes between 18h and 23h",        "Écrit surtout entre 18 h et 23 h"],
    b_curious:   ["&#x2753;",  "Curious",                 "Curieux",                           "12% of the lines ask a question",          "12 % des lignes posent une question"],
    b_sharer:    ["&#x1F517;", "Link sharer",             "Partageur de liens",                "Shares a link in 3% of the lines",         "Partage un lien dans 3 % des lignes"],
    b_loud:      ["&#x1F4E2;", "Loud",                    "Bruyant",                           "3% of the lines are in capitals",          "3 % des lignes sont en majuscules"],
    b_wordy:     ["&#x1F4AC;", "Wordy",                   "Bavard",                            "10 words per line or more",                "10 mots par ligne ou plus"],
    b_newcomer:  ["&#x1F331;", "Newcomer",                "Nouveau",                           "First seen in the last 30 days",           "Vu pour la première fois il y a moins de 30 jours"]
  };
  function badge(id, small) {
    var b = BADGES[id];
    if (!b) return null;
    var fr = lang() === "fr", e = el("span", "bd " + id + (small ? " sm" : "")), i = el("i");
    i.innerHTML = b[0];
    i.setAttribute("aria-hidden", "true");
    e.appendChild(i);
    e.title = (fr ? b[2] : b[1]) + " - " + (fr ? b[4] : b[3]);
    if (small) { e.setAttribute("role", "img"); e.setAttribute("aria-label", fr ? b[2] : b[1]); }
    else e.appendChild(doc.createTextNode(fr ? b[2] : b[1]));
    return e;
  }
  K.badge = badge;
  function fillBadges() {
    doc.querySelectorAll("[data-badges]").forEach(function (box) {
      box.textContent = "";
      (box.getAttribute("data-badges") || "").split(" ").forEach(function (id) {
        var b = badge(id, false);
        if (b) box.appendChild(b);
      });
    });
  }

  /* ---- light / dark ---- */
  function applyTheme(t) {
    de.setAttribute("data-theme", t);
    doc.querySelectorAll(".kit-theme").forEach(function (b) { b.setAttribute("aria-checked", t === "dark" ? "true" : "false"); });
  }
  var theme = get("pisg-theme") === "light" ? "light" : "dark";
  applyTheme(theme);

  var SVG_SUN = '<svg class="s" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>';
  var SVG_MOON = '<svg class="m" viewBox="0 0 24 24" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>';
  function addSwitch() {
    if (doc.querySelector(".kit-theme")) return;
    var b = el("button", "kit-theme");
    b.type = "button";
    b.setAttribute("role", "switch");
    b.innerHTML = SVG_SUN + SVG_MOON;
    b.addEventListener("click", function () {
      theme = theme === "dark" ? "light" : "dark";
      set("pisg-theme", theme);
      applyTheme(theme);
    });
    var host = doc.querySelector(".sn-langs, .langs, .lang");
    if (host && host.parentNode) host.parentNode.insertBefore(b, host.nextSibling);
    else { b.className += " float"; doc.body.appendChild(b); }
    applyTheme(theme);
  }

  /* ---- skip link, new-tab hint ---- */
  function addSkip() {
    if (doc.querySelector(".kit-skip")) return;
    var main = doc.querySelector("main, [role=main], #kit-main, .card, article");
    if (!main) return;
    if (!main.id) main.id = "kit-main";
    main.setAttribute("tabindex", "-1");
    var a = el("a", "kit-skip");
    a.href = "#" + main.id;
    a.addEventListener("click", function () { main.focus(); });
    doc.body.insertBefore(a, doc.body.firstChild);
  }
  function addNewTabHint() {
    var links = doc.querySelectorAll('a[target="_blank"]');
    if (!links.length) return;
    var hint = el("span", "kit-sr");
    hint.id = "kit-newtab";
    doc.body.appendChild(hint);
    links.forEach(function (a) {
      a.setAttribute("aria-describedby", "kit-newtab");
      if (!/noopener/.test(a.rel || "")) a.rel = ((a.rel || "") + " noopener").trim();
    });
  }

  /* ---- one-time notice ---- */
  var bar = null;
  function addNotice() {
    if (get("pisg-notice") === "1") return;
    bar = el("div", "kit-notice");
    bar.setAttribute("role", "region");
    var p = el("p"), acts = el("div", "acts");
    p.id = "kit-notice-text";
    bar.setAttribute("aria-labelledby", "kit-notice-text");
    var a1 = el("a"), a2 = el("a"), ok = el("button", "kit-btn");
    a1.setAttribute("data-k", "cookies"); a2.setAttribute("data-k", "privacy"); ok.setAttribute("data-k", "ok");
    ok.type = "button";
    ok.addEventListener("click", function () { set("pisg-notice", "1"); bar.hidden = true; });
    acts.appendChild(a1); acts.appendChild(a2); acts.appendChild(ok);
    bar.appendChild(p); bar.appendChild(acts);
    doc.body.appendChild(bar);
    renderNotice();
  }
  function renderNotice() {
    if (!bar) return;
    var t = T[lang()];
    bar.querySelector("p").innerHTML = t.notice;
    var a = bar.querySelectorAll("a");
    a[0].textContent = t.cookies; a[0].href = legal + "cookies";
    a[1].textContent = t.privacy; a[1].href = legal + "privacy#" + lang();
    bar.querySelector("button").textContent = t.ok;
  }

  /* ---- texts that follow the language ---- */
  function labels() {
    var t = T[lang()];
    doc.querySelectorAll(".kit-theme").forEach(function (b) { b.setAttribute("aria-label", t.theme); b.title = t.theme; });
    var s = doc.querySelector(".kit-skip"); if (s) s.textContent = t.skip;
    var h = doc.getElementById("kit-newtab"); if (h) h.textContent = t.newtab;
    renderNotice();
    fillBadges();
  }

  /* ---- the profile card ---- */
  var cache = {}, card = null, showT = 0, hideT = 0, anchor = null;
  function load(url) {
    if (!cache[url]) cache[url] = fetch(url + ".json", { credentials: "omit" }).then(function (r) {
      if (!r.ok) throw new Error(r.status);
      return r.json();
    });
    return cache[url];
  }
  function hue(s) { var h = 0; for (var i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) % 360; return h; }
  function fmtDate(iso) {
    var p = iso.split("-"), d = new Date(+p[0], +p[1] - 1, +p[2]);
    return d.toLocaleDateString(lang(), { year: "numeric", month: "short", day: "numeric" });
  }
  function ago(iso) {
    var t = T[lang()], p = iso.split("-"), d = new Date(+p[0], +p[1] - 1, +p[2]), n = new Date();
    var days = Math.round((new Date(n.getFullYear(), n.getMonth(), n.getDate()) - d) / 86400000);
    return days <= 0 ? t.today : days === 1 ? t.yesterday : days + " " + t.ago;
  }
  function num(n) { return Number(n).toLocaleString(lang()); }

  function build(d, href) {
    var t = T[lang()], h = hue(d.n);
    var c = el("div", "uc");
    c.setAttribute("role", "dialog");
    c.setAttribute("aria-label", d.n);
    var ban = el("div", "uc-banner");
    ban.style.background = "linear-gradient(120deg, hsl(" + h + ",70%,42%), hsl(" + ((h + 50) % 360) + ",75%,52%))";
    c.appendChild(ban);
    var av = el("div", "uc-av");
    av.style.background = "hsl(" + h + ",55%,40%)";
    if (d.pic) { var im = el("img"); im.alt = ""; im.src = d.pic; av.textContent = ""; av.appendChild(im); }
    else av.textContent = d.n.replace(/^[^A-Za-z0-9À-ɏ]+/, "").charAt(0) || d.n.charAt(0);
    c.appendChild(av);
    if (d.b && d.b.length) {
      var bb = el("div", "uc-badges");
      d.b.slice(0, 6).forEach(function (id) { var b = badge(id, true); if (b) bb.appendChild(b); });
      c.appendChild(bb);
    }
    var body = el("div", "uc-body");
    body.appendChild(el("h3", "uc-name", d.n));
    body.appendChild(el("p", "uc-sub", t.since + " " + fmtDate(d.first) + (d.pk !== undefined ? " · " + t.peak + " " + d.pk + "h" : "")));
    if (d.bio) body.appendChild(el("p", "uc-bio", d.bio));
    var st = el("div", "uc-stats");
    [[num(d.lines), t.lines], [num(d.days), t.days], [ago(d.last), t.last]].forEach(function (x) {
      var s = el("div"); s.appendChild(el("b", "", x[0])); s.appendChild(el("span", "", x[1])); st.appendChild(s);
    });
    body.appendChild(st);
    if (d.ch && d.ch.length) {
      body.appendChild(el("h4", "", t.top));
      var top = d.ch[0][1] || 1;
      d.ch.forEach(function (r) {
        var row = el("div", "uc-row");
        row.appendChild(el("span", "", r[0]));
        row.appendChild(el("em", "", "#" + num(r[2]) + " " + t.of + " " + num(r[3])));
        var bar = el("i"), fill = el("b");
        fill.style.width = Math.max(3, Math.round(100 * r[1] / top)) + "%";
        bar.appendChild(fill); row.appendChild(bar);
        body.appendChild(row);
      });
    }
    var go = el("a", "uc-go", t.go + " →");
    go.href = href;
    body.appendChild(go);
    c.appendChild(body);
    c.addEventListener("mouseenter", function () { clearTimeout(hideT); });
    c.addEventListener("mouseleave", scheduleHide);
    return c;
  }
  function place(a) {
    var r = a.getBoundingClientRect(), w = card.offsetWidth, h = card.offsetHeight, vw = de.clientWidth, vh = de.clientHeight;
    var left = Math.min(Math.max(8, r.left), vw - w - 8);
    var top = r.bottom + 8;
    if (top + h > vh - 8) top = Math.max(8, r.top - h - 8);
    card.style.left = left + "px";
    card.style.top = top + "px";
  }
  function hide() {
    clearTimeout(showT);
    if (card) { var c = card; card = null; c.classList.remove("on"); setTimeout(function () { if (c.parentNode) c.parentNode.removeChild(c); }, 200); }
    anchor = null;
  }
  function scheduleHide() { clearTimeout(hideT); hideT = setTimeout(hide, 180); }
  function show(a) {
    var href = a.href;
    load(href).then(function (d) {
      if (anchor !== a) return;                           // the mouse left while it loaded
      if (card && card.parentNode) card.parentNode.removeChild(card);
      card = build(d, href);
      doc.body.appendChild(card);
      place(a);
      requestAnimationFrame(function () { if (card) card.classList.add("on"); });
    }).catch(function () { /* no card for this nick: the link still works */ });
  }
  function enter(a) {
    clearTimeout(hideT);
    if (anchor === a) return;
    hide();
    anchor = a;
    showT = setTimeout(function () { show(a); }, 500);
  }
  function target(e) { return e.target && e.target.closest ? e.target.closest("a.pu") : null; }
  var canHover = window.matchMedia && window.matchMedia("(hover: hover)").matches;
  if (canHover) {
    doc.addEventListener("mouseover", function (e) { var a = target(e); if (a) enter(a); });
    doc.addEventListener("mouseout", function (e) { if (target(e)) scheduleHide(); });
  }
  doc.addEventListener("focusin", function (e) { var a = target(e); if (a) enter(a); });
  doc.addEventListener("focusout", function (e) { if (target(e)) scheduleHide(); });
  doc.addEventListener("keydown", function (e) { if (e.key === "Escape") hide(); });
  window.addEventListener("scroll", function () { if (card) hide(); }, { passive: true });

  /* ---- go ---- */
  function start() {
    addSwitch();
    addSkip();
    addNewTabHint();
    addNotice();
    labels();
    new MutationObserver(labels).observe(de, { attributes: true, attributeFilter: ["lang"] });
  }
  if (doc.readyState === "loading") doc.addEventListener("DOMContentLoaded", start); else start();
})();
