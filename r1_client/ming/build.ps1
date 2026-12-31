param([string]$Zig = $env:ZIG, [string]$Recast = $env:RECAST_DIR, [switch]$NavOnly, [switch]$ClientOnly)
$ErrorActionPreference = 'Stop'
Push-Location "$PSScriptRoot\.."
try {
    if (!$Zig) {
        $Zig = (Get-Command zig -ErrorAction SilentlyContinue).Source
        if (!$Zig) { $Zig = (Get-ChildItem 'E:\tools\zig-*\zig.exe' | Select-Object -Last 1).FullName }
    }
    if (!$Recast) { $Recast = '..\.tooling\recast\recastnavigation-main' }
    $env:ZIG_GLOBAL_CACHE_DIR = "$PWD\native\zig-cache\ming"
    if (!$ClientOnly) {
        $sources = (Get-ChildItem "$Recast\Recast\Source\*.cpp").FullName
        & $Zig c++ -O2 -I "$Recast\Recast\Include" -o ming_nav.exe native/recast_cli.cpp @sources
        if ($LASTEXITCODE) { throw "Recast build failed" }
    }
    if (!$NavOnly) {
        # Bake the linear relief array offline. No random generation or disk
        # writes on the client's startup path.
        if (!(Test-Path -LiteralPath 'ming/paving.bin') -or
            (Get-Item 'ming/bake_paving.c').LastWriteTimeUtc -gt (Get-Item 'ming/paving.bin').LastWriteTimeUtc) {
            $baker = Join-Path $env:ZIG_GLOBAL_CACHE_DIR 'bake_paving.exe'
            New-Item -ItemType Directory -Force -Path $env:ZIG_GLOBAL_CACHE_DIR | Out-Null
            & $Zig cc -O2 -o $baker ming/bake_paving.c
            if ($LASTEXITCODE) { throw "Paving baker build failed" }
            & $baker ming/paving.bin
            if ($LASTEXITCODE) { throw "Paving bake failed" }
        }
        & $Zig cc -O2 -DMING_WORLD '-Wl,/subsystem:windows' -o GrimDynasty.exe d3d_terrain.c -ld3d11 -ldxgi -luser32 -lgdi32 -ladvapi32 -lwinmm -lole32 -luuid -lwindowscodecs
        if ($LASTEXITCODE) { throw "Client build failed" }
        # Ship the static plate beside the client when the driver is available.
        # A source-only build can still regenerate it on first run.
        try {
            & python -m ming.spawn
            if ($LASTEXITCODE) { Write-Warning "Capital bake failed. The client will rebuild at launch." }
        } catch { Write-Warning "Skipping capital bake: $_" }
    }
} finally { Pop-Location }
