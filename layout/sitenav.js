/* Site bar: the channel list and which periods exist come from channels.json and periods.json in the
 * English folder (data-root points there from fr/). The EN | FR switch remembers the choice.
 * Without this script the bar still works for the page's own channel; it only adds the channel switcher. */
(function () {
  "use strict";
  var nav = document.getElementById("sitenav");
  if (!nav) return;
  var base = nav.getAttribute("data-base"), cur = nav.getAttribute("data-period");
  var lang = nav.getAttribute("data-lang"), root = nav.getAttribute("data-root") || "";
  var sel = document.getElementById("sn-chan");
  var KEY = "pisg-lang";

  function stored() { try { var v = localStorage.getItem(KEY); return v === "en" || v === "fr" ? v : ""; } catch (e) { return ""; } }
  function remember(v) { try { localStorage.setItem(KEY, v); } catch (e) {} }

  // Send people to the language they chose. Without a choice, a French browser gets the French
  // pages when it opens an English one; a French page is never moved without a choice.
  var want = stored() || (lang === "en" && /^fr/i.test(navigator.language || "") ? "fr" : lang);
  var other = nav.querySelector('.sn-langs a[data-lang="' + want + '"]');
  if (want !== lang && other) { location.replace(other.getAttribute("href") + location.hash); return; }
  Array.prototype.forEach.call(nav.querySelectorAll(".sn-langs a"), function (a) {
    a.addEventListener("click", function () { remember(a.getAttribute("data-lang")); });
  });

  function size() { document.documentElement.style.setProperty("--sn-h", nav.offsetHeight + "px"); }
  size();
  window.addEventListener("resize", size);

  // Finished weeks, months and years ("Last week", "Last month", "Last year" and a list of all of them).
  var UI = {
    en: { last: { week: "Last week", month: "Last month", year: "Last year" }, all: "Archives", week: "Weeks", month: "Months", year: "Years",
          none: "Available once the year is over", wk: "Week" },
    fr: { last: { week: "Semaine dernière", month: "Mois dernier", year: "Année dernière" }, all: "Archives", week: "Semaines", month: "Mois", year: "Années",
          none: "Disponible quand l’année sera terminée", wk: "Semaine" }
  }[lang];
  var DAY = 86400000;
  function isoMonday(y, w) {                         // Monday of ISO week w of year y, as a UTC date
    var jan4 = Date.UTC(y, 0, 4), dow = new Date(jan4).getUTCDay() || 7;
    return new Date(jan4 - (dow - 1) * DAY + (w - 1) * 7 * DAY);
  }
  function describe(kind, key) {
    var p;
    if (kind === "year") return key;
    if (kind === "month") {
      p = key.split("-");
      return new Date(Date.UTC(+p[0], +p[1] - 1, 1)).toLocaleDateString(lang, { month: "long", year: "numeric", timeZone: "UTC" });
    }
    p = key.split("-W");
    var a = isoMonday(+p[0], +p[1]), b = new Date(a.getTime() + 6 * DAY), o = { day: "numeric", month: "short", timeZone: "UTC" };
    return UI.wk + " " + +p[1] + " (" + a.toLocaleDateString(lang, o) + " – " + b.toLocaleDateString(lang, o) + ")";
  }
  function buildArchive(a) {
    var host = document.getElementById("sn-archive"), any = false;
    if (!host) return;
    ["week", "month", "year"].forEach(function (kind) {
      var keys = a[kind] || [], b = document.createElement(keys.length ? "a" : "span");
      b.className = "sn-last";
      b.textContent = UI.last[kind];
      if (keys.length) { b.href = base + "-" + keys[0]; any = true; if (keys[0] === cur) b.classList.add("active"); }
      else { b.classList.add("off"); b.title = UI.none; }
      host.appendChild(b);
    });
    var sel2 = document.createElement("select"), o = document.createElement("option");
    sel2.className = "sn-chan"; sel2.setAttribute("aria-label", UI.all);
    o.value = ""; o.textContent = UI.all + "…"; sel2.appendChild(o);
    ["week", "month", "year"].forEach(function (kind) {
      var keys = a[kind] || [];
      if (!keys.length) return;
      var g = document.createElement("optgroup");
      g.label = UI[kind];
      keys.forEach(function (k) {
        var op = document.createElement("option");
        op.value = k; op.textContent = describe(kind, k);
        if (k === cur) op.selected = true;
        g.appendChild(op);
      });
      sel2.appendChild(g);
    });
    sel2.onchange = function () { if (sel2.value) location.href = base + "-" + sel2.value; };
    if (sel2.querySelector("optgroup")) host.appendChild(sel2);
    host.hidden = !any;
    size();
  }

  function get(url) {
    return fetch(root + url, { cache: "no-cache" }).then(function (r) { return r.ok ? r.json() : null; }, function () { return null; });
  }
  Promise.all([get("channels.json"), get("periods.json"), get("archive.json")]).then(function (res) {
    var channels = res[0] && res[0].channels, periods = res[1], archive = res[2];
    if (archive && archive[base]) buildArchive(archive[base]);
    if (periods && periods[base]) {
      Array.prototype.forEach.call(nav.querySelectorAll(".sn-periods a[data-period]"), function (a) {
        var k = a.getAttribute("data-period");
        if (k && periods[base].indexOf(k) < 0) { a.classList.add("off"); a.setAttribute("aria-disabled", "true"); a.tabIndex = -1; }
      });
    }
    if (channels && sel) {
      var html = "";
      channels.forEach(function (c) {
        var b = String(c.file || "").replace(/\.html?$/i, "");
        if (!b) return;
        html += '<option value="' + b.replace(/"/g, "&quot;") + '"' + (b === base ? " selected" : "") + ">"
          + String(c.name).replace(/&/g, "&amp;").replace(/</g, "&lt;") + "</option>";
      });
      if (html) {
        sel.innerHTML = html;
        sel.onchange = function () {
          var t = sel.value, p = (periods && periods[t]) || [];
          location.href = t + (cur && p.indexOf(cur) >= 0 ? "-" + cur : "");
        };
      }
    }
    size();
  });
})();
