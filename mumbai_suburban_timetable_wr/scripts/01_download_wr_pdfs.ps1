# Download official Western Railway Mumbai Suburban Timetable PDFs (SWTT-78, w.e.f. 01.05.2026)
# Source page: https://wr.indianrailways.gov.in/offerings/custom/Mumbai%20Suburban/preview/523

$ErrorActionPreference = "Stop"
$RawDir = Join-Path $PSScriptRoot "..\data\raw\wr_official_2026"
New-Item -ItemType Directory -Force -Path $RawDir | Out-Null

$Files = @(
    @{
        Name = "wr_ptt78_dn_2026-05-01.pdf"
        Url  = "https://wr.indianrailways.gov.in/wr-view/HQ/Head%20Quarter/1777701123504-DN%20PTT%20W.E.F.%20%2001.05.2026.pdf"
    },
    @{
        Name = "wr_ptt78_up_2026-05-01.pdf"
        Url  = "https://wr.indianrailways.gov.in/wr-view/HQ/Head%20Quarter/1777701192855-UP%20PTT%20W.E.F%2001.05.2026.pdf"
    },
    @{
        Name = "wr_ptt78_dn_ac_2026-05-01.pdf"
        Url  = "https://wr.indianrailways.gov.in/wr-view/HQ/Head%20Quarter/1777701279370-DN%20AC%20%20PTT%20%20%2001.05.2026.pdf"
    },
    @{
        Name = "wr_ptt78_up_ac_2026-05-01.pdf"
        Url  = "https://wr.indianrailways.gov.in/wr-view/HQ/Head%20Quarter/1777701330288-UP%20AC%20PTT%20%2001.05.2026.pdf"
    },
    @{
        Name = "wr_ptt78_dahanu_2026-05-01.pdf"
        Url  = "https://wr.indianrailways.gov.in/wr-view/HQ/Head%20Quarter/1777728749169-PTT%2078%20FOR%20DAHANU%20ROAD%20SERVICES%20W.E.F.%20%2001.05.2026.pdf"
    }
)

foreach ($f in $Files) {
    $Dest = Join-Path $RawDir $f.Name
    Write-Host "Downloading $($f.Name) ..."
    Invoke-WebRequest -Uri $f.Url -OutFile $Dest -UseBasicParsing
    $SizeKB = [math]::Round((Get-Item $Dest).Length / 1KB, 1)
    Write-Host "  -> Saved ($SizeKB KB)"
}

Write-Host "`nAll 5 official Western Railway SWTT-78 PDFs downloaded to $RawDir"
