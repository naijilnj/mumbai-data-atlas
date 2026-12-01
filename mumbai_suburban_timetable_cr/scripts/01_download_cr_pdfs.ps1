$ErrorActionPreference = "Stop"

$RawDir = Join-Path $PSScriptRoot "..\data\raw\cr_official_2026"
New-Item -ItemType Directory -Force -Path $RawDir | Out-Null

$Downloads = @(
    @{ Name = "cr_ptt_dn_main_2024-10-05.pdf"; Url = "https://oldcr.indianrailways.gov.in/cris//uploads/files/1728294831372-SUB%20PTT%20DN%20ML'24.pdf" },
    @{ Name = "cr_ptt_up_main_2024-10-05.pdf"; Url = "https://oldcr.indianrailways.gov.in/cris//uploads/files/1728294891897-SUB%20PTT%20UP%20ML'24.pdf" },
    @{ Name = "cr_ptt_dn_harbour_2026-05-01.pdf"; Url = "https://oldcr.indianrailways.gov.in/cris//uploads/files/1777550323377-DN%20HB%20REVISED%20PTT%20WEF%2001.05.2026.pdf" },
    @{ Name = "cr_ptt_up_harbour_2026-05-01.pdf"; Url = "https://oldcr.indianrailways.gov.in/cris//uploads/files/1777550366723-UP%20HB%20REVISED%20PTT%20WEF%2001.05.2026.pdf" },
    @{ Name = "cr_ptt_trans_harbour_2024-01-13.pdf"; Url = "https://oldcr.indianrailways.gov.in/cris//uploads/files/1781174782507-THB%20PTT%20wef%20%20%2013.01.2024.pdf" },
    @{ Name = "cr_ptt_port_line_2025-12-15.pdf"; Url = "https://oldcr.indianrailways.gov.in/cris//uploads/files/1781160975368-PORT%20LINE%20PTT%20WEF%2015.12.2025.pdf" },
    @{ Name = "cr_ptt_ac_main_2025-04-16.pdf"; Url = "https://oldcr.indianrailways.gov.in/cris//uploads/files/1770378640224-Suburban%20AC%20Services%20wef%2016.04.2025.pdf" },
    @{ Name = "cr_ptt_ac_harbour_2026-05-01.pdf"; Url = "https://oldcr.indianrailways.gov.in/cris//uploads/files/1777550442158-HB%20AC%20PTT%20WEF%2001.05.2026%20(1).pdf" },
    @{ Name = "cr_ptt_main_15car_2026-08-15.pdf"; Url = "https://oldcr.indianrailways.gov.in/cris//uploads/files/1786691264142-PTT%20OF%2015%20CAR%20TT%20ON%20MAINLINE%20WEF%2015%20AUG%2026.pdf" },
    @{ Name = "cr_abbreviations.pdf"; Url = "https://oldcr.indianrailways.gov.in/cris//uploads/files/1640859089146-ABBREVIATIONS.pdf" },
    @{ Name = "cr_sunday_holidays.pdf"; Url = "https://oldcr.indianrailways.gov.in/cris//uploads/files/1763721416458-list%20of%20holidays%20for%20website.pdf" },
    @{ Name = "cr_services_summary_2025-01-13.png"; Url = "https://oldcr.indianrailways.gov.in/cris//uploads/files/1736760185562-Trains%20handled%20by%20CR%2013.01.2025.png" }
)

foreach ($item in $Downloads) {
    $OutPath = Join-Path $RawDir $item.Name
    Write-Host "Downloading $($item.Name)..."
    Invoke-WebRequest -Uri $item.Url -OutFile $OutPath -UseBasicParsing -Headers @{
        "User-Agent" = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        "Referer"    = "https://oldcr.indianrailways.gov.in/view_section.jsp?lang=0&id=0,5,2360"
    }
    $Size = (Get-Item $OutPath).Length
    Write-Host "  Saved $Size bytes -> $OutPath"
}

Write-Host "All 12 official Central Railway documents downloaded successfully."
