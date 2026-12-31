$ErrorActionPreference = "Stop"

py -m pip install -r requirements.txt -r requirements-build.txt
py -m unittest discover -s tests -v
py -m PyInstaller --noconfirm --clean vixipress-pdf.spec

$releaseDirectory = "release"
New-Item -ItemType Directory -Force -Path $releaseDirectory | Out-Null
Copy-Item "dist\VixiPress PDF" "$releaseDirectory\VixiPress PDF" -Recurse -Force
Copy-Item "LICENSE" "$releaseDirectory\VixiPress PDF\LICENSE" -Force
Copy-Item "THIRD_PARTY_NOTICES.md" "$releaseDirectory\VixiPress PDF\THIRD_PARTY_NOTICES.md" -Force
Copy-Item "README.md" "$releaseDirectory\VixiPress PDF\README.md" -Force

Compress-Archive `
    -Path "$releaseDirectory\VixiPress PDF" `
    -DestinationPath "$releaseDirectory\VixiPress-PDF-Windows.zip" `
    -Force

if (Test-Path ".git") {
    git archive --format=zip --prefix="vixipress-pdf/" --output="$releaseDirectory\VixiPress-PDF-Source.zip" HEAD
} else {
    Write-Warning "No .git directory found; skipping the source-code zip."
}

$checksumFiles = @("VixiPress-PDF-Windows.zip")
if (Test-Path "$releaseDirectory\VixiPress-PDF-Source.zip") {
    $checksumFiles += "VixiPress-PDF-Source.zip"
}
$checksumLines = foreach ($file in $checksumFiles) {
    $hash = (Get-FileHash "$releaseDirectory\$file" -Algorithm SHA256).Hash.ToLower()
    "$hash  $file"
}
$checksumLines | Set-Content "$releaseDirectory\SHA256SUMS.txt"

Write-Host "Built release\VixiPress-PDF-Windows.zip"
if (Test-Path "$releaseDirectory\VixiPress-PDF-Source.zip") {
    Write-Host "Built release\VixiPress-PDF-Source.zip"
}
