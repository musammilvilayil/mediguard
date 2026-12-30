# Prepares MediGuard on a Windows 10 or 11 computer and starts it.
#
#   setup.bat            check the tools, install what is missing, then start
#   setup.bat -NoStart   install only
#   START-MEDIGUARD.bat            start (later, for daily use)
#
# Tools are downloaded from their official sites in a fixed version and checked by their SHA-256 hash.
# They go to %USERPROFILE%\.project-tools and change nothing else on the computer. No administrator is needed unless the
# Microsoft Visual C++ runtime is missing: then Windows asks for permission once.
# Finished steps are skipped, so setup.bat can be run again after an interruption.
param([switch]$NoStart, [switch]$Start)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$tools = if ($env:PROJECT_TOOLS) { $env:PROJECT_TOOLS } else { Join-Path $env:USERPROFILE '.project-tools' }
$downloads = Join-Path $tools 'downloads'

function Write-Step($text) { Write-Host "`n$text" -ForegroundColor Cyan }
function Write-Done($text) { Write-Host "  OK  $text" -ForegroundColor Green }

function Get-Download($name, $url, $file, $hash, $signer) {
    # Continues after an interruption, and accepts a file only with the right hash or signature.
    New-Item -ItemType Directory -Force -Path $downloads | Out-Null
    $target = Join-Path $downloads $file
    foreach ($try in 1..6) {
        if (-not (Test-Path -LiteralPath $target)) {
            Write-Host "  Downloading $name ..."
            & "$env:WINDIR\System32\curl.exe" -f -L -C - --connect-timeout 30 --progress-bar -o "$target.part" $url
            if ($LASTEXITCODE -ne 0) {
                if ($LASTEXITCODE -in 22, 33 -and (Test-Path -LiteralPath "$target.part")) { Remove-Item -LiteralPath "$target.part" }
                Write-Host "  The download stopped (curl code $LASTEXITCODE). Trying again ..."
                Start-Sleep -Seconds 3
                continue
            }
            Move-Item -LiteralPath "$target.part" -Destination $target
        }
        if ($hash) { $good = (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash -eq $hash }
        else {
            $signature = Get-AuthenticodeSignature -LiteralPath $target
            $good = $signature.Status -eq 'Valid' -and $signature.SignerCertificate.Subject -match "(^|, )O=`"?$([regex]::Escape($signer))"
        }
        if ($good) { return $target }
        Remove-Item -LiteralPath $target
        Write-Host '  The file was damaged. Trying again ...'
    }
    throw "$name could not be downloaded. Check the internet connection and run setup.bat again."
}

function Expand-Package($archive, $folder, $inside) {
    # Unpacks beside the final place first, so an interrupted run never leaves half a program behind.
    $temporary = "$folder.unpacking"
    if (Test-Path -LiteralPath $temporary) { Remove-Item -LiteralPath $temporary -Recurse -Force }
    New-Item -ItemType Directory -Force -Path $temporary | Out-Null
    & "$env:WINDIR\System32\tar.exe" -xf $archive -C $temporary
    if ($LASTEXITCODE -ne 0) { throw "$archive could not be unpacked. Is the disk full?" }
    Move-Item -LiteralPath (Join-Path $temporary $inside) -Destination $folder
    Remove-Item -LiteralPath $temporary -Recurse -Force
    Remove-Item -LiteralPath $archive
}

function Get-Answer($file, $arguments) {
    # What a program prints, or nothing if it is missing or fails.
    $ErrorActionPreference = 'SilentlyContinue'
    $found = Get-Command $file | Select-Object -First 1
    if (-not $found) { return }
    $answer = & $found.Source @arguments 2>$null
    if ($LASTEXITCODE -eq 0) { return "$answer".Trim() }
}

function Use-Node {
    # The installed Node.js if it is new enough, otherwise a copy for these projects.
    $version = Get-Answer 'node.exe' @('-p', 'process.versions.node')
    $good = $version -and [version]$version -ge [version]'22.18.0' -and (Get-Command npm.cmd -ErrorAction SilentlyContinue)
    if (-not $good) {
        if ($version) { Write-Host "  Node.js $version is on this computer, but 22.18 or newer is needed. It stays as it is." }
        $own = Join-Path $tools 'node-26.15.1'
        if (-not (Test-Path -LiteralPath "$own\node.exe")) {
            $file = 'node-v26.15.1-win-x64'
            Expand-Package (Get-Download 'Node.js 26.15.1 (40 MB)' "https://nodejs.org/dist/v26.15.1/$file.zip" "$file.zip" 'D2547F11D5F9B9D227C73AE32CE7C47EA9ACFDF1FE77421268909C5E0C37DE1E') $own $file
        }
        $env:Path = "$own;$env:Path"
        $version = '26.15.1'
    }
    Write-Done "Node.js $version"
}

function Use-Python($wanted) {
    # The first "python" on the path if its version fits, otherwise a copy for these projects.
    $files = @{
        '3.11.9'  = '9283876D58C017E0E846F95B490DA3BCA0FC0A6EE1134B2870677CFB7EEC3C67'
        '3.12.10' = '0EB85C2DFCCCCF1B17352DE4C397F69194035B7D37149EACC16F1147D93DE3B8'
    }
    $version = Get-Answer 'python.exe' @('-c', "import sys,struct;print('%d.%d.%d' % sys.version_info[:3] if struct.calcsize('P') == 8 else '32-bit')")
    if (-not ($version -match $wanted.fits)) {
        $exact = $wanted.version
        $own = Join-Path $tools "python-$exact"
        if (-not (Test-Path -LiteralPath "$own\python.exe")) {
            Expand-Package (Get-Download "Python $exact (15 MB)" "https://api.nuget.org/v3-flatcontainer/python/$exact/python.$exact.nupkg" "python-$exact.zip" $files[$exact]) $own 'tools'
        }
        $env:Path = "$own;$env:Path"
        $version = $exact
    }
    Write-Done "Python $version"
}

function Use-VisualCpp {
    # Compiled packages and MongoDB need Microsoft's C++ runtime. Most computers have it already.
    $missing = 'vcruntime140.dll', 'vcruntime140_1.dll', 'msvcp140.dll' | Where-Object { -not (Test-Path "$env:WINDIR\System32\$_") }
    if ($missing) {
        $installer = Get-Download 'Microsoft Visual C++ runtime (25 MB)' 'https://aka.ms/vs/17/release/vc_redist.x64.exe' 'vc_redist.x64.exe' $null 'Microsoft Corporation'
        Write-Host '  Windows now asks for permission to install the Microsoft Visual C++ runtime. Choose Yes.'
        $process = Start-Process -FilePath $installer -ArgumentList '/install /passive /norestart' -PassThru -Wait
        if ($process.ExitCode -notin 0, 1638, 3010) { throw "The Microsoft Visual C++ runtime was not installed (code $($process.ExitCode))." }
    }
    Write-Done 'Microsoft Visual C++ runtime'
}

function Test-Port($port) {
    $client = New-Object Net.Sockets.TcpClient
    try { $client.Connect('localhost', $port); return $true } catch { return $false } finally { $client.Close() }
}

function Assert-Stopped($port) {
    if (Test-Port $port) { throw "Something already runs on port $port. If it is MediGuard, use http://localhost:$port or close its window first." }
}

function Invoke-Checked($what, $command) {
    # The program's own output is shown. Out-Host keeps it out of a function's result.
    & $command | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "$what did not finish. The reason is above. If it is about the network, check the internet and run setup.bat again." }
}

function Install-Packages($folder) {
    # Exact versions from package-lock.json. Skipped when they are already there.
    $wanted = (Get-FileHash -LiteralPath (Join-Path $folder 'package-lock.json')).Hash
    $mark = Join-Path $folder 'node_modules\.setup-done'
    if ((Test-Path -LiteralPath $mark) -and (Get-Content -LiteralPath $mark -TotalCount 1) -eq $wanted) { return }
    Push-Location -LiteralPath $folder
    try { Invoke-Checked 'Installing the packages' { npm.cmd ci --no-audit --no-fund } } finally { Pop-Location }
    Set-Content -LiteralPath $mark -Value $wanted -Encoding ASCII
}

function Use-Tools {
    Use-Node
    Use-Python @{ version = '3.12.10'; fits = '^3\.1[12]\.' }
    Use-VisualCpp
}

function Test-Ready {
    return $true
}

function Install-Project {
    Install-Packages (Join-Path $root 'frontend')
    Write-Done 'Website packages'
    Write-Host '  The first start also installs the Python packages and creates the database.'
}

function Start-Project {
    Invoke-Checked 'MediGuard' { npm.cmd run --silent start:local }
}

try {
    if (-not [Environment]::Is64BitOperatingSystem) { throw 'A 64-bit Windows is needed.' }
    if (-not (Test-Path "$env:WINDIR\System32\curl.exe")) { throw 'Windows 10 version 1803 or newer is needed.' }
    # Windows marks files from a downloaded ZIP and asks about each one. The person started this, so clear that here.
    Get-ChildItem -LiteralPath $root -File | Unblock-File
    if (-not $Start) {
        Write-Host 'MediGuard setup' -ForegroundColor White
        Write-Host 'The first time needs internet. It takes 5 to 30 minutes.'
        $free = [math]::Round((New-Object IO.DriveInfo ([IO.Path]::GetPathRoot($root))).AvailableFreeSpace / 1GB, 1)
        if ($free -lt 4) { throw "This drive has $free GB free. About 4 GB is needed." }
    }
    Write-Step 'Tools'
    Use-Tools
    if (-not $Start) {
        Install-Project
        Write-Host "`nSetup is complete. Next time, double-click START-MEDIGUARD.bat." -ForegroundColor Green
    }
    elseif (-not (Test-Ready)) { throw 'Run setup.bat first.' }
    if (-not $NoStart) { Write-Step 'Starting MediGuard'; Start-Project }
    exit 0
}
catch {
    Write-Host "`n$($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
