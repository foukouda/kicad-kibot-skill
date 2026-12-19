#!/usr/bin/env python3
"""Last look before "push sur github": what the CI would erase, what should not go out, what is out of date.

Usage
  git fetch, then: python -I avant_push.py PROJECT_DIR

Read only. It looks at every file that differs from the remote branch, committed or not. Exit code 1 on a STOP.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

PRIVATE = re.compile(rb"[A-Za-z]:[\\/]+Users[\\/]+(?!Public|runner)\w[\w.-]*|/(?:home|Users)/(?!runner|cache)\w[\w.-]*/|"
                     rb"\b(?:ghp_|github_pat_|sk-)[\w-]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY")
MAIL = re.compile(rb"[\w.+-]+@[\w-]+\.[a-z]{2,}", re.I)
PUBLIC_MAIL = (b"noreply", b"example.", b"@users.")
BY_HAND = re.compile(r"\.kicad_(sch|pcb|pro)$|^CHANGELOG|^kibot_(yaml|resources)/|^\.github/")


def lost_lines(readme, template):
    """README lines that the template does not produce: the CI rebuilds README.md and they disappear."""
    def lines(p):
        return [x.strip() for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    t = lines(template)
    var = [re.compile(".*".join(map(re.escape, re.split(r"\$\{[^}]*\}", x)))) for x in t if "${" in x]
    return [x for x in lines(readme) if x not in set(t) and not any(v.fullmatch(x) for v in var)]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    d = Path(ap.parse_args().project).resolve()

    def git(*x, ok=False):
        r = subprocess.run(["git", "-C", str(d), *x], capture_output=True)
        if r.returncode and not ok:
            sys.exit(r.stderr.decode("utf-8", "replace"))
        return None if r.returncode else r.stdout.decode("utf-8", "replace")

    stop, warn = [], []
    remote = [b for b in ("origin/dev", "origin/main") if git("rev-parse", "-q", "--verify", b, ok=True)]
    if not remote:
        sys.exit("no origin/dev and no origin/main: git fetch first")
    names = set(git("diff", "--name-only", "-z", "--diff-filter=d", remote[0]).split("\0"))
    names |= set(git("ls-files", "-o", "--exclude-standard", "-z").split("\0"))
    names = sorted(n for n in names if n and (d / n).is_file())

    readme, template = d / "README.md", d / "kibot_resources" / "templates" / "readme.txt"
    if readme.exists() and template.exists():
        lost = lost_lines(readme, template)
        if lost:
            stop.append(f"README.md: {len(lost)} line(s) missing from kibot_resources/templates/readme.txt, the CI will erase "
                        f"them. First one: {lost[0][:80]}")
    for n in names:
        f = d / n
        mb = f.stat().st_size / 1e6
        if mb > 50:
            stop.append(f"{n}: {mb:.0f} MB, ask first (GitHub refuses 100 MB)")
        elif mb > 10:
            warn.append(f"{n}: {mb:.0f} MB, stays in the history for ever")
        if f.suffix == ".kicad_prl":
            warn.append(f"{n}: window settings only, leave it out of the commit")
        data = f.read_bytes()
        if b"\0" in data[:8192]:
            continue
        hit = PRIVATE.search(data)
        if hit:
            stop.append(f"{n}: personal path or key ({hit[0][:10].decode('utf-8', 'replace')}...)")
        if any(not any(p in m.lower() for p in PUBLIC_MAIL) for m in MAIL.findall(data)):
            warn.append(f"{n}: holds an e-mail address")
    pcb = next(iter(d.glob("*.kicad_pcb")), None)
    for z in (d / "Manufacturing" / "JLCPCB").glob("*.zip"):
        if pcb and z.stat().st_mtime < pcb.stat().st_mtime:
            warn.append(f"{z.name} is older than the board: run fabrication.py --compare")
    if list(d.glob("~*.lck")):
        warn.append("the project is open in KiCad: have it saved first")
    for b in remote:
        if git("merge-base", "--is-ancestor", b, "HEAD", ok=True) is None:
            hand = [x for x in git("diff", "--name-only", f"HEAD...{b}").splitlines() if BY_HAND.search(x)]
            if hand:
                stop.append(f"{b} has commits that are not here, with {', '.join(hand[:4])}: merge them, do not overwrite")
            else:
                warn.append(f"{b} has commits that are not here (generated files only): git pull or merge -s ours first")
    print(f"{len(names)} file(s) differ from {remote[0]}")
    for x in warn:
        print("check", x)
    for x in stop:
        print("STOP ", x)
    print("not ready" if stop else "ready")
    sys.exit(1 if stop else 0)


if __name__ == "__main__":
    main()
