#!/usr/bin/env python3
"""Write one stats page per person: output/u/<name>.html, served at <BASE>/u/<name>.

Run it after ./pisg (see the crontab):  python3 scripts/pisg-users.py

Each page shows: totals, streaks, busiest day, an activity calendar of the last 12 months, hour and week-hour
heatmaps, day-of-week and month-by-month charts, rank in each channel, who the person talks to most, and a
few badges. Numbers and dates are formatted in the browser (EN/FR switch).

One pass over every channel log that pisg reads (the same Logfile / LogDir blocks as pisg-periods.py),
so all the people of all the channels cost one read of the logs, not one read each.

Who is who comes from the <user nick=".." alias=".."> lines of pisg.cfg and its includes, the same
ones pisg uses, so "Bob", "Bob-" and "Bob_" are one person. aliases.auto.cfg (nicks that share an
authenticated Undernet host) is used for the merge, which is where the hosts are used.

Privacy (the policy page is <BASE>/privacy):
 * no hostmask and no message text is ever written to a page, only counts;
 * the nicks a page lists as "also known as" are only the ones the person gave themself
   (pisg.cfg, users.cfg, profiles.cfg). Nicks merged from hosts are counted but never named;
 * <user ignore="Y"> (optout.cfg) and bots (sex="b") get no page, and an old page of theirs is deleted;
 * a person needs MIN_LINES lines before getting a page; there is no list of the pages.
"""
import datetime as dt
import html
import json
import importlib.util
import os
import re
import sys

PISG_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(PISG_DIR, "output", "u")
MIN_LINES = 20
BASE = os.environ.get("PISG_BASE_URL", "").rstrip("/")      # where the statistics are served, e.g. /undernet
SITE = os.environ.get("PISG_SITE_NAME", "pisg")             # name shown in the page title
LEGAL = os.environ.get("PISG_LEGAL_URL", BASE).rstrip("/")    # where privacy, terms and cookies are (the site root, say "")
SITE_HOME = os.environ.get("PISG_SITE_HOME", "")                # the main site, first crumb of the bar ("/")
NAV_LINKS = os.environ.get("PISG_NAV_LINKS", "")              # "Commands|/commands|Commandes Docs|https://pisg.github.io": links at the end of the bar
NETWORK_NAME = os.environ.get("PISG_NETWORK_NAME", "")             # label of the link to the page of all the channels ("Undernet")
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
        self.offset = 0                                 # <set TimeOffset="-5">: pisg shows the hours of the logs moved by this much
        for path, text in files:
            m_off = re.search(r"<set\s+TimeOffset\s*=\s*[\"'](-?\d+)[\"']", text, re.I)
            if m_off:
                self.offset = int(m_off.group(1))
            own = os.path.basename(path) != AUTO_CFG
            for m in USER.finditer(text):
                a = {k.lower(): v for k, _, v in ATTR.findall(m.group(1))}
                nick = a.get("nick")
                if not nick:
                    continue
                key = nick.lower()
                info = self.info.setdefault(key, {"nick": nick, "pic": "", "link": "", "bio": "", "own": set()})
                info["pic"] = info["pic"] or a.get("pic", "")
                info["link"] = info["link"] or a.get("link", "")
                info["bio"] = info["bio"] or a.get("bio", "")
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


QUESTION = b"?"
LINK = re.compile(rb"https?://|www\.", re.I)
SMILEY = re.compile(rb"(?:^|\s)[:;=8xX][-o^']?[)(DPpOo/\\|*$@sS](?=\s|$)")
LOWER = re.compile(rb"[a-z]")
LETTERS = re.compile(rb"[A-Za-z]")
ADDRESSED = re.compile(rb"^([^\s:,<>]{1,30})[:,] ")


class Stats:
    """Everything counted for one person, over all the channels. Counts only: no text is kept."""
    __slots__ = ("lines", "words", "chars", "hours", "wh", "chans", "months", "days", "first", "last", "shown", "canon",
                 "questions", "shouts", "links", "actions", "smileys", "longest", "partners")

    def __init__(self):
        self.lines = self.words = self.chars = 0
        self.questions = self.shouts = self.links = self.actions = self.smileys = self.longest = 0
        self.hours = [0] * 24
        self.wh = [0] * 168                              # weekday (Monday = 0) * 24 + hour
        self.chans, self.months, self.days, self.partners = {}, {}, {}, {}
        self.first = self.last = None
        self.shown = self.canon = ""


def add(stats, tracker, day, hour, nick, text, chan, action):
    nick = nick.decode("utf-8", "replace")
    key = tracker.key(nick)
    tracker.seen.add(nick.lower())
    if key in tracker.skip:
        return
    s = stats.get(key)
    if s is None:
        s = stats[key] = Stats()
        s.shown = nick
    if not s.canon and nick.lower() == key:
        s.canon = nick
    text = text.rstrip(b"\r\n")
    s.lines += 1
    s.words += len(text.split())
    n = len(text) if text.isascii() else len(text.decode("utf-8", "replace"))
    s.chars += n
    if n > s.longest:
        s.longest = n
    hour = (hour + tracker.people.offset) % 24                  # the same shift pisg applies to the hours
    s.hours[hour] += 1
    s.wh[day.weekday() * 24 + hour] += 1
    s.chans[chan] = s.chans.get(chan, 0) + 1
    ym = (day.year, day.month)
    s.months[ym] = s.months.get(ym, 0) + 1
    s.days[day] = s.days.get(day, 0) + 1
    if s.first is None or day < s.first:
        s.first = day
    if s.last is None or day > s.last:
        s.last = day
    if action:
        s.actions += 1
        return
    if QUESTION in text:
        s.questions += 1
    if len(LETTERS.findall(text)) >= 8 and not LOWER.search(text):
        s.shouts += 1
    s.links += len(LINK.findall(text))
    s.smileys += len(SMILEY.findall(text))
    m = ADDRESSED.match(text)                            # "Bob: hi": a line to someone who has spoken here
    if m:
        who = m.group(1).decode("utf-8", "replace")
        if who.lower() in tracker.seen:
            other = tracker.key(who)
            if other != key and other not in tracker.skip:
                s.partners[other] = s.partners.get(other, 0) + 1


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
        self.seen = set()                                   # nicks that have spoken in this channel so far (lowercase)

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
        add(stats, tracker, day, int(line[1:3]), m.group(2) or m.group(3) or m.group(4), m.group(5), chan,
            m.group(2) is None)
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


def rankings(stats):
    """{channel: {key: (rank, people in the channel)}} by number of lines."""
    per = {}
    for key, s in stats.items():
        for chan, n in s.chans.items():
            per.setdefault(chan, []).append((n, key))
    out = {}
    for chan, rows in per.items():
        rows.sort(key=lambda r: (-r[0], r[1]))
        out[chan] = {key: (i + 1, len(rows)) for i, (_, key) in enumerate(rows)}
    return out


def streaks(days, today):
    """(longest run of consecutive active days, the run that is still going)."""
    best = run = cur = 0
    prev = None
    for d in sorted(days):
        run = run + 1 if prev is not None and (d - prev).days == 1 else 1
        best = max(best, run)
        prev = d
    if prev is not None and (today - prev).days <= 1:
        cur = run
    return best, cur


# ---- page ---------------------------------------------------------------------------------------

CSS = """
:root{--a:#ff8a1f;--b:#37e08a;--c:#4aa8ff;--p:#b48cff;--c0:#1a2032;--c1:#1c5a43;--c2:#238a5f;--c3:#2fbd7e;--c4:#52f2a4}
html[data-theme="light"]{--a:#d9640a;--b:#139a5b;--c:#1f6fd1;--p:#7a4fd0;--c0:#e6e9f0;--c1:#c3e9d6;--c2:#7fd5a8;--c3:#34b57a;--c4:#127a4c}
html[data-theme="dark"]{--a:#ff8a1f;--b:#37e08a;--c:#4aa8ff;--p:#b48cff;--c0:#1a2032;--c1:#1c5a43;--c2:#238a5f;--c3:#2fbd7e;--c4:#52f2a4}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif}
a{color:var(--c)}
header{position:sticky;top:0;z-index:5;display:flex;gap:1rem;align-items:center;padding:.6rem 1rem;background:color-mix(in srgb,var(--surface) 92%,transparent);backdrop-filter:blur(6px);border-bottom:1px solid var(--line)}
header .sp{flex:1}header a{text-decoration:none;font-weight:700;color:var(--a)}
.sepc{color:var(--muted);opacity:.7}.hl{color:var(--muted)!important;font-weight:600!important;font-size:.9rem}.hl:hover{color:var(--fg)!important}html[lang="fr"] .en{display:none}html:not([lang="fr"]) .fr{display:none}
.lang button{background:none;border:1px solid var(--line);color:var(--muted);padding:.15rem .55rem;border-radius:6px;cursor:pointer;font:inherit}
.lang button.on{color:var(--fg);border-color:var(--a)}
main{max-width:940px;margin:1.5rem auto 3rem;padding:0 1rem}
.top{display:flex;gap:1.1rem;align-items:center;margin-bottom:1.2rem}
.top img{width:84px;height:84px;border-radius:50%;object-fit:cover;border:2px solid var(--a);flex:none}
h1{margin:0;font-size:2rem;line-height:1.15;word-break:break-all}
.meta{color:var(--muted);margin-top:.15rem}
.bio{margin-top:.35rem;color:var(--fg);font-style:italic;max-width:60ch;overflow-wrap:anywhere}
.bd-row{margin-top:.55rem}
h2{font-size:1.02rem;color:var(--a);margin:2rem 0 .15rem;letter-spacing:.02em}
.sub{color:var(--muted);font-size:.83rem;margin:0 0 .6rem}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:.6rem}
.card{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:.65rem .8rem;min-width:0}
.card b{display:block;font-size:1.35rem;line-height:1.7rem;color:var(--b);white-space:nowrap}
.card b small{font-size:.75rem;color:var(--muted);font-weight:400}
.card.d b{font-size:1.05rem}
.card span.k{color:var(--muted);font-size:.82rem}
.panel{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:.8rem}
.scroll{overflow-x:auto}.scroll>div{min-width:620px}
.bars{display:flex;align-items:flex-end;gap:3px;height:110px}
.bars i{flex:1;background:var(--a);border-radius:2px 2px 0 0;min-height:1px}.bars.m i{background:var(--c)}
.bars i:hover{filter:brightness(1.25)}
.ax{display:flex;justify-content:space-between;color:var(--muted);font-size:.74rem;margin-top:.3rem}
.cal{display:grid;grid-template-rows:repeat(7,1fr);grid-auto-flow:column;grid-auto-columns:1fr;gap:3px}
.cal i,.wh i{display:block;aspect-ratio:1;border-radius:2px}
.calm{display:grid;grid-template-columns:repeat(53,1fr);gap:3px;height:1.1rem;font-size:.7rem;color:var(--muted);margin-bottom:.15rem}
.calm span{white-space:nowrap}
.l0{background:var(--c0)}.l1{background:var(--c1)}.l2{background:var(--c2)}.l3{background:var(--c3)}.l4{background:var(--c4)}
.x{visibility:hidden}
.legend{display:flex;align-items:center;gap:.25rem;justify-content:flex-end;color:var(--muted);font-size:.72rem;margin-top:.4rem}
.legend i{width:12px;height:12px;border-radius:2px;display:block}
.wh{display:grid;grid-template-columns:2.4rem repeat(24,1fr);gap:3px;align-items:center}
.wh em{font-style:normal;color:var(--muted);font-size:.72rem}
.whx{display:grid;grid-template-columns:2.4rem repeat(24,1fr);gap:3px;color:var(--muted);font-size:.68rem;margin-top:.3rem;text-align:center}
.wd{display:grid;grid-template-columns:repeat(7,1fr);gap:.5rem;align-items:end;height:130px}
.wd div{display:flex;flex-direction:column;justify-content:flex-end;height:100%;text-align:center;color:var(--muted);font-size:.75rem}
.wd i{display:block;background:var(--p);border-radius:3px 3px 0 0;min-height:1px;margin-bottom:.25rem}
.split{display:flex;height:16px;border-radius:99px;overflow:hidden;margin:.2rem 0 .5rem}
.split i{display:block}.s0{background:#7c6cf0}.s1{background:#e5a50a}.s2{background:#2fbd7e}.s3{background:#e8602c}
.key{display:flex;flex-wrap:wrap;gap:.3rem 1.1rem;font-size:.82rem;color:var(--muted)}
.key b{color:var(--fg);font-weight:600}.key u{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:.35rem;text-decoration:none}
table{width:100%;border-collapse:collapse}
th{font-weight:600;color:var(--muted);font-size:.76rem;text-align:left;text-transform:uppercase;letter-spacing:.04em;padding:.35rem .7rem}
td{padding:.45rem .7rem;border-top:1px solid var(--line)}
td.n{text-align:right;white-space:nowrap}th.n{text-align:right}
.bar{display:block;height:8px;border-radius:99px;background:var(--hover);min-width:90px}.bar i{display:block;height:100%;border-radius:99px;background:var(--a)}
.bar.p i{background:var(--p)}
footer{color:var(--muted);font-size:.8rem;margin:2.2rem 0 0;border-top:1px solid var(--line);padding-top:.8rem}
@media (max-width:560px){h1{font-size:1.5rem}.top img{width:64px;height:64px}.card b{font-size:1.15rem}}
"""

TEXT = {
    "en": {
        "back": "All channels", "aka": "Also known as", "priv": "Privacy and personal data", "updated": "Updated",
        "note": "Built from the public channel logs. No hostmask and no message is shown. Hours follow the time zone of the logs.",
        "lines": "Lines", "words": "Words", "wpl": "Words per line", "days": "Active days", "streak": "Longest streak",
        "cur": "Current streak", "busiest": "Busiest day", "peak": "Peak hour", "longest": "Longest line",
        "questions": "Lines with a question", "links": "Links shared", "shouts": "Shouting lines", "actions": "Actions (/me)",
        "smileys": "Smileys", "first": "First seen", "last": "Last seen",
        "u_days": "days", "u_lines": "lines", "u_chars": "characters",
        "cal": "Last 12 months, day by day", "cal_s": "Each square is a day; the greener, the more lines.",
        "hours": "Activity by hour", "hours_s": "When this person writes, over the whole history.",
        "weekhour": "Week and hour", "weekhour_s": "The busiest moments of a typical week.",
        "weekdays": "Activity by day of the week", "history": "Month by month", "history_s": "Lines per month since the first one.",
        "chans": "Channels", "chan": "Channel", "share": "Share", "rank": "Rank",
        "partners": "Talks most with", "partners_s": "Lines that start with their nick, like “Nick: hello”.",
        "less": "Less", "more": "More",
        "night": "Night 0–5h", "morning": "Morning 6–11h", "afternoon": "Afternoon 12–17h", "evening": "Evening 18–23h",
        "d0": "Mon", "d1": "Tue", "d2": "Wed", "d3": "Thu", "d4": "Fri", "d5": "Sat", "d6": "Sun",
    },
    "fr": {
        "back": "Tous les canaux", "aka": "Aussi connu sous", "priv": "Confidentialité et données personnelles", "updated": "Mis à jour",
        "note": "Calculé à partir des journaux publics des canaux. Aucun hôte et aucun message n'est affiché. Les heures suivent le fuseau horaire des journaux.",
        "lines": "Lignes", "words": "Mots", "wpl": "Mots par ligne", "days": "Jours actifs", "streak": "Plus longue série",
        "cur": "Série en cours", "busiest": "Journée la plus active", "peak": "Heure de pointe", "longest": "Plus longue ligne",
        "questions": "Lignes avec une question", "links": "Liens partagés", "shouts": "Lignes en majuscules", "actions": "Actions (/me)",
        "smileys": "Binettes", "first": "Première apparition", "last": "Dernière apparition",
        "u_days": "jours", "u_lines": "lignes", "u_chars": "caractères",
        "cal": "12 derniers mois, jour par jour", "cal_s": "Chaque carré est un jour; plus c'est vert, plus il y a de lignes.",
        "hours": "Activité par heure", "hours_s": "Quand cette personne écrit, sur tout l'historique.",
        "weekhour": "Semaine et heure", "weekhour_s": "Les moments les plus actifs d'une semaine typique.",
        "weekdays": "Activité par jour de la semaine", "history": "Mois par mois", "history_s": "Lignes par mois depuis le premier.",
        "chans": "Canaux", "chan": "Canal", "share": "Part", "rank": "Rang",
        "partners": "Parle surtout avec", "partners_s": "Lignes qui commencent par leur pseudo, comme « Pseudo: allo ».",
        "less": "Moins", "more": "Plus",
        "night": "Nuit 0–5 h", "morning": "Matin 6–11 h", "afternoon": "Après-midi 12–17 h", "evening": "Soir 18–23 h",
        "d0": "Lun", "d1": "Mar", "d2": "Mer", "d3": "Jeu", "d4": "Ven", "d5": "Sam", "d6": "Dim",
    },
}

JS = """
var T=__T__;
function fmt(l){
 function dt(s){var p=s.split("-");return new Date(+p[0],+p[1]-1,+(p[2]||1))}
 document.querySelectorAll("[data-n]").forEach(function(n){var v=parseFloat(n.dataset.n),f=n.dataset.f,o={};
  if(f=="1"){o={minimumFractionDigits:1,maximumFractionDigits:1}}else if(f=="pct"){o={maximumFractionDigits:1}}
  var t=v.toLocaleString(l,o);if(f=="pct"){t+=(l=="fr"?"\\u202f%":" %")}n.textContent=t});
 document.querySelectorAll("[data-d]").forEach(function(n){n.textContent=dt(n.dataset.d).toLocaleDateString(l,{year:"numeric",month:"short",day:"numeric"})});
 document.querySelectorAll("[data-m]").forEach(function(n){var o={month:"short"};if(n.dataset.y){o.year="numeric"}n.textContent=dt(n.dataset.m).toLocaleDateString(l,o)});
}
function go(l){document.documentElement.lang=l;try{localStorage.setItem("pisg-lang",l)}catch(e){}
 document.querySelectorAll("[data-t]").forEach(function(n){var v=T[l][n.dataset.t];if(v){n.textContent=v}});
 document.querySelectorAll(".lang button").forEach(function(b){b.className=b.dataset.l==l?"on":""});fmt(l)}
document.querySelectorAll(".lang button").forEach(function(b){b.onclick=function(){go(b.dataset.l)}});
var s=null;try{s=localStorage.getItem("pisg-lang")}catch(e){}
go(s||((navigator.language||"").slice(0,2)=="fr"?"fr":"en"));
"""


def layout_file(name):
    try:
        with open(os.path.join(PISG_DIR, "layout", name), encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return ""


KIT_CSS = layout_file("sitekit.css")                 # light / dark, skip link, notice, badges, profile card
KIT_JS = layout_file("sitekit.js")
THEME_INIT = ("<script>(function(){var t=null;try{t=localStorage.getItem('pisg-theme')}catch(e){}"
              "document.documentElement.setAttribute('data-theme',t==='light'?'light':'dark')})()</script>")


def header_bits():
    """The crumb before the network link and the links after it, from the environment."""
    crumb = ""
    if re.match(r"^(/[\w.\-/]*|https?://[^\s\"'<>]+)$", SITE_HOME):
        crumb = '<a class="mainsite" href="%s">%s</a><span class="sepc" aria-hidden="true">&rsaquo;</span>' % (html.escape(SITE_HOME), html.escape(SITE))
    links = []
    for item in NAV_LINKS.split():
        parts = item.split("|")
        if len(parts) >= 2 and re.match(r"^(/[\w.\-/#]*|https?://[^\s\"'<>]+)$", parts[1]) and parts[0]:
            ext = ' target="_blank" rel="noopener"' if parts[1].startswith("http") else ""
            links.append('<a class="hl" href="%s"%s><span class="en">%s</span><span class="fr">%s</span></a>' % (
                html.escape(parts[1]), ext, html.escape(parts[0].replace("_", " ")), html.escape((parts[2] if len(parts) > 2 else parts[0]).replace("_", " "))))
    return crumb, "".join(links)


HOME_CRUMB, HOME_LINKS = header_bits()


def level(v, top):
    return 0 if v <= 0 or top <= 0 else min(4, 1 + int(3 * v / top))


def num(v, f=""):
    return '<span data-n="%s"%s>%s</span>' % (v, ' data-f="%s"' % f if f else "", v if not f else
                                              ("%.1f" % v if f == "1" else "%.1f" % v))


def date(d):
    return '<span data-d="%s">%s</span>' % (d.isoformat(), d.isoformat())


def card(label, value, cls=""):
    return '<div class="card%s"><b>%s</b><span class="k" data-t="%s">%s</span></div>' % (
        " " + cls if cls else "", value, label, TEXT["en"][label])


def unit(key, value):
    return '%s <small data-t="%s">%s</small>' % (value, key, TEXT["en"][key])


def bars(values, titles, cls=""):
    top = max(values) or 1
    return '<div class="bars %s">%s</div>' % (cls, "".join(
        '<i style="height:%d%%" title="%s"></i>' % (max(1, v * 100 // top) if v else 0, html.escape(t))
        for v, t in zip(values, titles)))


def calendar(days, today):
    start = today - dt.timedelta(days=today.weekday()) - dt.timedelta(weeks=52)    # a Monday, 53 columns
    top = max((n for d, n in days.items() if d >= start), default=0)
    labels, cells, prev = [], [], None
    for col in range(53):
        monday = start + dt.timedelta(weeks=col)
        month = (monday.year, monday.month)
        if month != prev and not (col == 0 and monday.day > 21):
            labels.append('<span data-m="%04d-%02d" style="grid-column:%d / span 3">%s</span>' % (
                monday.year, monday.month, col + 1, monday.strftime("%b")))
        prev = month
        for row in range(7):
            d = monday + dt.timedelta(days=row)
            if d > today:
                cells.append('<i class="x"></i>')
            else:
                n = days.get(d, 0)
                cells.append('<i class="l%d" title="%s: %d"></i>' % (level(n, top), d.isoformat(), n))
    return '<div class="calm">%s</div><div class="cal">%s</div>' % ("".join(labels), "".join(cells))


def legend():
    return '<div class="legend"><span data-t="less">Less</span>%s<span data-t="more">More</span></div>' % "".join(
        '<i class="l%d"></i>' % i for i in range(5))


def weekhour(wh):
    top = max(wh) or 1
    rows = []
    for d in range(7):
        rows.append('<em data-t="d%d">%s</em>' % (d, TEXT["en"]["d%d" % d]))
        for h in range(24):
            n = wh[d * 24 + h]
            rows.append('<i class="l%d" title="%s %dh: %d"></i>' % (level(n, top), TEXT["en"]["d%d" % d], h, n))
    ticks = "".join("<span>%s</span>" % (h if h % 3 == 0 else "") for h in range(24))
    return '<div class="wh">%s</div><div class="whx"><span></span>%s</div>' % ("".join(rows), ticks)


def weekdays(wh):
    sums = [sum(wh[d * 24:(d + 1) * 24]) for d in range(7)]
    top = max(sums) or 1
    return '<div class="wd">%s</div>' % "".join(
        '<div><i style="height:%d%%" title="%d"></i><span data-t="d%d">%s</span></div>' % (
            max(1, sums[d] * 85 // top) if sums[d] else 0, sums[d], d, TEXT["en"]["d%d" % d]) for d in range(7))


def windows(hours):
    parts = [sum(hours[0:6]), sum(hours[6:12]), sum(hours[12:18]), sum(hours[18:24])]
    total = sum(parts) or 1
    names = ("night", "morning", "afternoon", "evening")
    bar = "".join('<i class="s%d" style="width:%.1f%%" title="%d"></i>' % (i, parts[i] * 100 / total, parts[i])
                  for i in range(4))
    key = "".join('<span><u class="s%d"></u><span data-t="%s">%s</span> <b>%s</b></span>' % (
        i, names[i], TEXT["en"][names[i]], num(round(parts[i] * 100 / total, 1), "pct")) for i in range(4))
    return '<div class="split">%s</div><div class="key">%s</div>' % (bar, key), parts, total


def badge_ids(key, s, today, ranks):
    """Badges of a person, best first. Pure counts: nothing is read from what people said."""
    out = []
    if any(r[0] == 1 and r[1] >= 10 for r in (ranks[c][key] for c in s.chans)):
        out.append("b_crown")                           # first of a channel with at least 10 people
    if streaks(s.days, today)[1] >= 7:
        out.append("b_fire")
    if len(s.days) >= 100:
        out.append("b_veteran")
    parts = [sum(s.hours[0:6]), sum(s.hours[6:12]), sum(s.hours[12:18]), sum(s.hours[18:24])]
    best = max(range(4), key=lambda i: parts[i])
    if parts[best] / (sum(parts) or 1) >= 0.4:
        out.append("b_" + ("night", "morning", "afternoon", "evening")[best])
    if s.questions * 100 / s.lines >= 12:
        out.append("b_curious")
    if s.links / s.lines >= 0.03:
        out.append("b_sharer")
    if s.shouts / s.lines >= 0.03:
        out.append("b_loud")
    if s.words / s.lines >= 10:
        out.append("b_wordy")
    if (today - s.first).days <= 30:
        out.append("b_newcomer")
    return out


def render(key, s, ctx):
    e = html.escape
    people, names, disp, ranks, chans, today = ctx["people"], ctx["names"], ctx["disp"], ctx["ranks"], ctx["chans"], ctx["today"]
    info = people.info.get(key, {})
    nick = disp[key]
    own = sorted(a for a in info.get("own", ()) if a.lower() != nick.lower() and "*" not in a)
    pic = info.get("pic", "")
    pic = pic if pic.startswith(BASE + "/") and ".." not in pic else ""      # nothing loaded from a third party
    link = info.get("link", "")
    link = link if re.match(r"https?://", link) else ""
    bio = info.get("bio", "")[:160]

    longest, current = streaks(s.days, today)
    busiest_day, busiest_n = max(s.days.items(), key=lambda kv: (kv[1], kv[0]))
    peak = max(range(24), key=lambda h: s.hours[h])
    split_html, parts, total = windows(s.hours)
    bdg = ctx["badges"][key][:6]

    cards = "".join((
        card("lines", num(s.lines)), card("words", num(s.words)),
        card("wpl", num(s.words / s.lines, "1")), card("days", num(len(s.days))),
        card("streak", unit("u_days", num(longest))), card("cur", unit("u_days", num(current))),
        card("busiest", date(busiest_day) + " <small>(%s)</small>" % unit("u_lines", num(busiest_n)), "d"),
        card("peak", "%dh–%dh" % (peak, (peak + 1) % 24)),
        card("longest", unit("u_chars", num(s.longest))), card("questions", num(s.questions * 100 / s.lines, "pct")),
        card("links", num(s.links)), card("shouts", num(s.shouts * 100 / s.lines, "pct")),
        card("actions", num(s.actions)), card("smileys", num(s.smileys)),
        card("first", date(s.first), "d"), card("last", date(s.last), "d"),
    ))

    ym = sorted(s.months)
    series, y, m = [], ym[0][0], ym[0][1]
    while (y, m) <= ym[-1]:
        series.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    series = series[-60:]
    hist = bars([s.months.get(p, 0) for p in series], ["%04d-%02d: %d" % (p[0], p[1], s.months.get(p, 0)) for p in series], "m")
    hist_ax = '<div class="ax"><span data-m="%04d-%02d" data-y="1">%s</span><span data-m="%04d-%02d" data-y="1">%s</span></div>' % (
        series[0][0], series[0][1], "%04d-%02d" % series[0], series[-1][0], series[-1][1], "%04d-%02d" % series[-1])

    rows = []
    for c, n in sorted(s.chans.items(), key=lambda kv: -kv[1]):
        r, of = ranks[c][key]
        rows.append('<tr><td><a href="%s/%s">%s</a></td><td class="n">%s</td><td><span class="bar"><i style="width:%d%%"></i></span></td>'
                    '<td class="n">%s · #%s / %s</td></tr>' % (
                        BASE, e(chans[c]), e(c), num(n), max(1, n * 100 // s.lines), num(round(n * 100 / s.lines, 1), "pct"),
                        num(r), num(of)))
    chan_html = ('<table><tr><th data-t="chan">Channel</th><th class="n" data-t="lines">Lines</th><th data-t="share">Share</th>'
                 '<th class="n" data-t="rank">Rank</th></tr>%s</table>') % "".join(rows)

    partners = sorted(s.partners.items(), key=lambda kv: -kv[1])[:8]
    partner_html = ""
    if partners:
        top = partners[0][1]
        prow = []
        for k, n in partners:
            label = e(disp.get(k, k))
            if k in names:
                label = '<a class="pu" href="%s/u/%s">%s</a>' % (BASE, names[k], label)
            prow.append('<tr><td>%s</td><td><span class="bar p"><i style="width:%d%%"></i></span></td><td class="n">%s</td></tr>' % (
                label, max(1, n * 100 // top), num(n)))
        partner_html = ('<h2 data-t="partners">Talks most with</h2><p class="sub" data-t="partners_s">%s</p>'
                        '<div class="panel"><table>%s</table></div>') % (TEXT["en"]["partners_s"], "".join(prow))

    badge_html = '<div class="bd-row" data-badges="%s"></div>' % " ".join(bdg)
    js = JS.replace("__T__", json.dumps(TEXT).replace("</", "<\\/"))
    updated = ctx["now"].strftime("%Y-%m-%d %H:%M")
    h = lambda k: '<h2 data-t="%s">%s</h2><p class="sub" data-t="%s_s">%s</p>' % (k, TEXT["en"][k], k, TEXT["en"][k + "_s"])
    return (
        '<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">\n'
        '<meta name="robots" content="noindex"><title>%s - %s</title>%s<style>%s</style></head><body>\n'
        '<header>%s<a href="%s/"%s>%s</a><span class="sp"></span>%s'
        '<span class="lang"><button data-l="en">EN</button> <button data-l="fr">FR</button></span></header>\n<main>\n'
        '<div class="top">%s<div><h1>%s</h1>%s%s%s%s</div></div>\n'
        '<div class="cards">%s</div>\n'
        '%s<div class="panel scroll"><div>%s%s</div></div>\n'
        '%s<div class="panel">%s%s%s</div>\n'
        '%s<div class="panel scroll"><div>%s%s</div></div>\n'
        '<h2 data-t="weekdays">%s</h2><div class="panel">%s</div>\n'
        '%s<div class="panel">%s%s</div>\n'
        '<h2 data-t="chans">%s</h2><div class="panel">%s</div>\n'
        '%s\n'
        '<footer><span data-t="note">%s</span> <a href="%s/privacy" data-t="priv">%s</a> · <span data-t="updated">%s</span> %s</footer>\n'
        '</main>\n<script>window.PISG_KIT={root:"../",legal:"%s/"};%s</script><script>%s</script></body></html>\n'
    ) % (
        e(nick), e(SITE), THEME_INIT, KIT_CSS + CSS, HOME_CRUMB, BASE, "" if NETWORK_NAME else ' data-t="back"', e(NETWORK_NAME) or TEXT["en"]["back"], HOME_LINKS,
        '<img src="%s" alt="">' % e(pic) if pic else "", e(nick), badge_html,
        '<div class="meta"><span data-t="aka">%s</span>: %s</div>' % (TEXT["en"]["aka"], e(", ".join(own))) if own else "",
        '<div class="bio">%s</div>' % e(bio) if bio else "",
        '<div class="meta"><a href="%s" rel="nofollow noopener">%s</a></div>' % (e(link), e(link)) if link else "",
        cards,
        h("cal"), calendar(s.days, today), legend(),
        h("hours"), bars(s.hours, ["%dh: %d" % (i, s.hours[i]) for i in range(24)]),
        '<div class="ax"><span>0h</span><span>6h</span><span>12h</span><span>18h</span><span>23h</span></div>', split_html,
        h("weekhour"), weekhour(s.wh), legend(),
        TEXT["en"]["weekdays"], weekdays(s.wh),
        h("history"), hist, hist_ax,
        TEXT["en"]["chans"], chan_html,
        partner_html,
        TEXT["en"]["note"], LEGAL, TEXT["en"]["priv"], TEXT["en"]["updated"], updated,
        LEGAL, KIT_JS, js,
    )


def write_atomic(path, text):
    with open(path + ".tmp", "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(path + ".tmp", path)


def profile_card(key, s, ctx):
    """What the profile card needs, as a small json: counts only."""
    info = ctx["people"].info.get(key, {})
    pic = info.get("pic", "")
    top = sorted(s.chans.items(), key=lambda kv: -kv[1])[:3]
    return {
        "n": ctx["disp"][key],
        "pic": pic if pic.startswith(BASE + "/") and ".." not in pic else "",    # nothing loaded from a third party
        "lines": s.lines, "days": len(s.days), "first": s.first.isoformat(), "last": s.last.isoformat(),
        "pk": max(range(24), key=lambda h: s.hours[h]),
        "b": ctx["badges"][key][:6],
        "bio": info.get("bio", "")[:160],
        "ch": [[c, n, ctx["ranks"][c][key][0], ctx["ranks"][c][key][1]] for c, n in top],
    }


def publish_network(out_dir):
    """Copy the bot's list of popular channels (pisg-netlist.tcl) next to the pages, after checking it."""
    src = os.environ.get("PISG_NETLIST", "")
    if not src or not os.path.isfile(src):
        return
    try:
        with open(src, encoding="utf-8") as fh:
            data = json.load(fh)
        rows = [{"n": str(r["n"])[:50], "u": int(r["u"]), "t": str(r.get("t", ""))[:200]}
                for r in data["channels"] if re.match(r"^[#&][^\s,\x07]{1,49}$", str(r["n"]))]
        out = {"network": str(data.get("network", ""))[:40], "updated": int(data["updated"]), "channels": rows}
    except (OSError, ValueError, KeyError, TypeError):
        return                                          # a half-written or foreign file: keep the page we have
    write_atomic(os.path.join(out_dir, "network.json"), json.dumps(out, separators=(",", ":")))


def overview(stats, keep_keys, names, disp, badges, today):
    """The whole network in a few numbers, for the front page. People who opted out or are bots are not in `stats`."""
    hours, weekdays, daily = [0] * 24, [0] * 7, {}
    lines = words = links = questions = 0
    for s in stats.values():
        lines += s.lines; words += s.words; links += s.links; questions += s.questions
        for h in range(24):
            hours[h] += s.hours[h]
        for d in range(7):
            weekdays[d] += sum(s.wh[d * 24:(d + 1) * 24])
        for day, n in s.days.items():
            if 0 <= (today - day).days < 30:
                daily[day] = daily.get(day, 0) + n
    top = sorted(keep_keys, key=lambda k: -stats[k].lines)[:10]
    return {
        "updated": dt.datetime.now().isoformat(timespec="seconds"),
        "people": len(stats), "pages": len(keep_keys), "lines": lines, "words": words, "links": links, "questions": questions,
        "hours": hours, "weekdays": weekdays,
        "daily": [daily.get(today - dt.timedelta(days=29 - i), 0) for i in range(30)],
        "top": [{"n": disp[k], "p": names[k], "lines": stats[k].lines, "ch": len(stats[k].chans), "b": badges[k][:3]} for k in top],
    }


def main():
    people = People()
    stats, chans = scan(people)
    ranks = rankings(stats)
    today = dt.date.today()
    keep_keys = [k for k, s in stats.items() if s.lines >= MIN_LINES]
    disp = {k: people.info.get(k, {}).get("nick") or stats[k].canon or k for k in stats}
    names = {k: safename(disp[k]) for k in keep_keys}
    badges = {k: badge_ids(k, stats[k], today, ranks) for k in keep_keys}
    ctx = {"badges": badges, "people": people, "names": names, "disp": disp, "ranks": ranks, "chans": chans, "today": today,
           "now": dt.datetime.now()}
    os.makedirs(OUT_DIR, exist_ok=True)
    keep = set()
    for key in keep_keys:
        name = names[key] + ".html"
        keep.add(name)
        keep.add(names[key] + ".json")
        write_atomic(os.path.join(OUT_DIR, names[key] + ".json"), json.dumps(profile_card(key, stats[key], ctx), separators=(",", ":")))
        write_atomic(os.path.join(OUT_DIR, name), render(key, stats[key], ctx))
    for f in os.listdir(OUT_DIR):                       # people who opted out or fell under the threshold
        if f.endswith((".html", ".json")) and f not in keep:
            os.remove(os.path.join(OUT_DIR, f))
    write_atomic(os.path.join(os.path.dirname(OUT_DIR), "overview.json"),
                 json.dumps(overview(stats, keep_keys, names, disp, badges, today), separators=(",", ":")))
    publish_network(os.path.dirname(OUT_DIR))
    print("user pages: %d" % len([f for f in keep if f.endswith(".html")]))


if __name__ == "__main__":
    sys.exit(main())
