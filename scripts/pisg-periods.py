#!/usr/bin/env python3
"""Cut every eggdrop-format channel log into period slices for pisg.

Run it just before ./pisg (see the crontab):

    python3 scripts/pisg-periods.py && ./pisg

Two kinds of pages come out of it, next to the page of the whole log:

 * rolling pages, rewritten on every run: <page>-day / -week / -month / -year are the last 24 hours,
   7, 30 and 365 days;
 * archive pages, written once, when a calendar period is over and never touched again:
   <page>-2026-10 (a month), <page>-2026-W47 (an ISO week, Monday to Sunday), <page>-2026 (a year).
   Months and years are made for the whole history, weeks for the last ARCH_WEEKS.
   Use --rebuild-archive to write them all again (after a change of the layout or the translations).

For each slice it writes slices/<page>.<key>.log and a <channel> block in periods.auto.cfg
(Period="<key>"), and it writes output/periods.json (rolling pages that exist) and
output/archive.json (archive pages that exist or are about to) for the buttons of the site bar.
A period with no lines in it gets no page, and an old rolling page of it is removed.

Log lines start with [HH:MM:SS]; the day is known from the "[00:00:00] --- Sun Nov 29 2026" line eggdrop
writes at midnight. Lines before the first such line belong to the day before it.
"""
import datetime as dt
import glob
import json
import os
import re
import shutil
import sys

PISG_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN_CFG = os.path.join(PISG_DIR, "pisg.cfg")
OUT_CFG = os.path.join(PISG_DIR, "periods.auto.cfg")
SLICE_DIR = os.path.join(PISG_DIR, "slices")
LANG_DIRS = ("", "fr")                                  # where pages of each language are written
ROLLING = (("day", 1), ("week", 7), ("month", 30), ("year", 365))
ARCH_WEEKS = 12

DAY_MARK = re.compile(rb"^\[\d\d:\d\d(?::\d\d)?\] --- \w{3} (\w{3}) +(\d+) (\d{4})")
DAY_FILE = re.compile(r"^(\d{4})-(\d\d)-(\d\d)\.log$")
STAMP = re.compile(rb"^\[(\d\d):(\d\d)")
MONTHS = {m: i + 1 for i, m in enumerate(
    (b"Jan", b"Feb", b"Mar", b"Apr", b"May", b"Jun", b"Jul", b"Aug", b"Sep", b"Oct", b"Nov", b"Dec"))}
INCLUDE = re.compile(r'<include\s*=\s*(["\'])(.+?)\1\s*>')
BLOCK = re.compile(r'<channel\s*=\s*(["\'])(.+?)\1[^>]*>(.*?)</channel>', re.S | re.I)
OPTION = re.compile(r'^\s*(\w+)\s*=\s*(["\'])(.*?)\2', re.M)
ARCHIVE_KEY = re.compile(r"^(\d{4})(?:-(\d\d)|-W(\d\d))?$")


def read_cfg(path, seen):
    """Text of a pisg config file with its <include> files added after it."""
    path = os.path.abspath(path)
    if path in seen or path == OUT_CFG or not os.path.isfile(path):
        return ""
    seen.add(path)
    with open(path, encoding="utf-8", errors="replace") as fh:
        text = "".join(l for l in fh if not l.lstrip().startswith("#"))
    for m in INCLUDE.finditer(text):
        text += "\n" + read_cfg(m.group(2), seen)
    return text


def channels(text):
    """[(name, {option: value}, [logfiles])] for the channels that read eggdrop logfiles."""
    found = []
    for m in BLOCK.finditer(text):
        opts, logfiles, logdir = {}, [], ""
        for key, _, val in OPTION.findall(m.group(3)):
            key = key.lower()
            if key == "logfile":
                logfiles.append(val)
            elif key == "logdir":
                logdir = val
            else:
                opts[key] = val
        out = opts.get("outputfile", "")
        fmt = opts.get("format", "").lower()
        if not out.endswith(".html"):
            continue
        if logdir and not logfiles and fmt == "energymech":     # ZNC: one YYYY-MM-DD.log file per day
            opts["_logdir"] = logdir
            found.append((m.group(2), opts, []))
        elif logfiles and not logdir and fmt == "eggdrop":
            found.append((m.group(2), opts, logfiles))
    return found


def dir_days(logdir):
    """{date: path} of the day files in a ZNC log folder."""
    days = {}
    for f in glob.glob(os.path.join(logdir, "*.log")):
        m = DAY_FILE.match(os.path.basename(f))
        if m and os.path.getsize(f) > 0:
            days[dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))] = f
    return days


def link_days(days, windows, dirs):
    """Fill dirs[key] with links to the day files inside each window; returns {key: files linked}."""
    kept = {}
    for k, (start, end) in windows.items():
        os.makedirs(dirs[k])
        kept[k] = 0
        for day, f in days.items():
            if day >= start.date() and (end is None or day < end.date()):
                os.symlink(f, os.path.join(dirs[k], os.path.basename(f)))
                kept[k] += 1
    return kept


def log_days(path):
    """Yield (day, line) for each line of a logfile; day is a date."""
    first = None
    with open(path, "rb") as fh:
        for line in fh:
            m = DAY_MARK.match(line)
            if m:
                first = dt.date(int(m.group(3)), MONTHS[m.group(1)], int(m.group(2)))
                break
    if first is None:                                   # no midnight line at all: the file is one day
        day = dt.date.fromtimestamp(os.path.getmtime(path))
    else:
        day = first - dt.timedelta(days=1)              # lines before the first midnight line
    with open(path, "rb") as fh:
        for line in fh:
            m = DAY_MARK.match(line)
            if m:
                day = dt.date(int(m.group(3)), MONTHS[m.group(1)], int(m.group(2)))
            yield day, line


def first_day(logfiles):
    for path in logfiles:
        for day, _line in log_days(path):
            return day
    return None


def archive_windows(now, first, have):
    """{key: (start, end)} of the calendar periods that are over and do not have their pages yet."""
    today = now.date()
    wanted = {}
    y, m = first.year, first.month                      # months, from the first one of the log
    while (y, m) < (today.year, today.month):
        start = dt.datetime(y, m, 1)
        wanted["%04d-%02d" % (y, m)] = (start, dt.datetime(y + (m == 12), m % 12 + 1, 1))
        y, m = y + (m == 12), m % 12 + 1
    for y in range(first.year, today.year):             # years
        wanted["%04d" % y] = (dt.datetime(y, 1, 1), dt.datetime(y + 1, 1, 1))
    monday = today - dt.timedelta(days=today.weekday())  # weeks: the last ARCH_WEEKS finished ones
    for i in range(1, ARCH_WEEKS + 1):
        start = monday - dt.timedelta(weeks=i)
        if start + dt.timedelta(days=7) <= first:
            break
        iso = start.isocalendar()
        wanted["%04d-W%02d" % (iso[0], iso[1])] = (dt.datetime.combine(start, dt.time()),
                                                   dt.datetime.combine(start + dt.timedelta(days=7), dt.time()))
    return {k: v for k, v in wanted.items() if k not in have}


def write_slices(logfiles, windows, paths):
    """Write the lines of each window to paths[key]; returns {key: lines kept, midnight lines not counted}."""
    outs = {k: None for k in windows}
    kept = {k: 0 for k in windows}
    keep = {k: False for k in windows}
    try:
        for path in logfiles:
            for day, line in log_days(path):
                stamp = STAMP.match(line)
                is_mark = DAY_MARK.match(line) is not None
                if stamp:                               # a line without a stamp goes where the line before it went
                    when = dt.datetime.combine(day, dt.time(int(stamp.group(1)), int(stamp.group(2))))
                    for k, (start, end) in windows.items():
                        keep[k] = when >= start and (end is None or when < end)
                for k in windows:
                    if not keep[k]:
                        continue
                    if outs[k] is None:
                        outs[k] = open(paths[k], "wb")
                        if not is_mark:                 # pisg counts days from these lines
                            outs[k].write(("[00:00:00] --- %s\n" % day.strftime("%a %b %d %Y")).encode())
                    outs[k].write(line)
                    if not is_mark:
                        kept[k] += 1
    finally:
        for f in outs.values():
            if f:
                f.close()
    return kept


def page_exists(outdir, page, key):
    return all(os.path.exists(os.path.join(outdir, sub, "%s-%s.html" % (page, key))) for sub in LANG_DIRS)


def main():
    rebuild = "--rebuild-archive" in sys.argv
    now = dt.datetime.now()
    os.makedirs(SLICE_DIR, exist_ok=True)
    for old in glob.glob(os.path.join(SLICE_DIR, "*")):
        shutil.rmtree(old) if os.path.isdir(old) else os.remove(old)                                # every slice is cut again below; old archive slices are done with

    blocks, rolling_ok, archive = [], {}, {}
    for name, opts, logfiles in channels(read_cfg(MAIN_CFG, set())):
        logfiles = [f for f in logfiles if os.path.isfile(f)]
        outdir, outfile = os.path.split(opts["outputfile"])
        page = outfile[:-5]
        logdir = opts.pop("_logdir", "")
        days = dir_days(logdir) if logdir else {}
        first = min(days) if days else first_day(logfiles)
        if first is None:
            continue
        if not isinstance(first, dt.date):
            first = first.date()

        windows = {p: (now - dt.timedelta(days=d), None) for p, d in ROLLING}
        have = set()                                    # archive pages that exist already
        for f in glob.glob(os.path.join(outdir, glob.escape(page) + "-*.html")):
            key = os.path.basename(f)[len(page) + 1:-5]
            if ARCHIVE_KEY.match(key) and page_exists(outdir, page, key):
                have.add(key)
        windows.update(archive_windows(now, first, set() if rebuild else have))
        paths = {k: os.path.join(SLICE_DIR, "%s.%s%s" % (page, k, "" if logdir else ".log")) for k in windows}
        try:
            kept = link_days(days, windows, paths) if logdir else write_slices(logfiles, windows, paths)
        except OSError as exc:
            print("Skipped periods of %s: %s" % (name, exc), file=sys.stderr)
            continue

        rolling_ok[page] = []
        archive[page] = {"week": [], "month": [], "year": []}
        for key in windows:
            if kept[key] == 0:
                if logdir:
                    shutil.rmtree(paths[key], ignore_errors=True)
                elif os.path.exists(paths[key]):
                    os.remove(paths[key])
                if key in dict(ROLLING):                # an old rolling page would show stale numbers
                    for sub in LANG_DIRS:
                        stale = os.path.join(outdir, sub, "%s-%s.html" % (page, key))
                        if os.path.exists(stale):
                            os.remove(stale)
                continue
            if key in dict(ROLLING):
                rolling_ok[page].append(key)
            else:
                have.add(key)
            src = '  LogDir="%s/"' % paths[key] if logdir else '  Logfile="%s"' % paths[key]
            lines = ['<channel="%s">' % name, src,
                     '  OutputFile="%s"' % os.path.join(outdir, "%s-%s.html" % (page, key)), '  Period="%s"' % key]
            for k in ("format", "network"):
                if k in opts:
                    lines.append('  %s="%s"' % (k.capitalize(), opts[k]))
            for k, val in opts.items():                 # anything else set for the channel carries over
                if k not in ("format", "network", "outputfile", "period"):
                    lines.append('  %s="%s"' % (k, val))
            lines.append("</channel>\n")
            blocks.append("\n".join(lines))

        for key in sorted(have, reverse=True):          # newest first
            m = ARCHIVE_KEY.match(key)
            archive[page]["year" if m.group(2) is None and m.group(3) is None else "month" if m.group(2) else "week"].append(key)

    with open(OUT_CFG + ".tmp", "w", encoding="utf-8") as fh:
        fh.write("# Generated by scripts/pisg-periods.py - do not edit by hand.\n\n" + "\n".join(blocks))
    os.replace(OUT_CFG + ".tmp", OUT_CFG)

    for d in {os.path.dirname(o["outputfile"]) for _, o, _ in channels(read_cfg(MAIN_CFG, set()))}:
        for name, data in (("periods.json", rolling_ok), ("archive.json", archive)):
            with open(os.path.join(d, name + ".tmp"), "w", encoding="utf-8") as fh:
                json.dump(data, fh, sort_keys=True)
            os.replace(os.path.join(d, name + ".tmp"), os.path.join(d, name))


if __name__ == "__main__":
    main()
