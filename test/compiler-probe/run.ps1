$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$repository = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$avocet = (Resolve-Path (Join-Path $repository 'avocet/avocet.exe')).Path
$rustc = (Get-Command rustc.exe -CommandType Application).Source
$utf8 = [Text.UTF8Encoding]::new($false, $true)
$runRoot = Join-Path $repository ('target/compiler-probe-runs/' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $runRoot -Force | Out-Null
Write-Host "Artifacts: $runRoot"

function Invoke-Probe {
    param(
        [string] $Name,
        [string] $Program,
        [string[]] $Arguments = @(),
        [int] $ExpectedExit = 0
    )

    $stdoutPath = Join-Path $runRoot "$Name.stdout"
    $stderrPath = Join-Path $runRoot "$Name.stderr"
    $start = @{
        FilePath = $Program
        WorkingDirectory = $runRoot
        WindowStyle = 'Hidden'
        Wait = $true
        PassThru = $true
        RedirectStandardOutput = $stdoutPath
        RedirectStandardError = $stderrPath
    }
    if ($Arguments.Count -gt 0) {
        $start.ArgumentList = ($Arguments | ForEach-Object { '"' + $_ + '"' }) -join ' '
    }
    $process = Start-Process @start
    $stdout = [IO.File]::ReadAllText($stdoutPath, $utf8)
    $stderr = [IO.File]::ReadAllText($stderrPath, $utf8)
    if (($ExpectedExit -ge 0 -and $process.ExitCode -ne $ExpectedExit) -or
        ($ExpectedExit -lt 0 -and $process.ExitCode -eq 0)) {
        throw "$Name returned $($process.ExitCode), expected $ExpectedExit.`n$stdout`n$stderr"
    }
    [pscustomobject]@{
        Stdout = $stdout.Replace("`r`n", "`n")
        Stderr = $stderr.Replace("`r`n", "`n")
        StdoutPath = $stdoutPath
    }
}

function Assert-Equal($Name, $Expected, $Actual) {
    if ($Expected -cne $Actual) {
        throw "$Name differed.`nExpected: [$Expected]`nActual: [$Actual]"
    }
}

function Assert-Diagnostic($Name, $Result, $Text) {
    if (-not ($Result.Stdout + $Result.Stderr).Contains($Text)) {
        throw "$Name did not report [$Text].`n$($Result.Stdout)`n$($Result.Stderr)"
    }
}

function Assert-SameBytes($Name, $First, $Second) {
    Assert-Equal $Name (Get-FileHash -LiteralPath $First).Hash (Get-FileHash -LiteralPath $Second).Hash
}

$avocetVersion = Invoke-Probe avocet-version $avocet @('--version')
$rustcVersion = Invoke-Probe rustc-version $rustc @('--version')
Write-Host ($avocetVersion.Stdout.Trim())
Write-Host ($rustcVersion.Stdout.Trim())

$null = Invoke-Probe rust-build $rustc @('--edition=2021', "$PSScriptRoot/semantics/semantics.rs", '-o', 'rust.exe')
$null = Invoke-Probe avocet-build $avocet @('build', "$PSScriptRoot/semantics/semantics.avo", '-o', 'semantics.exe')
$rustOutput = Invoke-Probe rust-output (Join-Path $runRoot 'rust.exe')
$avocetOutput = Invoke-Probe avocet-output (Join-Path $runRoot 'semantics.exe')
Assert-SameBytes 'Rust and Avocet stdout' $rustOutput.StdoutPath $avocetOutput.StdoutPath
$minimum = Invoke-Probe direct-minimum $avocet @('build', "$PSScriptRoot/semantics/min_i64_direct.avo", '-o', 'direct-minimum.exe') -ExpectedExit -1
Assert-Diagnostic 'Direct i64 minimum' $minimum '9223372036854775808'
$null = Invoke-Probe zero-escape-build $avocet @('build', "$PSScriptRoot/semantics/zero_escape.avo", '-o', 'zero-escape.exe')
$zeroEscape = Invoke-Probe zero-escape (Join-Path $runRoot 'zero-escape.exe')
Assert-Equal 'Zero byte escape' ('a\x00b' + "`n") $zeroEscape.Stdout
Write-Host 'PASS semantics'

$sourcePath = Join-Path $runRoot '한글 입력.rs'
$outputPath = Join-Path $runRoot '한글 출력.avo'
$temporaryPath = Join-Path $runRoot '한글 임시.tmp'
[IO.File]::WriteAllText($sourcePath, "가`r`n나`n끝", $utf8)
foreach ($case in 'fs-new', 'fs-existing') {
    if ($case -eq 'fs-existing') {
        [IO.File]::WriteAllText($outputPath, 'sentinel', $utf8)
    }
    $fileProbe = Invoke-Probe $case $avocet @('run', "$PSScriptRoot/fs/fs.avo")
    Assert-Equal $case "true`nwrite ok`nrename ok`nfalse`ntrue`ntrue`n" $fileProbe.Stdout
    Assert-SameBytes $case $sourcePath $outputPath
    Assert-Equal 'Temporary path after rename' $false (Test-Path -LiteralPath $temporaryPath)
}
Write-Host 'PASS filesystem'

$singleModule = Invoke-Probe single-module $avocet @('run', "$PSScriptRoot/modules/single/modules.avo") -ExpectedExit -1
Assert-Diagnostic 'Sibling module' $singleModule "Undefined symbol 'helper'"
$packageModule = Invoke-Probe package-module $avocet @('run', "$PSScriptRoot/modules/module-app")
Assert-Equal 'Local package dependency' "17`n" $packageModule.Stdout
Write-Host 'PASS modules'

$builtins = Invoke-Probe cli-builtins $avocet @('check', "$PSScriptRoot/cli/builtin_cli.avo") -ExpectedExit -1
foreach ($module in 'env', 'io', 'process') {
    Assert-Diagnostic "CLI module $module" $builtins "Undefined symbol '$module'"
}
$mainWithArgs = Invoke-Probe cli-params $avocet @('build', "$PSScriptRoot/cli/native_cli.avo", '-o', 'cli-native.exe') -ExpectedExit -1
Assert-Diagnostic 'main with parameters' $mainWithArgs 'must not take parameters'
$null = Invoke-Probe exit-code-build $avocet @('build', "$PSScriptRoot/cli/return_code.avo", '-o', 'return-code.exe')
$null = Invoke-Probe exit-code (Join-Path $runRoot 'return-code.exe') -ExpectedExit 23

$programFilesX86 = ${env:ProgramFiles(x86)}
$vswhere = Join-Path $programFilesX86 'Microsoft Visual Studio/Installer/vswhere.exe'
if (-not (Test-Path -LiteralPath $vswhere)) {
    throw 'Visual Studio Installer was not found. Install MSVC x64 build tools and a Windows 10/11 SDK.'
}
$visualStudio = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (-not $visualStudio) {
    throw 'The MSVC x64 build tools were not found.'
}
$msvcVersion = (Get-Content -LiteralPath (Join-Path $visualStudio 'VC/Auxiliary/Build/Microsoft.VCToolsVersion.default.txt') -Raw).Trim()
$msvc = Join-Path $visualStudio "VC/Tools/MSVC/$msvcVersion"
$sdkRoot = Join-Path $programFilesX86 'Windows Kits/10/Include'
$sdk = Get-ChildItem -LiteralPath $sdkRoot -Directory | Where-Object {
    (Test-Path -LiteralPath (Join-Path $_.FullName 'ucrt')) -and
    (Test-Path -LiteralPath (Join-Path $_.FullName 'shared')) -and
    (Test-Path -LiteralPath (Join-Path $_.FullName 'um'))
} | Sort-Object { [version]$_.Name } -Descending | Select-Object -First 1
if (-not $sdk) {
    throw 'A Windows SDK with UCRT, shared and UM headers was not found.'
}

$cl = Join-Path $msvc 'bin/Hostx64/x64/cl.exe'
$lib = Join-Path $msvc 'bin/Hostx64/x64/lib.exe'
$null = Invoke-Probe ffi-compile $cl @('/nologo', '/c', "/I$msvc/include", "/I$($sdk.FullName)/ucrt", "/I$($sdk.FullName)/shared", "/I$($sdk.FullName)/um", '/Focli-probe.obj', "$PSScriptRoot/cli/cli_probe.c")
$null = Invoke-Probe ffi-library $lib @('/nologo', '/OUT:cli_probe.lib', 'cli-probe.obj')
$null = Invoke-Probe ffi-link $avocet @('build', "$PSScriptRoot/cli/cli_ffi.avo", '-I', "$PSScriptRoot/cli", '-l', 'cli_probe', '-l', 'shell32', '-L', '.', '-o', 'cli-ffi.exe')
$ffi = Join-Path $runRoot 'cli-ffi.exe'
$echo = Invoke-Probe ffi-echo $ffi @('echo', '한글 입력.rs', '다른 출력.avo')
Assert-Equal 'Unicode arguments' "echo|한글 입력.rs|다른 출력.avo`n" $echo.Stdout
Assert-Equal 'Successful stderr' '' $echo.Stderr
$null = Invoke-Probe ffi-missing $ffi -ExpectedExit 2

$outputDirectory = Join-Path $runRoot '한글 디렉터리'
New-Item -ItemType Directory -Path $outputDirectory | Out-Null
$destination = Join-Path $outputDirectory '한글 결과.avo'
$moveArgs = @('move', $outputDirectory, $destination)
$new = Invoke-Probe ffi-new $ffi $moveArgs
Assert-Equal 'Successful move stdout' "moved`n" $new.Stdout
Assert-Equal 'Successful move stderr' '' $new.Stderr
Assert-Equal 'New output content' "새 내용`n" ([IO.File]::ReadAllText($destination, $utf8))
Assert-Equal 'Temporary files after move' 0 @(Get-ChildItem -LiteralPath $outputDirectory -Filter '*.tmp' -Force).Count
[IO.File]::WriteAllText($destination, 'sentinel', $utf8)
$collision = Invoke-Probe ffi-existing $ffi $moveArgs -ExpectedExit 23
Assert-Equal 'Failed move stdout' '' $collision.Stdout
Assert-Equal 'Failed move stderr' "이동 실패 183`n" $collision.Stderr
Assert-Equal 'Existing output content' 'sentinel' ([IO.File]::ReadAllText($destination, $utf8))
Assert-Equal 'Temporary files after collision' 0 @(Get-ChildItem -LiteralPath $outputDirectory -Filter '*.tmp' -Force).Count
Write-Host 'PASS Windows CLI and C FFI'
