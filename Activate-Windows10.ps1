<#
.SYNOPSIS
    Activate Windows 10 with a genuine license you own.

.DESCRIPTION
    Official activation helper for YOUR Windows 10 PC:
      * digital license linked to your Microsoft account / hardware, or
      * a 25-character retail or OEM product key you purchased, or
      * the OEM key embedded in this PC's UEFI firmware (if present).

    It only talks to Microsoft activation servers (slmgr /ipk + /ato).
    It contains no product keys and does not bypass licensing.

.PARAMETER StatusOnly
    Just print the current activation status and exit (no changes).

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\Activate-Windows10.ps1

    powershell -ExecutionPolicy Bypass -File .\Activate-Windows10.ps1 -StatusOnly
#>
[CmdletBinding()]
param(
    [switch]$StatusOnly
)

$ErrorActionPreference = 'Stop'

# ---------------------------------------------------------------- utilities

function Test-IsAdmin {
    $identity  = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($identity)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Restart-Elevated {
    if ([string]::IsNullOrWhiteSpace($PSCommandPath)) {
        Write-Host 'Please run this script from a .ps1 file, not pasted into the console.' -ForegroundColor Red
        exit 1
    }
    $elevArgs = '-NoProfile -ExecutionPolicy Bypass -File "' + $PSCommandPath + '"'
    if ($StatusOnly) { $elevArgs += ' -StatusOnly' }
    Start-Process -FilePath 'powershell.exe' -Verb RunAs -ArgumentList $elevArgs
    exit 0
}

function Get-LicenseStatusText([int]$code) {
    switch ($code) {
        0 { return '0 - Unlicensed' }
        1 { return '1 - Licensed (ACTIVATED)' }
        2 { return '2 - Initial grace period' }
        3 { return '3 - Additional grace period (notification)' }
        4 { return '4 - Non-genuine grace period' }
        5 { return '5 - Notification mode (not activated)' }
        6 { return '6 - Extended grace period' }
        default { return "$code - Unknown" }
    }
}

function Show-Status {
    Write-Host ''
    Write-Host '--- Current Windows license status ---' -ForegroundColor Cyan

    $os = Get-CimInstance Win32_OperatingSystem
    Write-Host ("OS:          {0} (build {1})" -f $os.Caption, $os.BuildNumber)
    Write-Host ("Computer:    {0}" -f $env:COMPUTERNAME)

    # 55c92734-... is the Application ID of the Windows client product.
    $products = Get-CimInstance -ClassName SoftwareLicensingProduct -ErrorAction SilentlyContinue |
        Where-Object { $_.ApplicationID -eq '55c92734-d682-4d71-983e-d6ec3f16059f' -and $_.PartialProductKey }

    if (-not $products) {
        Write-Host 'No Windows product key is installed yet.' -ForegroundColor Yellow
        return $null
    }

    foreach ($p in $products) {
        Write-Host ''
        Write-Host ("Product:     {0}" -f $p.Name)
        Write-Host ("Description: {0}" -f $p.Description)
        Write-Host ("Partial key: ***** - {0}" -f $p.PartialProductKey)
        $text = Get-LicenseStatusText ([int]$p.LicenseStatus)
        if ([int]$p.LicenseStatus -eq 1) {
            Write-Host ("Status:      {0}" -f $text) -ForegroundColor Green
        } else {
            Write-Host ("Status:      {0}" -f $text) -ForegroundColor Yellow
        }
    }
    return $products
}

function Get-OemKey {
    try {
        $svc = Get-CimInstance -ClassName SoftwareLicensingService -ErrorAction Stop
        if (-not [string]::IsNullOrWhiteSpace($svc.OA3xOriginalProductKey)) {
            return $svc.OA3xOriginalProductKey.Trim().ToUpper()
        }
    } catch { }
    return $null
}

function Normalize-Key([string]$raw) {
    $compact = ($raw -replace '[^A-Za-z0-9]', '').ToUpper()
    if ($compact.Length -ne 25) { return $null }
    $parts = for ($i = 0; $i -lt 25; $i += 5) { $compact.Substring($i, 5) }
    return ($parts -join '-')
}

function Invoke-Slmgr([string[]]$arguments) {
    $slmgr = Join-Path $env:SystemRoot 'System32\slmgr.vbs'
    $output = & cscript.exe //NoLogo $slmgr @arguments 2>&1
    $output | ForEach-Object { Write-Host $_ }
    return $output
}

function Sync-Time {
    # Activation servers reject requests when the clock is badly skewed.
    try { & w32tm.exe /resync /force 2>&1 | Out-Null } catch { }
}

function Install-KeyAndActivate([string]$key, [string]$sourceLabel) {
    $key = Normalize-Key $key
    if (-not $key) {
        Write-Host 'Invalid key format. A Windows 10 product key has 25 characters.' -ForegroundColor Red
        return $false
    }

    Write-Host ''
    Write-Host "Installing key from: $sourceLabel" -ForegroundColor Cyan
    Invoke-Slmgr @('/ipk', $key)

    Write-Host ''
    Write-Host 'Activating on Microsoft servers (internet connection required)...' -ForegroundColor Cyan
    Sync-Time
    Invoke-Slmgr @('/ato')

    Start-Sleep -Seconds 3
    $products = Show-Status
    $activated = $false
    foreach ($p in @($products)) {
        if ($p -and [int]$p.LicenseStatus -eq 1) { $activated = $true }
    }

    if ($activated) {
        Write-Host ''
        Write-Host 'SUCCESS: Windows 10 is activated.' -ForegroundColor Green
    } else {
        Write-Host ''
        Write-Host 'Activation did not complete. Check the error code above, then:' -ForegroundColor Yellow
        Write-Host '  * make sure the edition matches the key (a Home key cannot activate Pro and vice versa),'
        Write-Host '  * open Settings > Update & Security > Activation > Troubleshoot,'
        Write-Host '  * or run:  ms-settings:activation'
        Write-Host 'Common codes: 0xC004C003 = key blocked/not valid for this edition,'
        Write-Host '              0xC004F074 = wrong key channel (e.g. KMS key without a KMS host).'
    }
    return $activated
}

function Read-KeySecurely {
    $secure = Read-Host 'Enter your 25-character product key (input is hidden)' -AsSecureString
    if ($secure.Length -eq 0) { return $null }
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try {
        return [Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr)
    } finally {
        [Runtime.InteropServices.Marshal]::FreeBSTR($bstr)
    }
}

# ---------------------------------------------------------------- main

if (-not (Test-IsAdmin)) {
    Write-Host 'Administrator rights are required. Requesting elevation...' -ForegroundColor Yellow
    Restart-Elevated
}

$osCaption = (Get-CimInstance Win32_OperatingSystem).Caption
if ($osCaption -notlike '*Windows 10*' -and $osCaption -notlike '*Windows 11*') {
    Write-Host "This machine reports: $osCaption" -ForegroundColor Yellow
    Write-Host 'This helper is meant for Windows 10. Continuing anyway...' -ForegroundColor Yellow
}

Show-Status | Out-Null

if ($StatusOnly) {
    Write-Host ''
    Invoke-Slmgr @('/xpr')
    exit 0
}

$oemKey = Get-OemKey

while ($true) {
    Write-Host ''
    Write-Host 'What do you want to do?' -ForegroundColor Cyan
    Write-Host '  [1] Activate with digital license / already installed key'
    Write-Host '  [2] Activate with a product key I enter manually'
    if ($oemKey) {
        Write-Host '  [3] Activate with the OEM key built into this PC (UEFI firmware)'
    }
    Write-Host '  [4] Show detailed status (slmgr /dli and /xpr)'
    Write-Host '  [0] Exit'
    $choice = Read-Host 'Choose'

    switch ($choice) {
        '1' {
            Write-Host 'Trying activation with the currently installed key / digital license...'
            Sync-Time
            Invoke-Slmgr @('/ato')
            Start-Sleep -Seconds 3
            Show-Status | Out-Null
        }
        '2' {
            $entered = Read-KeySecurely
            if ($entered) {
                Install-KeyAndActivate $entered 'manual entry' | Out-Null
                Remove-Variable entered -ErrorAction SilentlyContinue
            } else {
                Write-Host 'Nothing entered.' -ForegroundColor Yellow
            }
        }
        '3' {
            if ($oemKey) { Install-KeyAndActivate $oemKey 'UEFI firmware' | Out-Null }
        }
        '4' {
            Invoke-Slmgr @('/dli')
            Invoke-Slmgr @('/xpr')
        }
        '0' { exit 0 }
        default { Write-Host 'Unknown choice.' -ForegroundColor Yellow }
    }
}
