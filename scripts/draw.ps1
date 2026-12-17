<#
    draw.ps1 - one-shot wrapper for Windows PowerShell.

    Wraps interpreter discovery and encoding boilerplate so you only need one
    command. Exits non-zero when the generator self-check fails.

    Usage (arguments are forwarded verbatim to gen_module_tree.py):
      .\draw.ps1 --from-md .\examples\case1-community-single-row\structure.md `
                 --root "Some System" -o .\out\fig.svg
      .\draw.ps1 .\examples\case2-library-single-row\spec.json -o .\out\fig.svg --latin-upright

    Recognised wrapper switches (consumed here, not forwarded):
      -NoPng        skip PNG rendering
      -Python <exe> use a specific interpreter (otherwise auto-detected)

    NOTE: this file MUST be stored as UTF-8 WITH BOM. PowerShell 5.1 reads
    BOM-less UTF-8 as GBK and mangles non-ASCII bytes, sometimes badly enough
    to break the quoted strings. All content here is ASCII for that reason.
    NOTE: uses the automatic $args variable rather than a param() block with
    ValueFromRemainingArguments, which does not bind reliably in PowerShell 5.1.
#>
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path

if ($args.Count -eq 0) {
    Write-Output 'usage: .\draw.ps1 <gen_module_tree.py args> [-NoPng] [-Python <exe>]'
    Write-Output 'example: .\draw.ps1 --from-md .\examples\case1-community-single-row\structure.md --root "My System" -o .\out\fig.svg'
    exit 1
}

# ---- split wrapper switches from arguments destined for the generator ----
$noPng = $false
$pyHint = $null
$rest = @()
for ($i = 0; $i -lt $args.Count; $i++) {
    $a = [string]$args[$i]
    if ($a -eq '-NoPng') { $noPng = $true; continue }
    if ($a -eq '-Python') { $i++; $pyHint = [string]$args[$i]; continue }
    $rest += $a
}

# ---- locate a Python interpreter (no hardcoded absolute paths) ----
$cands = @()
if ($pyHint) { $cands += $pyHint }
if ($env:PYTHON) { $cands += $env:PYTHON }
$cands += @('python', 'python3', 'py')

$py = $null
foreach ($c in $cands) {
    $cmd = Get-Command $c -ErrorAction SilentlyContinue
    if ($cmd -and $cmd.Source) { $py = $cmd.Source; break }
}
if (-not $py) {
    Write-Output 'error: no Python interpreter found. Install Python 3.8+, or use -Python "<exe>", or set $env:PYTHON.'
    exit 2
}
$env:PYTHONIOENCODING = 'utf-8'

# Windows PowerShell 5.1 renders UTF-8 stdout as GBK, so the generator's Chinese
# log lines come out mangled. Force the console to UTF-8 before spawning it.
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}
try { $OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}

Write-Output "python: $py"
Write-Output '== generate SVG =='

# With $ErrorActionPreference='Stop', ANY stderr written by a native command is
# treated as a terminating error and kills this script - including harmless
# warnings. Temporarily relax it around every spawned process, then restore.
$pref = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
& $py (Join-Path $here 'gen_module_tree.py') @rest
$code = $LASTEXITCODE
$ErrorActionPreference = $pref

if ($code -ne 0) {
    Write-Output "FAILED: self-check did not pass (exit $code)"
    exit $code
}

# ---- optional PNG (needs node + @resvg/resvg-js; the SVG alone is fine) ----
if (-not $noPng) {
    $node = Get-Command node -ErrorAction SilentlyContinue
    $out = $null
    for ($i = 0; $i -lt $rest.Count - 1; $i++) {
        if ([string]$rest[$i] -eq '-o') { $out = $rest[$i + 1] }
    }
    if ($node -and $out) {
        Write-Output '== render PNG (optional) =='
        # Pipe stderr through Write-Output so PowerShell does not wrap it in a
        # red NativeCommandError block - a missing optional dependency is a
        # normal outcome here, not an error condition.
        $pref2 = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        & $node.Source (Join-Path $here 'render_svg2png.js') $out 2>&1 |
            ForEach-Object { Write-Output "$_" }
        $ErrorActionPreference = $pref2
    } elseif (-not $node) {
        Write-Output 'note: node not found, PNG skipped (SVG is enough)'
    }
}

Write-Output 'done'
