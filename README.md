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

## 🚀 Setup in 4 steps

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

### 3. Run the guided setup

```
perl setup.pl
```

It finds the IRC logs already on your computer, asks a few questions, writes `pisg.cfg`, makes your first stats page,
and explains how to keep it up to date and where to host it for free. It never overwrites an existing `pisg.cfg`.
Want to look first? `perl setup.pl --dry-run` shows what it would do and changes nothing.

### 4. Run pisg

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

### Using ZNC?

Turn on clean logs, so pisg can read them (replace `YOURUSER`):

```
/msg *status loadmod log -sanitize /home/YOURUSER/.znc/users/YOURUSER/moddata/log/$NETWORK/$WINDOW.log
```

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
