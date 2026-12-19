# Install the kicad-kibot skill for Claude Code.
#   .\install.ps1                  -> %USERPROFILE%\.claude\skills\kicad-kibot (every session)
#   .\install.ps1 -Project <dir>   -> <dir>\.claude\skills\kicad-kibot (that project only)
param([string]$Project = "")

$ErrorActionPreference = "Stop"
$src = Join-Path $PSScriptRoot "skills\kicad-kibot"
if ($Project) {
    $root = Join-Path (Resolve-Path $Project) ".claude\skills"
} else {
    $root = Join-Path $HOME ".claude\skills"
}
$dst = Join-Path $root "kicad-kibot"
New-Item -ItemType Directory -Force $root | Out-Null
if (Test-Path $dst) {
    Remove-Item -Recurse -Force $dst
}
Copy-Item -Recurse $src $dst
Write-Output "kicad-kibot installed in $dst"
Write-Output "Review (revue.py) also needs the kicad-happy plugin:"
Write-Output "  claude plugin marketplace add aklofas/kicad-happy"
Write-Output "  claude plugin install kicad-happy@kicad-happy"
Write-Output "Scripts: python -I `"$dst\scripts\new_project.py`" --help"
