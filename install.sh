#!/usr/bin/env bash
# Install the kicad-kibot skill for Claude Code.
#   ./install.sh                     -> ~/.claude/skills/kicad-kibot (every session)
#   ./install.sh --project <dir>     -> <dir>/.claude/skills/kicad-kibot (that project only)
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$HOME/.claude/skills"
if [ "${1:-}" = "--project" ]; then
    root="$(cd "${2:?--project needs a folder}" && pwd)/.claude/skills"
fi
mkdir -p "$root"
rm -rf "$root/kicad-kibot"
cp -R "$here/skills/kicad-kibot" "$root/kicad-kibot"
echo "kicad-kibot installed in $root/kicad-kibot"
echo "Review (revue.py) also needs the kicad-happy plugin:"
echo "  claude plugin marketplace add aklofas/kicad-happy && claude plugin install kicad-happy@kicad-happy"
echo "Scripts: python3 -I \"$root/kicad-kibot/scripts/new_project.py\" --help"
