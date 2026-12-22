$ErrorActionPreference = "Stop"

$RootDir   = Split-Path -Parent $PSScriptRoot
$NativeDir = $PSScriptRoot
$BuildDir  = Join-Path $NativeDir "build"
$AddonBin  = Join-Path $RootDir "blender_addon\blenjoy\bin"

New-Item -ItemType Directory -Force -Path $BuildDir | Out-Null
New-Item -ItemType Directory -Force -Path $AddonBin | Out-Null

# Locate vcvars64.bat using vswhere
$vswhere = "C:\Program Files (x86)\Microsoft Visual Studio\Installer\vswhere.exe"
$vsPath = $null
if (Test-Path $vswhere) {
    $vsPath = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    if (-not $vsPath) {
        $vsPath = (& $vswhere -all -property installationPath | Select-Object -First 1)
    }
}
if (-not $vsPath) {
    throw "Visual Studio with MSVC x64 toolchain not found."
}

$vcvars = Join-Path $vsPath "VC\Auxiliary\Build\vcvars64.bat"
if (-not (Test-Path $vcvars)) {
    throw "vcvars64.bat not found at $vcvars"
}

Write-Host "[BlenJoy] Using Visual Studio: $vsPath"

$srcDll  = Join-Path $NativeDir "src\blenjoy_bt.c"
$srcTest = Join-Path $NativeDir "tests\test_native.c"
$incDir  = Join-Path $NativeDir "include"
$outDll  = Join-Path $BuildDir "blenjoy_bt.dll"
$outLib  = Join-Path $BuildDir "blenjoy_bt.lib"
$outTest = Join-Path $BuildDir "blenjoy_native_test.exe"

$batFile = Join-Path $BuildDir "run_build.bat"
$batContent = @"
@echo off
call "$vcvars"
if errorlevel 1 exit /b 1
cl /nologo /std:c11 /W4 /O2 /utf-8 /MD /DBLENJOY_EXPORTS /DUNICODE /D_UNICODE /I"$incDir" /LD "$srcDll" /Fo"$BuildDir\blenjoy_bt.obj" /Fe"$outDll" /link /IMPLIB:"$outLib" ws2_32.lib bthprops.lib
if errorlevel 1 exit /b 1
cl /nologo /std:c11 /W4 /O2 /utf-8 /MD /I"$incDir" "$srcTest" "$outLib" /Fo"$BuildDir\test_native.obj" /Fe"$outTest" /link ws2_32.lib
if errorlevel 1 exit /b 1
"@
Set-Content -Path $batFile -Value $batContent -Encoding ASCII

cmd.exe /c "`"$batFile`""
if ($LASTEXITCODE -ne 0) {
    throw "MSVC compilation failed with exit code $LASTEXITCODE"
}

Copy-Item -Force $outDll (Join-Path $AddonBin "blenjoy_bt.dll")
Write-Host "[BlenJoy] Built & copied DLL -> $(Join-Path $AddonBin 'blenjoy_bt.dll')"
Write-Host "[BlenJoy] Built test runner -> $outTest"
