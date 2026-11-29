#!/usr/bin/env python3
"""Write one stats page per person: output/u/<name>.html, served at <BASE>/u/<name>.

Run it after ./pisg (see the crontab):  python3 scripts/pisg-users.py

One pass over every channel log that pisg reads (the same Logfile / LogDir blocks as pisg-periods.py),
so all the people of all the channels cost one read of the logs, not one read each.

Who is who comes from the <user nick=".." alias=".."> lines of pisg.cfg and its includes, the same
ones pisg uses, so "Bob", "Bob-" and "Bob_" are one person. aliases.auto.cfg (nicks that share an
authenticated Undernet host) is used for the merge, which is where the hosts are used.

Privacy (the policy page is <BASE>/privacy):
 * no hostmask is ever written to a page;
 * the nicks a page lists as "also known as" are only the ones the person gave themself
   (pisg.cfg, users.cfg, profiles.cfg). Nicks merged from hosts are counted but never named;
 * <user ignore="Y"> (optout.cfg) and bots (sex="b") get no page, and an old page of theirs is deleted;
 * a person needs MIN_LINES lines before getting a page; there is no list of the pages.
"""
import datetime as dt
import html
import importlib.util
import os
import re
import sys

PISG_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(PISG_DIR, "output", "u")
MIN_LINES = 20
BASE = os.environ.get("PISG_BASE_URL", "").rstrip("/")      # where the statistics are served, e.g. /undernet
SITE = os.environ.get("PISG_SITE_NAME", "pisg")             # name shown in the page title
AUTO_CFG = "aliases.auto.cfg"

spec = importlib.util.spec_from_file_location("periods", os.path.join(PISG_DIR, "scripts", "pisg-periods.py"))
periods = importlib.util.module_from_spec(spec)
spec.loader.exec_module(periods)

USER = re.compile(r"<user\s+([^>]*)>", re.I)
ATTR = re.compile(r'(\w+)\s*=\s*(["\'])(.*?)\2')
INCLUDE = re.compile(r'<include\s*=\s*(["\'])(.+?)\1\s*>')
MSG = re.compile(rb"^\[(\d\d):\d\d(?::\d\d)?\] (?:<[@+%&~!]?([^>\s]+)>|Action: (\S+)|\* (\S+)) ?(.*)", re.S)
NICKCHANGE = re.compile(rb"^\[\d\d:\d\d(?::\d\d)?\] (?:Nick change: (\S+) -> (\S+)|\*\*\* (\S+) is now known as (\S+))")
DAY_FILE = re.compile(r"^(\d{4})-(\d\d)-(\d\d)\.log$")


def safename(nick):
    """Same rule as pisg-service.tcl: a-z 0-9 _ - stay, everything else becomes ~hex."""
    return "".join(chr(b) if 97 <= b <= 122 or 48 <= b <= 57 or b in (95, 45) else "~%02x" % b
                   for b in nick.encode("utf-8").lower())     # bytes.lower() is ASCII only, like Perl's lc


def config_files(path, seen, acc):
    """[(path, text)] of the config and its includes, comment lines dropped."""
    path = os.path.abspath(path)
    if path in seen or not os.path.isfile(path):
        return
    seen.add(path)
    with open(path, encoding="utf-8", errors="replace") as fh:
        text = "".join(l for l in fh if not l.lstrip().startswith("#"))
    acc.append((path, text))
    for m in INCLUDE.finditer(text):
        if os.path.abspath(m.group(2)) != periods.OUT_CFG:
            config_files(m.group(2), seen, acc)


class People:
    """Maps any nick seen in the logs to the person it belongs to."""

    def __init__(self):
        self.exact, self.wild = {}, []          # alias (lowercase) -> key; [(regex, key)]
        self.info = {}                          # key -> {"nick", "pic", "link", "own": set of own aliases}
        self.skip = set()                       # keys that get no page
        self.cache = {}
        files = []
        config_files(periods.MAIN_CFG, set(), files)
        for path, text in files:
            own = os.path.basename(path) != AUTO_CFG
            for m in USER.finditer(text):
                a = {k.lower(): v for k, _, v in ATTR.findall(m.group(1))}
                nick = a.get("nick")
                if not nick:
                    continue
                key = nick.lower()
                info = self.info.setdefault(key, {"nick": nick, "pic": "", "link": "", "own": set()})
                info["pic"] = info["pic"] or a.get("pic", "")
                info["link"] = info["link"] or a.get("link", "")
                if a.get("ignore", "").upper() == "Y" or a.get("sex", "").lower() == "b":
                    self.skip.add(key)
                self.exact[key] = key
                for al in a.get("alias", "").split():
                    if "*" in al:
                        self.wild.append((re.compile("^" + ".*".join(map(re.escape, al.lower().split("*"))) + "$"), key))
                    else:
                        self.exact.setdefault(al.lower(), key)
                    if own:
                        info["own"].add(al)

    def key(self, nick):
        low = nick.lower()
        k = self.cache.get(low)
        if k is None:
            k = self.exact.get(low)
            if k is None:
                for rx, key in self.wild:
                    if rx.match(low):
                        k = key
                        break
            self.cache[low] = k = k or low
        return k


class Stats:
    __slots__ = ("lines", "words", "chars", "hours", "chans", "months", "days", "first", "last", "shown", "canon")

    def __init__(self):
        self.lines = self.words = self.chars = 0
        self.hours = [0] * 24
        self.chans, self.months, self.days = {}, {}, set()
        self.first = self.last = None
        self.shown = self.canon = ""


def add(stats, tracker, day, hour, nick, text, chan):
    nick = nick.decode("utf-8", "replace")
    key = tracker.key(nick)
    if key in tracker.skip:
        return
    s = stats.get(key)
    if s is None:
        s = stats[key] = Stats()
        s.shown = nick
    if not s.canon and nick.lower() == key:
        s.canon = nick
    s.lines += 1
    s.words += len(text.split())
    s.chars += len(text.rstrip(b"\r\n"))
    s.hours[hour] += 1
    s.chans[chan] = s.chans.get(chan, 0) + 1
    ym = (day.year, day.month)
    s.months[ym] = s.months.get(ym, 0) + 1
    s.days.add(day)
    if s.first is None or day < s.first:
        s.first = day
    if s.last is None or day > s.last:
        s.last = day


class Tracker:
    """pisg's NickTracking for one channel: "Nick change: A -> B" makes B the same person as A.

    pisg keeps the first nick of a chain as the name on the page, and starts from the aliases of the
    configuration for every channel. This copies add_alias() / find_alias() of modules/Pisg/Common.pm so the
    nick a channel page shows is the nick this script writes a page for.
    """

    def __init__(self, people):
        self.people = people
        self.skip = people.skip
        self.al = {}                                        # nicks learned from nick changes (lowercase -> person)

    def known(self, low):
        return self.al.get(low) or self.people.exact.get(low)

    def key(self, nick):
        low = nick.lower()
        k = self.al.get(low)
        if k is None:
            k = self.people.key(nick)
            if k != low:                                    # pisg stores what a wildcard alias found
                self.al[low] = k
        return k

    def change(self, old, new):
        n, a = self.key(old), self.key(new)
        dn, da = self.known(n), self.known(a)
        if dn is None:
            if da is None:
                self.al[n] = self.al[a] = n
            else:
                self.al[n] = da
        elif da is None:
            self.al[a] = dn


def line_of(stats, tracker, day, line, chan):
    m = MSG.match(line)
    if m:
        add(stats, tracker, day, int(line[1:3]), m.group(2) or m.group(3) or m.group(4), m.group(5), chan)
        return
    m = NICKCHANGE.match(line)
    if m:
        tracker.change((m.group(1) or m.group(3)).decode("utf-8", "replace"),
                       (m.group(2) or m.group(4)).decode("utf-8", "replace"))


def scan(people):
    stats, chans = {}, []
    for name, opts, logfiles in periods.channels(periods.read_cfg(periods.MAIN_CFG, set())):
        page = os.path.basename(opts["outputfile"])[:-5]
        chans.append((name, page))
        logdir = opts.get("_logdir", "")
        tracker = Tracker(people)
        if logdir:
            for f in sorted(os.listdir(logdir)) if os.path.isdir(logdir) else ():
                m = DAY_FILE.match(f)
                if not m:
                    continue
                day = dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
                with open(os.path.join(logdir, f), "rb") as fh:
                    for line in fh:
                        line_of(stats, tracker, day, line, name)
        else:
            for path in logfiles:
                if not os.path.isfile(path):
                    continue
                for day, line in periods.log_days(path):
                    line_of(stats, tracker, day, line, name)
    return stats, dict(chans)


# ---- page ---------------------------------------------------------------------------------------

CSS = """
:root{--bg:#0b0d12;--card:#141824;--line:#232a3d;--fg:#e6e9f2;--dim:#8d96ad;--a:#ff8a1f;--b:#37e08a;--c:#4aa8ff}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,sans-serif}
a{color:var(--c)}header{display:flex;gap:1rem;align-items:center;padding:.6rem 1rem;background:var(--card);border-bottom:1px solid var(--line)}
header .sp{flex:1}header a{text-decoration:none;font-weight:700;color:var(--a)}
.lang button{background:none;border:1px solid var(--line);color:var(--dim);padding:.15rem .5rem;border-radius:6px;cursor:pointer}
.lang button.on{color:var(--fg);border-color:var(--a)}
main{max-width:900px;margin:1.5rem auto;padding:0 1rem}
.top{display:flex;gap:1rem;align-items:center;margin-bottom:1rem}.top img{width:72px;height:72px;border-radius:50%;object-fit:cover;border:2px solid var(--a)}
h1{margin:0;font-size:1.8rem}h2{font-size:1.05rem;color:var(--a);margin:1.6rem 0 .5rem}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:.6rem}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:.7rem}.card b{display:block;font-size:1.4rem;color:var(--b)}.card.d b{font-size:1.05rem;white-space:nowrap;line-height:2rem}.card span{color:var(--dim);font-size:.85rem}
.bars{display:flex;align-items:flex-end;gap:3px;height:110px;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:.6rem}
.bars i{flex:1;background:var(--a);border-radius:2px 2px 0 0;min-height:1px}.bars.m i{background:var(--c)}
.ax{display:flex;justify-content:space-between;color:var(--dim);font-size:.75rem;padding:0 .3rem}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:10px}
td{padding:.4rem .7rem;border-bottom:1px solid var(--line)}td:last-child{text-align:right}
footer{color:var(--dim);font-size:.8rem;margin:2rem 0}
"""

TEXT = {
    "en": {"back": "All channels", "lines": "Lines", "words": "Words", "wpl": "Words / line", "days": "Active days",
           "first": "First seen", "last": "Last seen", "hours": "Activity by hour", "months": "Last 12 months",
           "chans": "Channels", "aka": "Also known as", "priv": "Privacy and personal data",
           "note": "Built from the public channel logs. No hostmask is shown."},
    "fr": {"back": "Tous les canaux", "lines": "Lignes", "words": "Mots", "wpl": "Mots / ligne", "days": "Jours actifs",
           "first": "Première apparition", "last": "Dernière apparition", "hours": "Activité par heure",
           "months": "12 derniers mois", "chans": "Canaux", "aka": "Aussi connu sous", "priv": "Confidentialité et données personnelles",
           "note": "Calculé à partir des journaux publics des canaux. Aucun hôte n'est affiché."},
}


def bars(values, cls=""):
    top = max(values) or 1
    return '<div class="bars %s">%s</div>' % (cls, "".join(
        '<i style="height:%d%%" title="%d"></i>' % (max(1, v * 100 // top) if v else 0, v) for v in values))


def render(key, s, people, chans):
    info = people.info.get(key, {})
    nick = info.get("nick") or s.canon or s.shown
    e = html.escape
    own = sorted(a for a in info.get("own", ()) if a.lower() != nick.lower() and "*" not in a)
    pic = info.get("pic", "")
    pic = pic if pic.startswith(BASE + "/") and ".." not in pic else ""     # nothing loaded from a third party
    link = info.get("link", "")
    link = link if re.match(r"https?://", link) else ""
    today = dt.date.today()
    months, y, m = [], today.year, today.month
    for _ in range(12):
        months.append(s.months.get((y, m), 0))
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    months.reverse()
    chan_rows = "".join('<tr><td><a href="%s/%s">%s</a></td><td>%d</td></tr>' % (BASE, e(chans[c]), e(c), n)
                        for c, n in sorted(s.chans.items(), key=lambda kv: -kv[1]))
    dic = "".join('"%s":{%s},' % (lang, ",".join('"%s":"%s"' % (k, v.replace('"', '\\"')) for k, v in d.items()))
                  for lang, d in TEXT.items())
    t = TEXT["en"]
    return """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>%(nick)s - %(site)s</title><style>%(css)s</style></head><body>
<header><a href="%(base)s/" data-t="back">%(back)s</a><span class="sp"></span>
<span class="lang"><button data-l="en">EN</button> <button data-l="fr">FR</button></span></header>
<main>
<div class="top">%(img)s<div><h1>%(nick)s</h1>%(aka)s%(linkhtml)s</div></div>
<div class="cards">
<div class="card"><b>%(lines)d</b><span data-t="lines">%(t_lines)s</span></div>
<div class="card"><b>%(words)d</b><span data-t="words">%(t_words)s</span></div>
<div class="card"><b>%(wpl).1f</b><span data-t="wpl">%(t_wpl)s</span></div>
<div class="card"><b>%(days)d</b><span data-t="days">%(t_days)s</span></div>
<div class="card d"><b>%(first)s</b><span data-t="first">%(t_first)s</span></div>
<div class="card d"><b>%(last)s</b><span data-t="last">%(t_last)s</span></div>
</div>
<h2 data-t="hours">%(t_hours)s</h2>%(hbars)s<div class="ax"><span>0h</span><span>6h</span><span>12h</span><span>18h</span><span>23h</span></div>
<h2 data-t="months">%(t_months)s</h2>%(mbars)s
<h2 data-t="chans">%(t_chans)s</h2><table>%(rows)s</table>
<footer><span data-t="note">%(t_note)s</span> <a href="%(base)s/privacy" data-t="priv">%(t_priv)s</a></footer>
</main>
<script>
var T={%(dic)s};
function go(l){document.documentElement.lang=l;try{localStorage.setItem("pisg-lang",l)}catch(e){}
document.querySelectorAll("[data-t]").forEach(function(n){var v=T[l][n.dataset.t];if(v){n.textContent=v}});
document.querySelectorAll(".lang button").forEach(function(b){b.className=b.dataset.l==l?"on":""});}
document.querySelectorAll(".lang button").forEach(function(b){b.onclick=function(){go(b.dataset.l)}});
var s=null;try{s=localStorage.getItem("pisg-lang")}catch(e){}
go(s||((navigator.language||"").slice(0,2)=="fr"?"fr":"en"));
</script></body></html>
""" % {
        "nick": e(nick), "css": CSS, "base": BASE, "site": e(SITE), "back": t["back"], "dic": dic.rstrip(","),
        "img": '<img src="%s" alt="">' % e(pic) if pic else "",
        "aka": '<div style="color:var(--dim)"><span data-t="aka">%s</span>: %s</div>' % (t["aka"], e(", ".join(own))) if own else "",
        "linkhtml": '<div><a href="%s" rel="nofollow noopener">%s</a></div>' % (e(link), e(link)) if link else "",
        "lines": s.lines, "words": s.words, "wpl": s.words / s.lines, "days": len(s.days),
        "first": s.first.isoformat(), "last": s.last.isoformat(),
        "hbars": bars(s.hours), "mbars": bars(months, "m"), "rows": chan_rows,
        **{"t_" + k: v for k, v in t.items()},
    }


def main():
    people = People()
    stats, chans = scan(people)
    os.makedirs(OUT_DIR, exist_ok=True)
    keep = set()
    for key, s in stats.items():
        if s.lines < MIN_LINES:
            continue
        name = safename(people.info.get(key, {}).get("nick") or s.canon or key) + ".html"
        keep.add(name)
        tmp = os.path.join(OUT_DIR, name + ".tmp")
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(render(key, s, people, chans))
        os.replace(tmp, os.path.join(OUT_DIR, name))
    for f in os.listdir(OUT_DIR):                       # people who opted out or fell under the threshold
        if f.endswith(".html") and f not in keep:
            os.remove(os.path.join(OUT_DIR, f))
    print("user pages: %d" % len(keep))


if __name__ == "__main__":
    sys.exit(main())
