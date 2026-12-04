<div align="center">

# 📊 pisg

**Turn your IRC logs into stats your channel will actually read.**
Who talks the most, who never sleeps, who swears, who loves whom: pisg, the Perl IRC Statistics Generator,
reads the logfiles and writes a good-looking web page. No database, no server, nothing to pay for.

[Homepage](https://pisg.github.io/) · [Changelog](CHANGELOG.md) · [Docs](docs/pisg-doc.html) · [Chat on #pisg (Undernet)](irc://irc.undernet.org/pisg) · [Issues](https://github.com/PISG/pisg/issues)

</div>

---

## ✨ What you get

- 🌗 **Modern light/dark themes**, a side menu on wide screens, a slim bar on phones.
- 🕸️ **A relation map**: an interactive "who talks to whom".
- 🏆 **Top talkers, roles, time personalities, smilies, URLs, topics, karma** and a lot more.
- 📺 **Many channels in one run**: a channel that cannot be read is skipped, the others are still made.
- 🏠 **A landing page** for all your channels (`site/index.html`).
- 🛡️ **Safe output**: a page is only replaced once the new one is complete. `BadUrls` keeps spam links out.
- 🔌 **Reads your logs as they are**: eggdrop, ZNC, irssi, WeeChat, HexChat, mIRC, AdiIRC and [many more](docs/FORMATS).
- 🌍 **Many languages**: the texts on the page follow the language you pick in `pisg.cfg`.

---

## 🚀 Setup in 5 steps

### 1. Install Perl

pisg is a Perl script, so Perl comes first. **Everything pisg needs ships with Perl itself** (Perl 5.14 or newer).
There is nothing to download from CPAN.

First check whether you already have it:

```
perl -v
```

If that prints a version, skip to step 2. If not, pick your system:

| System | How to install Perl |
| --- | --- |
| **Windows** | Download and run the installer from [strawberryperl.com](https://strawberryperl.com/), then open a **new** terminal (PowerShell or `cmd`) and run `perl -v`. Or: `winget install StrawberryPerl.StrawberryPerl` |
| **Debian / Ubuntu / Raspberry Pi OS** | `sudo apt update && sudo apt install perl` |
| **Fedora / RHEL / Rocky / Alma** | `sudo dnf install perl` |
| **Arch / Manjaro** | `sudo pacman -S perl` |
| **Alpine** | `sudo apk add perl` |
| **macOS** | Perl is already there. If `perl -v` fails: `brew install perl` ([Homebrew](https://brew.sh/)) |
| **FreeBSD** | `sudo pkg install perl5` |

### 2. Get pisg

Download the [latest release](https://github.com/PISG/pisg/releases) and unpack it, or with git:

```
git clone https://github.com/PISG/pisg.git
cd pisg
```

### 3. Turn on logging

pisg reads logs, so your IRC program has to write them first. Using a plain IRC client (irssi, WeeChat, HexChat, mIRC)?
Switch its logging on and carry on to step 4. Open the card for your program below; each one has the settings that matter.

<details>
<summary><b>Eggdrop</b> (bot) — <code>Format = "eggdrop"</code></summary>

&nbsp;

Put this in `eggdrop.conf`. One `logfile` line per channel, and the flags are what pisg needs to count chat, joins, parts, kicks and modes:

```tcl
# one log per channel; j = joins/parts/quits/nicks, p = public chat, k = kicks/bans/modes
logfile jpk #yourchannel "logs/yourchannel"

set max-logs 20
set max-logsize 0
set raw-log 0

# a timestamp on every line, in the format pisg reads
set log-time 1
set timestamp-format {[%H:%M:%S]}

# keep every day instead of only the current log, and name the files so they sort by date
set keep-all-logs 1
set logfile-suffix ".%Y%m%d"
set switch-logfiles-at 300
```

Then `.rehash` the bot (or restart it). With these lines the logs come out as `logs/yourchannel.20261204`, one file per day.
Point pisg at the folder in `pisg.cfg`:

```
<channel="#yourchannel">
    LogDir = "/path/to/eggdrop/logs/"
    LogPrefix = "yourchannel."
    Format = "eggdrop"
    Maintainer = "you"
</channel>
```

- `logfile-suffix ".%Y%m%d"` matters: it makes the files sort in date order, so pisg reads them oldest to newest. The default suffix does not.
- Without `keep-all-logs 1` eggdrop deletes old logs and your stats only ever cover the last few days.
- `set log-time 1` and the `timestamp-format` give every line the `[HH:MM:SS]` stamp pisg reads. Keep them on.
- Run pisg as the same user as the bot, or make sure it can read the `logs/` folder.
- A bot that must not log a channel just gets no `logfile` line for it.

</details>

<details>
<summary><b>ZNC</b> (bouncer) — <code>Format = "energymech"</code></summary>

&nbsp;

Load the log module with `-sanitize`, so colours and bold codes stay out of the logs:

```
/msg *status loadmod log -sanitize
```

ZNC then writes one folder per channel and one file per day, under its data folder (`~/.znc/` on Linux). Replace `YOURUSER` and `NETWORK` below, and use the `energymech` format:

```
<channel="#yourchannel">
    LogDir = "/home/YOURUSER/.znc/users/YOURUSER/moddata/log/NETWORK/#yourchannel/"
    Format = "energymech"
</channel>
```

- `perl setup.pl` knows these paths, for the user, network and global module scopes, and fills them in for you.
- Joins, quits and nick changes are logged by default. If they are off, turn them on with `/msg *log Set joins true`, `/msg *log Set quits true` and `/msg *log Set nickchanges true` (ZNC 1.7 or newer).
- `/msg *log ListRules` shows what is logged. ZNC logs private messages too, unless you restrict it with `/msg *log SetRules`. Keep queries out of any logs that feed public stats.
- ZNC only logs while it is connected to the network. Logs from before you loaded the module do not exist.

</details>

<details>
<summary><b>irssi</b> (console, Linux/macOS) — <code>Format = "irssi"</code></summary>

&nbsp;

Turn on automatic logging, then save:

```
/set autolog on
/save
```

irssi writes `~/irclogs/<network>/<#channel>.log` and puts a `HH:MM` stamp on every line. Keep irssi's **default theme**, because pisg reads the default line layout. The `(real name)` that `autorealname.pl` adds is fine. The same format reads `ii` / `wmii` logs.

```
<channel="#yourchannel">
    Logfile = "/home/YOU/irclogs/NETWORK/#yourchannel.log"
    Format = "irssi"
</channel>
```

</details>

<details>
<summary><b>WeeChat</b> (console, Linux/macOS) — <code>Format = "weechat3"</code></summary>

&nbsp;

The `logger` plugin is on by default. Check it, and keep the default time stamp:

```
/set logger.file.auto_log on
/set logger.file.time_format "%Y-%m-%d %H:%M:%S"
/save
```

Logs go to `~/.local/share/weechat/logs/` (older versions: `~/.weechat/logs/`), one file per buffer, named `irc.<server>.<#channel>.weechatlog`.

```
<channel="#yourchannel">
    Logfile = "/home/YOU/.local/share/weechat/logs/irc.NETWORK.#yourchannel.weechatlog"
    Format = "weechat3"
</channel>
```

`weechat3` is for WeeChat 0.3 and newer. Very old logs (before 0.3) use `Format = "weechat"`.

</details>

<details>
<summary><b>HexChat / XChat</b> (Windows, Linux, macOS) — <code>Format = "xchat"</code></summary>

&nbsp;

In HexChat: **Settings → Preferences → Chatting → Logging**.

- Tick **Enable logging of conversations to disk**.
- Tick **Insert timestamps in logs**. pisg needs them. Leave the format at its default.
- Keep the default log filename `%n/%c.log` (one folder per network, one file per channel).

Logs are in `~/.config/hexchat/logs/` on Linux and `%APPDATA%\HexChat\logs\` on Windows.

```
<channel="#yourchannel">
    Logfile = "/home/YOU/.config/hexchat/logs/NETWORK/#yourchannel.log"
    Format = "xchat"
</channel>
```

XChat 2.x worked the same way. Its "brand new" 2005 log format hides the difference between actions and events; the old text theme brings the readable format back (see [`docs/FORMATS`](docs/FORMATS)).

</details>

<details>
<summary><b>mIRC / AdiIRC / IRCAP</b> (Windows) — <code>Format = "mIRC"</code></summary>

&nbsp;

Turn on logging **and** timestamps: **Options → IRC → Logging**. Tick the channel logging box and **Timestamp logs** (pisg needs `[HH:MM]` or `[HH:MM:SS]`).

Logs are in `%APPDATA%\mIRC\logs\` (AdiIRC: `%APPDATA%\AdiIRC\Logs\`), named `#channel.network.log`.

```
<channel="#yourchannel">
    Logfile = "C:\Users\YOU\AppData\Roaming\mIRC\logs\#yourchannel.NETWORK.log"
    Format = "mIRC"
</channel>
```

- mIRC 6.x writes lines that make modes look like actions. Use `Format = "mIRC6hack"` with the small script in [`docs/FORMATS`](docs/FORMATS), or `Format = "mIRC6"` without it (not recommended).
- IRCAP 7.5 uses `Format = "IRCAP"`.
- Trillian: set timestamps to `[%h:%m]` in its preferences and use `Format = "Trillian"`.

</details>

<details>
<summary><b>Konversation</b> (KDE) — <code>Format = "konversation"</code></summary>

&nbsp;

Turn on logging in **Settings → Configure Konversation → Behavior → Logging**, and keep timestamps in the log. Konversation writes one log file per channel in its data folder (`~/.local/share/konversation/logs/` on current systems).

```
<channel="#yourchannel">
    Logfile = "/home/YOU/.local/share/konversation/logs/NETWORK_#yourchannel.log"
    Format = "konversation"
</channel>
```

Check the real file name in that folder: Konversation names the files after the server or network.

</details>

<details>
<summary><b>KVIrc</b> (KDE, Windows) — <code>Format = "kvirc"</code></summary>

&nbsp;

Turn on channel logging in the KVIrc options. Version 2.x logs are supported. Actions and `+o` / `-o` modes are not detected, so add this to `pisg.cfg`:

```
<set ShowActionLine="0">
```

(`Format = "kvirc"`.)

</details>

<details>
<summary><b>Supybot / Limnoria, rbot, PircBot, JavaBot, bots in other languages</b></summary>

&nbsp;

- **Supybot** (tested with 0.77): `Format = "supy"`. Limnoria uses a similar log, but check a few lines first.
- **rbot** (Ruby): `Format = "rbot"`.
- **PircBot** (Java): `Format = "pircbot"`. Lines carry millisecond timestamps, and pisg counts what the bot wrote under the nick set in `Maintainer`.
- **JavaBot** 0.3.3 or newer: `Format = "javabot"`.

The full list of every other client and bot is in the card below.

</details>

<details>
<summary><b>Everything else pisg can read</b> (all supported <code>Format</code> values)</summary>

&nbsp;

| `Format =` | Program | What to do |
| --- | --- | --- |
| `eggdrop`, `RacBot` | Eggdrop, its RacBot fork | See the Eggdrop card |
| `energymech` | Energymech bot, ZNC | Default logs work |
| `irssi` | irssi, ii/wmii | See the irssi card |
| `weechat3`, `weechat` | WeeChat | See the WeeChat card |
| `xchat` | HexChat, XChat | See the HexChat card |
| `mIRC`, `mIRC6`, `mIRC6hack`, `IRCAP`, `Trillian` | mIRC, AdiIRC, IRCAP, Trillian | Timestamp the logs |
| `konversation`, `kvirc` | Konversation, KVIrc | See their cards |
| `hydra` | HydraIRC | Default logs work |
| `virc98` | ViRC '98 | Turn on "Stamp every message logged with current time" |
| `ircle` | Ircle (old Mac client) | Support is partial |
| `Vision` | Vision (BeOS) | Turn on timestamps; default messages only |
| `ircII` | ircII | Add the `on #^timer` lines from [`docs/FORMATS`](docs/FORMATS); set `Maintainer` |
| `sirc` | sirc | Load `scripts/sirc-timestamp.pl` into sirc |
| `bxlog` | BitchX | Use `scripts/bxlog-pisg.bx` |
| `axur` | EPIC with the AXUR script | Both of its line styles work |
| `muh`, `muh2`, `miau` | muh, miau (bouncers) | For `muh` add `timestamptemplate = "[%a %d %b %H:%M:%S]";` to `muhrc` |
| `psybnc`, `dircproxy` | psyBNC, dircproxy (bouncers) | dircproxy keeps nick changes in a separate file, so nick tracking will not work |
| `grufti`, `mbot`, `winbot`, `zcbot`, `bobot`, `perlbot`, `infobot`, `blootbot`, `dancer`, `oer`, `lulubot`, `moobot`, `mozbot` | Bots with their own log formats | See [`docs/FORMATS`](docs/FORMATS) for a sample line and the settings each one needs. `mbot` needs `timemode 1`. `oer` is only partly supported. `mozbot` reads the XMLLogger module, not its standard logs |
| `supy`, `rbot`, `pircbot`, `javabot` | Supybot, rbot, PircBot, JavaBot | See the bots card |
| `DCpp` | DC++ hub botnet log | Not IRC: put the bot nicks in `<set botnicks="bot1 bot2">` |

If yours is not here, adding a format is mostly a short Perl file: copy `modules/Pisg/Parser/Format/Template.pm`, or ask on `#pisg`.

</details>

### 4. Run the guided setup

```
perl setup.pl
```

It finds the IRC logs already on your computer, asks a few questions, writes `pisg.cfg`, makes your first stats page,
and explains how to keep it up to date and where to host it for free. It never overwrites an existing `pisg.cfg`.
Want to look first? `perl setup.pl --dry-run` shows what it would do and changes nothing.

### 5. Run pisg

```
perl pisg
```

(On Linux, BSD and macOS `./pisg` works too.) It reads `pisg.cfg` and writes your page. Open the HTML file in a browser.
Put it on a schedule (cron on Linux/macOS, Task Scheduler on Windows) and the stats stay fresh by themselves.
The guided setup offers to do that for you.

---

## 🔧 Configuring by hand

Prefer to do it yourself? Two ways:

- **`pisg.cfg`**: the flexible way, with as many channels as you like. `pisg.cfg.example` lists every option;
  the full manual, with a complete example at the end, is [`docs/pisg-doc.html`](docs/pisg-doc.html).
- **Command line**: handy for a quick test, but one channel only:

  ```
  perl pisg -ch "#channel" -l logfile.log -f mIRC -o index.html
  ```

  `perl pisg --help` lists every option. A setting on the command line overrides the same one in `pisg.cfg`.

---

## 💡 Good to know

- The bar graphics and the stylesheet are written **into the page itself**, so there is nothing else to copy next to it.
  User pictures (the `pic` option) are looked up relative to the page, or use `PicLocation` / `ImagePath`.
- The stats look best with **at least one day of logs**. Some counters (smilies, exclamation marks and so on) need more.
- Languages are listed in `lang.txt`. Found a mistake, or want to add a translation? Open a pull request.
- Optional extras live in [`scripts/`](scripts/): profiles people edit from IRC (eggdrop), automatic nick merging and log converters.
  For a bot that lets anybody ask for channel stats, see [pisg-eggdrop](https://github.com/PISG/pisg-eggdrop).

## 🆕 What's new in 1.0a

The "Modern Look" release: guided setup, four new colour schemes, seven new sections, a landing page,
multi-channel runs and safer output. The details are in [CHANGELOG.md](CHANGELOG.md); the full history back to 2001 is in
[`docs/Changelog`](docs/Changelog).

## 🙋 Need help?

Join us on Undernet: **irc.undernet.org, channel #pisg**.
Bugs, patches and feature requests: <https://github.com/PISG/pisg/issues>.
Homepage: <https://pisg.github.io/>.

Have fun 🙂
