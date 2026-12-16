param(
    [string]$Version = "",
    [string]$Notes = ""
)

$ErrorActionPreference = "Stop"

# 1. GitHub CLI kontrolu
if (-not (Get-Command gh -ErrorAction SilentlyContinue)) {
    Write-Host "HATA: GitHub CLI (gh) kurulu degil." -ForegroundColor Red
    Write-Host "Kurmak icin PowerShell'de su komutu calistirin:" -ForegroundColor Yellow
    Write-Host "  winget install GitHub.cli" -ForegroundColor Cyan
    Write-Host "Kurulumdan sonra PowerShell'i yeniden acip 'gh auth login' ile giris yapin." -ForegroundColor Yellow
    exit 1
}

# 2. GitHub oturum kontrolu
gh auth status *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "GitHub CLI oturumu acik degil. Giris baslatiliyor..." -ForegroundColor Yellow
    gh auth login
    if ($LASTEXITCODE -ne 0) { exit 1 }
}

# 3. Mevcut surumu main.pyw icinden oku
$mainContent = Get-Content -Path "main.pyw" -Raw -Encoding UTF8
if ($mainContent -match 'APP_VERSION\s*=\s*"([^"]+)"') {
    $currentVersion = $Matches[1]
} else {
    Write-Host "HATA: main.pyw icinde APP_VERSION bulunamadi." -ForegroundColor Red
    exit 1
}

Write-Host "Mevcut surum: v$currentVersion" -ForegroundColor Cyan

if (-not $Version) {
    $Version = Read-Host "Yeni surum numarasini girin (ornek: 1.0.1)"
}
$Version = $Version.Trim().TrimStart("v", "V")
if (-not $Version) {
    Write-Host "Surum numarasi bos olamaz." -ForegroundColor Red
    exit 1
}

# 4. APP_VERSION guncelle (degistiyse)
if ($Version -ne $currentVersion) {
    $updatedContent = $mainContent -replace 'APP_VERSION\s*=\s*"[^"]+"', "APP_VERSION = `"$Version`""
    [System.IO.File]::WriteAllText((Resolve-Path "main.pyw"), $updatedContent, [System.Text.UTF8Encoding]::new($false))
    Write-Host "main.pyw surumu v$Version olarak guncellendi." -ForegroundColor Green
}

# 5. Degisiklikleri commit + push et
$gitChanges = git status --porcelain
if ($gitChanges) {
    git add -A
    git commit -m "Release v$Version"
}
git push origin main
if ($LASTEXITCODE -ne 0) {
    Write-Host "HATA: git push basarisiz oldu." -ForegroundColor Red
    exit 1
}

# 6. PyInstaller ile ModuBox.exe derle
Write-Host "ModuBox.exe derleniyor..." -ForegroundColor Cyan
python -m PyInstaller --noconfirm --onefile --windowed --name ModuBox `
    --icon "gui\modubox.ico" `
    --add-data "gui;gui" `
    --hidden-import clipboard_helper `
    --hidden-import cv2 `
    --hidden-import qrcode `
    --hidden-import PIL `
    --hidden-import numpy `
    --hidden-import sounddevice `
    main.pyw

if ($LASTEXITCODE -ne 0 -or -not (Test-Path "dist\ModuBox.exe")) {
    Write-Host "HATA: ModuBox.exe derlenemedi." -ForegroundColor Red
    exit 1
}

# Gecici derleme artiklarini temizle
if (Test-Path "build") { Remove-Item -Recurse -Force "build" }
if (Test-Path "ModuBox.spec") { Remove-Item -Force "ModuBox.spec" }

# 7. Inno Setup ile ModuBox_Setup.exe derle (varsa)
$releaseFiles = @("dist\ModuBox.exe")
$isccPaths = @(
    "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    "C:\Program Files\Inno Setup 6\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
)
$iscc = $isccPaths | Where-Object { Test-Path $_ } | Select-Object -First 1
if ($iscc -and (Test-Path "installer.iss")) {
    Write-Host "ModuBox_Setup.exe derleniyor..." -ForegroundColor Cyan
    & $iscc "/DAppVersion=$Version" "installer.iss"
    if ($LASTEXITCODE -eq 0 -and (Test-Path "dist\ModuBox_Setup.exe")) {
        $releaseFiles += "dist\ModuBox_Setup.exe"
    } else {
        Write-Host "UYARI: ModuBox_Setup.exe derlenemedi, yalnizca ModuBox.exe yuklenecek." -ForegroundColor Yellow
    }
}

# 8. GitHub Release olustur ve dosyalari yukle
$tagName = "v$Version"
Write-Host "GitHub Release ($tagName) yayinlaniyor..." -ForegroundColor Cyan
if ($Notes) {
    gh release create $tagName $releaseFiles --title "ModuBox $tagName" --notes $Notes
} else {
    gh release create $tagName $releaseFiles --title "ModuBox $tagName" --generate-notes
}

if ($LASTEXITCODE -eq 0) {
    Write-Host "BASARILI! ModuBox $tagName GitHub'da yayinlandi." -ForegroundColor Green
} else {
    Write-Host "HATA: Release olusturulamadi." -ForegroundColor Red
    exit 1
}
