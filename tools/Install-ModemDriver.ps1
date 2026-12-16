#Requires -RunAsAdministrator
<#
.SYNOPSIS
    Standalone Windows 11 ARM64 installer for SM8550-WoA-Modem (5G Baseband + MBBCx Dual-SIM).
#>
param(
    [switch]$SkipCerts
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not (Test-Path "$Root\bin") -and (Test-Path "$Root\..\bin")) {
    $Root = (Resolve-Path "$Root\..").Path
}

Write-Host "=== SM8550-WoA-Modem Installer (5G Baseband + MBBCx 1.0 Dual-SIM) ===" -ForegroundColor Cyan

# 1. Verify Test Signing
$bcd = bcdedit /enum "{current}" 2>&1 | Out-String
if ($bcd -notmatch "testsigning\s+Yes") {
    Write-Warning "Test signing is NOT enabled! Enabling now (reboot required afterwards)..."
    bcdedit /set testsigning on | Out-Null
}

# 2. Import public test certificate
if (-not $SkipCerts -and (Test-Path "$Root\certs")) {
    Get-ChildItem "$Root\certs\*.cer" | ForEach-Object {
        Write-Host "[CERT] Importing $($_.Name) -> Root & TrustedPublisher" -ForegroundColor Yellow
        Import-Certificate -FilePath $_.FullName -CertStoreLocation Cert:\LocalMachine\Root | Out-Null
        Import-Certificate -FilePath $_.FullName -CertStoreLocation Cert:\LocalMachine\TrustedPublisher | Out-Null
    }
}

# 3. Install SocratesModem.sys (AUTO_START) + socrates_modem_ctl.exe
$binDir   = Join-Path $Root "bin"
$modemSys = Join-Path $binDir "SocratesModem.sys"
$netInf   = Join-Path $binDir "SocratesNet.inf"
$ctlExe   = Join-Path $binDir "socrates_modem_ctl.exe"

if (-not (Test-Path $modemSys) -or -not (Test-Path $netInf)) {
    throw "Missing driver binaries in $binDir. Please run this script from the extracted Release package."
}

Write-Host "[1/2] Installing SocratesModem.sys (AUTO_START)..." -ForegroundColor Green
sc.exe stop SocratesModem 2>$null | Out-Null
Start-Sleep -Seconds 1
Copy-Item $modemSys "$env:SystemRoot\System32\drivers\SocratesModem.sys" -Force
if (Test-Path $ctlExe) {
    Copy-Item $ctlExe "$env:SystemRoot\System32\socrates_modem_ctl.exe" -Force
}

$exists = sc.exe query SocratesModem 2>&1 | Out-String
if ($exists -match "1060") {
    sc.exe create SocratesModem binPath= "System32\drivers\SocratesModem.sys" type= kernel start= auto DisplayName= "SM8550 5G Baseband Driver (SocratesModem)" | Out-Null
} else {
    sc.exe config SocratesModem binPath= "System32\drivers\SocratesModem.sys" start= auto | Out-Null
}

Write-Host "[2/2] Installing SocratesNet (MBBCx 1.0 + NetAdapterCx 2.4 + MBIMEx 2.0)..." -ForegroundColor Green
& $ctlExe install-net $netInf | Out-Host
pnputil /add-driver $netInf /install | Out-Host

if (-not (Test-Path "$env:SystemRoot\System32\drivers\socrates_modem\modem.mdt")) {
    Write-Warning "Proprietary firmware not found at C:\Windows\System32\drivers\socrates_modem\modem.mdt"
    Write-Warning "Please run tools\Extract-ModemFirmware.py on your own SM8550 phone in Android and copy socrates_modem\ to C:\Windows\System32\drivers\."
}

Write-Host ""
Write-Host "=== Done! Please perform a clean reboot into Windows 11 for cold MPSS + Early IPA init ===" -ForegroundColor Cyan
