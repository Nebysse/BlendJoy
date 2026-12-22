$ErrorActionPreference = "Stop"

$RootDir  = Split-Path -Parent $PSScriptRoot
$DistDir  = Join-Path $RootDir "dist"
$AddonSrc = Join-Path $RootDir "blender_addon\blenjoy"
$ZipPath  = Join-Path $DistDir "blenjoy_blender_addon.zip"
$ApkSrc   = Join-Path $RootDir "android_app\app\build\outputs\apk\debug\app-debug.apk"
$ApkDst   = Join-Path $DistDir "BlenJoyPad-debug.apk"

New-Item -ItemType Directory -Force -Path $DistDir | Out-Null

# 1. Build native C11 DLL & run C unit tests
Write-Host "[1/3] Building native C11 DLL (blenjoy_bt.dll)..."
& (Join-Path $RootDir "native\build_dll.ps1")
& (Join-Path $RootDir "native\build\blenjoy_native_test.exe")
if ($LASTEXITCODE -ne 0) { throw "Native C DLL test failed" }

# 2. Package official Blender 4.2+ Extension ZIP (manifest at root, without __pycache__)
Write-Host "[2/3] Packaging official Blender 4.2+ Extension ZIP..."
$StageDir = Join-Path $DistDir "_stage_addon"
if (Test-Path $StageDir) { Remove-Item -Recurse -Force $StageDir }
New-Item -ItemType Directory -Force -Path $StageDir | Out-Null

Get-ChildItem -Path $AddonSrc -Recurse -File | Where-Object {
    $_.FullName -notmatch '\\__pycache__\\' -and $_.Extension -ne '.pyc'
} | ForEach-Object {
    $rel = $_.FullName.Substring($AddonSrc.Length).TrimStart('\')
    $dest = Join-Path $StageDir $rel
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $dest) | Out-Null
    Copy-Item -Force $_.FullName $dest
}

if (Test-Path $ZipPath) { Remove-Item -Force $ZipPath }
Compress-Archive -Path (Join-Path $StageDir "*") -DestinationPath $ZipPath -CompressionLevel Optimal
Remove-Item -Recurse -Force $StageDir
Write-Host "    -> $ZipPath"

# 3. Copy compiled Android APK if present
if (Test-Path $ApkSrc) {
    Write-Host "[3/3] Copying Android APK..."
    Copy-Item -Force $ApkSrc $ApkDst
    Write-Host "    -> $ApkDst"
} else {
    Write-Host "[3/3] APK not found at $ApkSrc (run gradlew :app:assembleDebug first)"
}

Write-Host "[BlenJoy] Packaging complete!"
