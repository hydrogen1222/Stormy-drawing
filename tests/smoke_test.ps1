# Smoke test for install.ps1 and the plotting skill. Uses only temporary folders.
#   powershell -ExecutionPolicy Bypass -File tests\smoke_test.ps1
#   (also runs under pwsh on macOS and Linux)
# Set $env:PUBSTYLE_ALLOW_STANDIN = "1" on machines without Arial (draft font for the test).
$ErrorActionPreference = "Stop"
$Repo = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Installer = Join-Path $Repo "install.ps1"
$Tmp = Join-Path ([System.IO.Path]::GetTempPath()) ("stormy-drawing-test-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $Tmp | Out-Null
$sep = [System.IO.Path]::DirectorySeparatorChar

function Fail([string]$m) { Write-Host "FAIL: $m"; Remove-Item -LiteralPath $Tmp -Recurse -Force; exit 1 }
function Ok([string]$m) { Write-Host "PASS: $m" }
function P([string[]]$parts) { $p = $parts[0]; foreach ($x in $parts[1..($parts.Count - 1)]) { $p = Join-Path $p $x }; return $p }
function Install([string]$dir, [hashtable]$installArgs) {
    Push-Location $dir
    try { $out = & $Installer @installArgs 6>&1 | Out-String } finally { Pop-Location }
    return $out
}
$Py = $null
foreach ($c in @("python", "python3", "py")) {
    if (Get-Command $c -ErrorAction SilentlyContinue) { $Py = $c; break }
}
if (-not $Py) { Fail "no python found" }

try {
    # 1. fresh project, all harnesses
    $P1 = P @($Tmp, "fresh"); New-Item -ItemType Directory -Path $P1 | Out-Null
    Install $P1 @{} | Out-Null
    foreach ($d in @(".agents", ".claude", ".qwen", ".zcode")) {
        if (-not (Test-Path (P @($P1, $d, "skills", "plotting", "SKILL.md")))) { Fail "fresh: $d" }
    }
    Ok "fresh project install"

    # 2. running again without -Force changes nothing
    $out = Install $P1 @{}
    if ($out -notmatch "skip:") { Fail "rerun should skip" }
    Ok "rerun skips existing install"

    # 3. -Force replaces, -AgentsMd adds the note once
    Install $P1 @{ Force = $true; AgentsMd = $true } | Out-Null
    Install $P1 @{ AgentsMd = $true } | Out-Null
    $n = ([regex]::Matches((Get-Content -Raw (P @($P1, "AGENTS.md"))), "Stormy-drawing")).Count
    if ($n -lt 1) { Fail "AGENTS.md note missing" }
    if ((Get-Content -Raw (P @($P1, "AGENTS.md"))) -match "(?s)## Figures.*## Figures") { Fail "AGENTS.md note added twice" }
    Ok "-Force and -AgentsMd"

    # 4. -Global with a fake home, link mode
    $H = P @($Tmp, "home"); New-Item -ItemType Directory -Path $H | Out-Null
    $oldHome = $HOME
    Set-Variable -Name HOME -Value $H -Force -Scope Global
    try {
        $env:CODEX_HOME = ""
        & $Installer -Global -Harness "claude,agy" -Mode link 6>&1 | Out-Null
    } finally { Set-Variable -Name HOME -Value $oldHome -Force -Scope Global }
    foreach ($d in @(@(".claude", "skills"), @(".gemini", "config", "skills"))) {
        $dest = P (@($H) + $d + @("plotting"))
        if (-not (Get-Item -LiteralPath $dest -Force).LinkType) { Fail "global link: $dest" }
        if (-not (Test-Path (Join-Path $dest "SKILL.md"))) { Fail "global link target: $dest" }
    }
    # -Force on a link removes only the link, not the repo checkout
    Set-Variable -Name HOME -Value $H -Force -Scope Global
    try { & $Installer -Global -Harness claude -Force 6>&1 | Out-Null }
    finally { Set-Variable -Name HOME -Value $oldHome -Force -Scope Global }
    if (-not (Test-Path (P @($Repo, "skills", "plotting", "SKILL.md")))) { Fail "repo skill deleted through a link" }
    if ((Get-Item -LiteralPath (P @($H, ".claude", "skills", "plotting")) -Force).LinkType) { Fail "-Force did not replace the link with a copy" }
    Ok "global install, link mode, -Force over a link"

    # 5. -Target and -DryRun
    & $Installer -Target (P @($Tmp, "custom")) 6>&1 | Out-Null
    if (-not (Test-Path (P @($Tmp, "custom", "plotting", "SKILL.md")))) { Fail "target" }
    $P2 = P @($Tmp, "dry"); New-Item -ItemType Directory -Path $P2 | Out-Null
    Install $P2 @{ DryRun = $true } | Out-Null
    if (Get-ChildItem -Force -LiteralPath $P2) { Fail "dry-run changed files" }
    Ok "-Target and -DryRun"

    # 6. the installed skill works: new figure folder + all demo figure types
    $skill = P @($P1, ".agents", "skills", "plotting")
    & $Py (P @($skill, "scripts", "init_figure.py")) $P1 "Test_figure" | Out-Null
    if (-not (Test-Path (P @($P1, "figures", "_src", "01_Test_figure", "plot.py")))) { Fail "init_figure" }
    if (-not (Test-Path (P @($P1, "figures", "_src", "01_Test_figure", "data")))) { Fail "init_figure: no data folder" }
    $demo = P @($Tmp, "demo")
    $log = & $Py (P @($skill, "examples", "demo_all_types.py")) $demo 2>&1 | Out-String
    if ($LASTEXITCODE -ne 0) { Write-Host $log; Fail "demo_all_types" }
    if ($log -match "FAIL") { Write-Host $log; Fail "a demo figure failed its checks" }
    foreach ($mode in @("normal", "soft")) {
        $dir = P @($demo, $mode)
        if ((Get-ChildItem -LiteralPath $dir -Recurse -Filter "*.pdf").Count -ne 13) { Fail "expected 13 $mode demo figures" }
        if ((Get-ChildItem -LiteralPath $dir -Recurse -Filter "*.tif").Count -ne 13) { Fail "expected 13 $mode TIFF files" }
    }
    $tifCheck = "import sys, glob`nfrom PIL import Image`nfor f in glob.glob(sys.argv[1] + '/*/*/*.tif'):`n    im = Image.open(f)`n    assert im.mode == 'RGB' and im.info.get('compression') == 'tiff_lzw', f`n    assert round(im.info['dpi'][0]) == 1200, f"
    & $Py -c $tifCheck $demo
    if ($LASTEXITCODE -ne 0) { Fail "TIFF files are not RGB, LZW, 1200 dpi" }
    $parts = P @($Tmp, "demo_parts")
    $plog = & $Py (P @($skill, "examples", "demo_parts.py")) $parts 2>&1 | Out-String
    if ($LASTEXITCODE -ne 0) { Write-Host $plog; Fail "demo_parts" }
    if ($plog -match "FAIL") { Write-Host $plog; Fail "a demo part failed its checks" }
    foreach ($mode in @("normal", "soft")) {
        # one PDF in every part folder (the number of parts grows as parts are added)
        $nparts = (Get-ChildItem -LiteralPath (P @($parts, $mode)) -Directory).Count
        $npdf = (Get-ChildItem -LiteralPath (P @($parts, $mode)) -Recurse -Filter "*.pdf").Count
        if ($nparts -lt 15 -or $npdf -ne $nparts) { Fail "expected one PDF in each of the $mode part folders (at least 15)" }
    }
    if (Test-Path (P @($skill, "scripts", "colors.json"))) { Fail "a demo wrote colors.json into the skill" }
    Ok "init_figure, thirteen demo figures and every demo part in both colour modes"

    # 6a. the newer figure types, and a whole project that ends in a composite figure
    $nlog = & $Py (P @($skill, "examples", "demo_new_types.py")) (P @($Tmp, "demo_new")) 2>&1 | Out-String
    if ($LASTEXITCODE -ne 0) { Write-Host $nlog; Fail "demo_new_types" }
    if ($nlog -match "FAIL") { Write-Host $nlog; Fail "a new figure type failed its checks" }
    Ok "MSD, parity, DOS from CP2K and Multiwfn, voltage, EOS and schematics"
    & $Py -c "import ase, scipy" 2>$null
    if ($LASTEXITCODE -eq 0) {
        $dproj = P @($Tmp, "demo_project")
        $jlog = & $Py (P @($skill, "examples", "demo_project.py")) $dproj 2>&1 | Out-String
        if ($LASTEXITCODE -ne 0) { Write-Host $jlog; Fail "demo_project" }
        if ($jlog -match "FAIL") { Write-Host $jlog; Fail "a figure of the demo project failed its checks" }
        foreach ($f in @("Fig1_normal.png", "Fig1_soft.pdf", "01_LPSC_structure_soft.png")) {
            if (-not (Test-Path (P @($dproj, "figures", $f)))) { Fail "demo project: $f is missing" }
        }
        Ok "a project with six figures and a composite of them"
    } else {
        Write-Host "SKIP: demo project (pip install ase scipy to test it)"
    }

    # 6b. diagrams (Typst + fletcher), when the typst package is installed
    & $Py -c "import typst" 2>$null
    if ($LASTEXITCODE -eq 0) {
        $dia = P @($Tmp, "demo_dia")
        $dlog = & $Py (P @($skill, "examples", "demo_diagrams.py")) $dia 2>&1 | Out-String
        if ($LASTEXITCODE -ne 0) { Write-Host $dlog; Fail "demo_diagrams" }
        $npng = (Get-ChildItem -LiteralPath (P @($dia, "diagrams")) -Filter "*.png").Count
        if ($npng -ne 6) { Fail "expected 3 diagrams x 2 modes" }
        Ok "the three example diagrams"
    } else {
        Write-Host "SKIP: diagrams (pip install typst to test them)"
    }

    # 7. an outdated project style copy is replaced and archived
    $styleFile = P @($P1, "figures", "_src", "_style", "pubstyle.py")
    Set-Content -LiteralPath $styleFile -Value "# old copy without STYLE_VERSION"
    $out = & $Py (P @($skill, "scripts", "init_figure.py")) "--update" $P1 | Out-String
    if ($out -notmatch "UPDATED") { Fail "update-style" }
    if ((Get-Content -Raw $styleFile) -notmatch "(?m)^STYLE_VERSION") { Fail "update-style: not replaced" }
    if (-not (Get-ChildItem (P @($P1, "figures", "_src", "_old")) -Recurse -Filter "pubstyle.py")) { Fail "update: old copy not kept" }
    Ok "--update replaces an old style copy and keeps it"

    # 8. reading VASP files, the style checker, edge cases, SVG fonts, init_figure and the template
    $pylog = & $Py (P @($Repo, "tests", "test_pubstyle.py")) 2>&1 | Out-String
    if ($LASTEXITCODE -ne 0) { Write-Host $pylog; Fail "tests\test_pubstyle.py" }
    Ok "tests\test_pubstyle.py"
} finally {
    if (Test-Path -LiteralPath $Tmp) { Remove-Item -LiteralPath $Tmp -Recurse -Force }
}
Write-Host "smoke test: all passed"
