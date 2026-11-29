# pisg-github.tcl - say the new commits and releases of the pisg GitHub repo in #pisg (patch notes).
#
# Every `mins` minutes it runs scripts/gh-notify.py, which asks the GitHub API what is new since last
# time and prints one line per commit / release. Each line goes to the channel. The bot talks from
# inside the channel, so it works with channel mode +n (the old GitHub Action could not).
#
# Load from eggdrop.conf, after pisg-service.tcl:  source scripts/pisg-github.tcl

namespace eval ghnotify {
    variable svc
    array set svc {
        chan   "#pisg"
        script "/home/chanstats/pisg/scripts/gh-notify.py"
        state  "/home/chanstats/pisg/gh-notify.json"
        repo   "PISG/pisg"
        branch "master"
        label  "PISG"
        mins   5
    }

    proc tick {} {
        variable svc
        # a failed run is only logged; the next tick tries again
        if {[validchan $svc(chan)] && [botonchan $svc(chan)]} {
            if {[catch {exec python3 $svc(script) --repo $svc(repo) --branch $svc(branch) --label $svc(label) --state $svc(state)} out]} {
                putlog "ghnotify: [string range $out 0 200]"
            } else {
                foreach line [split $out "\n"] {
                    set line [string trim $line]
                    if {$line ne ""} { puthelp "PRIVMSG $svc(chan) :$line" }
                }
            }
        }
        schedule
    }

    # One timer only, even after a rehash that loads this file again.
    proc schedule {} {
        variable svc
        foreach t [utimers] {
            if {[lindex $t 1] eq "ghnotify::tick"} { killutimer [lindex $t 2] }
        }
        utimer [expr {$svc(mins) * 60}] ghnotify::tick
    }

    schedule
    putlog "ghnotify: loaded, $svc(repo) -> $svc(chan) every $svc(mins) min"
}
